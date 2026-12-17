import os
import sys
import argparse
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values, RealDictCursor

sys.stdout.reconfigure(encoding='utf-8')

CLEANED_CSV_PATH = 'data/cleaned_medicines.csv'

def get_db_connection():
    db_url = os.environ.get('DATABASE_URL', 'postgresql://postgres:123456@localhost:5432/medicine_comparator')
    if db_url.startswith('postgresql+psycopg2://'):
        db_url = db_url.replace('postgresql+psycopg2://', 'postgresql://', 1)
    return psycopg2.connect(db_url)

def run_import(limit=None, batch_size=5000, dry_run=False):
    print("=" * 60)
    print("      STEP 9B: POSTGRESQL DATASET IMPORT SYSTEM          ")
    print("=" * 60)
    if dry_run:
        print("[DRY-RUN MODE ACTIVE] All database changes will be rolled back at completion.\n")
    else:
        print("[PRODUCTION MODE] Database changes will be committed.\n")

    if not os.path.exists(CLEANED_CSV_PATH):
        raise FileNotFoundError(f"Cleaned dataset file not found: {CLEANED_CSV_PATH}")

    print(f"Reading cleaned dataset from: {CLEANED_CSV_PATH}")
    df = pd.read_csv(CLEANED_CSV_PATH, dtype=str)
    total_csv_rows = len(df)
    print(f"Total CSV records loaded: {total_csv_rows:,}")

    if limit and limit > 0:
        df = df.head(limit)
        print(f"[LIMIT APPLIED] Processing first {limit:,} records out of {total_csv_rows:,}.\n")

    conn = get_db_connection()
    conn.autocommit = False
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    try:
        # Check if normalized tables exist
        cursor.execute("""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = 'public' AND table_name = 'medicines';
        """)
        has_med_table = cursor.fetchone()
        
        cursor.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'medicines';
        """)
        med_cols = [r['column_name'] for r in cursor.fetchall()]

        if not has_med_table or 'source_id' not in med_cols:
            raise RuntimeError(
                "The normalized PostgreSQL schema is not active yet. "
                "Please run 'python scripts/migrate_database.py' first to create the normalized 5-table schema."
            )

        # Pre-load existing manufacturers and ingredients into memory lookups
        print("Pre-loading existing manufacturers and ingredients from database...")
        cursor.execute("SELECT id, name FROM manufacturers;")
        mfg_map = {row['name']: row['id'] for row in cursor.fetchall()}

        cursor.execute("SELECT id, name FROM ingredients;")
        ing_map = {row['name']: row['id'] for row in cursor.fetchall()}

        print(f"Loaded {len(mfg_map):,} manufacturers and {len(ing_map):,} ingredients into cache.")

        imported_medicines = 0
        imported_ingredients_rel = 0
        imported_prices = 0

        # Process in batches
        rows_list = df.to_dict('records')
        total_to_process = len(rows_list)

        for batch_start in range(0, total_to_process, batch_size):
            batch = rows_list[batch_start:batch_start + batch_size]

            # 1. Resolve and insert missing Manufacturers for this batch
            batch_mfgs = set(str(r.get('manufacturer', '')).strip() for r in batch if r.get('manufacturer') and str(r['manufacturer']).strip())
            new_mfgs = [m for m in batch_mfgs if m not in mfg_map]

            if new_mfgs:
                mfg_tuples = [(m,) for m in new_mfgs]
                execute_values(cursor, """
                    INSERT INTO manufacturers (name) 
                    VALUES %s 
                    ON CONFLICT (name) DO NOTHING;
                """, mfg_tuples)

                cursor.execute("SELECT id, name FROM manufacturers WHERE name IN %s;", (tuple(new_mfgs),))
                for r in cursor.fetchall():
                    mfg_map[r['name']] = r['id']

            # 2. Resolve and insert missing Ingredients for this batch
            batch_ings = set()
            for r in batch:
                i1 = str(r.get('ingredient_1_name', '')).strip()
                i2 = str(r.get('ingredient_2_name', '')).strip()
                if i1: batch_ings.add(i1)
                if i2: batch_ings.add(i2)

            new_ings = [i for i in batch_ings if i not in ing_map]
            if new_ings:
                ing_tuples = [(i, i.lower()) for i in new_ings]
                execute_values(cursor, """
                    INSERT INTO ingredients (name, normalized_name) 
                    VALUES %s 
                    ON CONFLICT (name) DO NOTHING;
                """, ing_tuples)

                cursor.execute("SELECT id, name FROM ingredients WHERE name IN %s;", (tuple(new_ings),))
                for r in cursor.fetchall():
                    ing_map[r['name']] = r['id']

            # 3. Insert Medicines for this batch
            for r in batch:
                source_id = str(r['source_id']).strip()
                brand_name = str(r['brand_name']).strip()
                mfg_name = str(r.get('manufacturer', '')).strip()
                mfg_id = mfg_map.get(mfg_name)
                d_form = str(r.get('dosage_form', 'Unknown')).strip()
                p_size = str(r.get('pack_size', '')).strip()
                disc = str(r.get('is_discontinued', 'False')).strip().upper() == 'TRUE'
                src_ds = str(r.get('source_dataset', 'Indian Medicine Dataset')).strip()

                cursor.execute("""
                    INSERT INTO medicines (source_id, brand_name, manufacturer_id, dosage_form, pack_size, is_discontinued, source_dataset) 
                    VALUES (%s, %s, %s, %s, %s, %s, %s) 
                    ON CONFLICT (source_id, source_dataset) DO UPDATE SET 
                        brand_name = EXCLUDED.brand_name,
                        manufacturer_id = EXCLUDED.manufacturer_id,
                        dosage_form = EXCLUDED.dosage_form,
                        pack_size = EXCLUDED.pack_size,
                        is_discontinued = EXCLUDED.is_discontinued
                    RETURNING id;
                """, (source_id, brand_name, mfg_id, d_form, p_size, disc, src_ds))

                med_id = cursor.fetchone()['id']
                imported_medicines += 1

                # 4. Insert Medicine Ingredients
                i1_name = str(r.get('ingredient_1_name', '')).strip()
                i1_st = str(r.get('ingredient_1_strength', '')).strip() or None
                i2_name = str(r.get('ingredient_2_name', '')).strip()
                i2_st = str(r.get('ingredient_2_strength', '')).strip() or None

                # Check if ingredient_1 and ingredient_2 are identical (e.g. dual-release or combi-pack)
                if i1_name and i2_name and i1_name.lower() == i2_name.lower() and i1_name in ing_map:
                    comb_st = i1_st
                    if i1_st and i2_st and i1_st != i2_st:
                        comb_st = f"{i1_st} + {i2_st}"
                    elif i2_st and not i1_st:
                        comb_st = i2_st

                    cursor.execute("""
                        INSERT INTO medicine_ingredients (medicine_id, ingredient_id, strength, ingredient_order) 
                        VALUES (%s, %s, %s, 1) 
                        ON CONFLICT (medicine_id, ingredient_id) DO UPDATE SET strength = EXCLUDED.strength;
                    """, (med_id, ing_map[i1_name], comb_st))
                    imported_ingredients_rel += 1
                else:
                    if i1_name and i1_name in ing_map:
                        cursor.execute("""
                            INSERT INTO medicine_ingredients (medicine_id, ingredient_id, strength, ingredient_order) 
                            VALUES (%s, %s, %s, 1) 
                            ON CONFLICT (medicine_id, ingredient_id) DO UPDATE SET strength = EXCLUDED.strength;
                        """, (med_id, ing_map[i1_name], i1_st))
                        imported_ingredients_rel += 1

                    if i2_name and i2_name in ing_map:
                        cursor.execute("""
                            INSERT INTO medicine_ingredients (medicine_id, ingredient_id, strength, ingredient_order) 
                            VALUES (%s, %s, %s, 2) 
                            ON CONFLICT (medicine_id, ingredient_id) DO UPDATE SET strength = EXCLUDED.strength;
                        """, (med_id, ing_map[i2_name], i2_st))
                        imported_ingredients_rel += 1

                # 5. Insert Prices
                price_val = float(r.get('price', 0.0))
                p_status = str(r.get('price_validation_status', 'VALID')).strip()
                cursor.execute("""
                    INSERT INTO prices (medicine_id, price, currency, price_status, source) 
                    VALUES (%s, %s, 'INR', %s, %s) 
                    ON CONFLICT DO NOTHING;
                """, (med_id, price_val, p_status, src_ds))
                imported_prices += 1

            current_processed = batch_start + len(batch)
            print(f"  Processed {current_processed:,} / {total_to_process:,} rows...")

        print("\n" + "=" * 60)
        print("           IMPORT SUMMARY STATS           ")
        print("=" * 60)
        print(f"Total processed rows                  : {total_to_process:,}")
        print(f"Medicines imported / updated          : {imported_medicines:,}")
        print(f"Total Manufacturers in DB             : {len(mfg_map):,}")
        print(f"Total Ingredients in DB               : {len(ing_map):,}")
        print(f"Medicine Ingredient relationships     : {imported_ingredients_rel:,}")
        print(f"Prices imported                       : {imported_prices:,}")

        if dry_run:
            conn.rollback()
            print("\n[DRY-RUN COMPLETE] Transaction rolled back. No database records were committed.")
        else:
            conn.commit()
            print("\n[IMPORT COMPLETE] Dataset imported successfully into PostgreSQL.")

    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] Import failed: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="MedCompare Dataset Import System")
    parser.add_argument('--limit', type=int, default=None, help="Limit number of rows to import for testing.")
    parser.add_argument('--batch-size', type=int, default=5000, help="Batch size for database processing.")
    parser.add_argument('--dry-run', action='store_true', help="Run import inside a transaction and rollback.")
    args = parser.parse_args()
    run_import(limit=args.limit, batch_size=args.batch_size, dry_run=args.dry_run)
