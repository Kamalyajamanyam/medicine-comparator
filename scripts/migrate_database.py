import os
import sys
import argparse
import psycopg2
from psycopg2.extras import RealDictCursor

# Ensure UTF-8 stdout encoding for Windows console
sys.stdout.reconfigure(encoding='utf-8')

def get_db_connection():
    db_url = os.environ.get('DATABASE_URL', 'postgresql://postgres:123456@localhost:5432/medicine_comparator')
    if db_url.startswith('postgresql+psycopg2://'):
        db_url = db_url.replace('postgresql+psycopg2://', 'postgresql://', 1)
    return psycopg2.connect(db_url)

def run_migration(dry_run=False):
    print("=" * 60)
    print("      STEP 9B: POSTGRESQL DATABASE MIGRATION SYSTEM       ")
    print("=" * 60)
    if dry_run:
        print("[DRY-RUN MODE ACTIVE] All database changes will be rolled back at completion.\n")
    else:
        print("[PRODUCTION MODE] Database changes will be committed.\n")

    conn = get_db_connection()
    conn.autocommit = False
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    try:
        # Step 1: Check existing tables
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public';
        """)
        existing_tables = [row['table_name'] for row in cursor.fetchall()]
        print(f"Existing tables detected in database: {existing_tables}")

        # Step 2: Preserve existing legacy 'medicines' table
        if 'legacy_medicines' not in existing_tables and 'medicines' in existing_tables:
            # Check if 'medicines' is the legacy table structure (contains 'generic_name')
            cursor.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'medicines';
            """)
            med_cols = [r['column_name'] for r in cursor.fetchall()]
            if 'generic_name' in med_cols:
                print("Preserving legacy 'medicines' table -> Renaming to 'legacy_medicines'...")
                cursor.execute("ALTER TABLE medicines RENAME TO legacy_medicines;")
                print("Successfully renamed 'medicines' -> 'legacy_medicines'.")

        # Step 3: Create Normalized 5-Table Schema
        print("\nCreating normalized 5-table schema...")

        # 1. manufacturers
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS manufacturers (
                id BIGSERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL UNIQUE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. ingredients
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ingredients (
                id BIGSERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL UNIQUE,
                normalized_name VARCHAR(255) NOT NULL,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_ingredients_normalized_name ON ingredients (normalized_name);
        """)

        # 3. medicines (New Normalized Table)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS medicines (
                id BIGSERIAL PRIMARY KEY,
                source_id VARCHAR(50) NOT NULL,
                brand_name VARCHAR(255) NOT NULL,
                manufacturer_id BIGINT REFERENCES manufacturers(id) ON DELETE SET NULL,
                dosage_form VARCHAR(100) NOT NULL DEFAULT 'Unknown',
                pack_size VARCHAR(255),
                is_discontinued BOOLEAN NOT NULL DEFAULT FALSE,
                source_dataset VARCHAR(100) NOT NULL DEFAULT 'Indian Medicine Dataset',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_source_id_dataset UNIQUE (source_id, source_dataset)
            );
            CREATE INDEX IF NOT EXISTS idx_medicines_brand_name ON medicines (brand_name);
            CREATE INDEX IF NOT EXISTS idx_medicines_manufacturer_id ON medicines (manufacturer_id);
            CREATE INDEX IF NOT EXISTS idx_medicines_dosage_form ON medicines (dosage_form);
            CREATE INDEX IF NOT EXISTS idx_medicines_is_discontinued ON medicines (is_discontinued);
            CREATE INDEX IF NOT EXISTS idx_medicines_source_id ON medicines (source_id);
        """)

        # 4. medicine_ingredients
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS medicine_ingredients (
                id BIGSERIAL PRIMARY KEY,
                medicine_id BIGINT NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
                ingredient_id BIGINT NOT NULL REFERENCES ingredients(id) ON DELETE RESTRICT,
                strength VARCHAR(100),
                ingredient_order INT NOT NULL DEFAULT 1,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_medicine_ingredient UNIQUE (medicine_id, ingredient_id),
                CONSTRAINT uq_medicine_order UNIQUE (medicine_id, ingredient_order)
            );
            CREATE INDEX IF NOT EXISTS idx_med_ing_medicine_id ON medicine_ingredients (medicine_id);
            CREATE INDEX IF NOT EXISTS idx_med_ing_ingredient_id ON medicine_ingredients (ingredient_id);
            CREATE INDEX IF NOT EXISTS idx_med_ing_matching ON medicine_ingredients (ingredient_id, strength);
        """)

        # 5. prices
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id BIGSERIAL PRIMARY KEY,
                medicine_id BIGINT NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
                price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                price_status VARCHAR(20) NOT NULL DEFAULT 'VALID',
                recorded_date DATE NOT NULL DEFAULT CURRENT_DATE,
                source VARCHAR(100) NOT NULL DEFAULT 'Indian Medicine Dataset',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_prices_medicine_id ON prices (medicine_id);
            CREATE INDEX IF NOT EXISTS idx_prices_recorded_date ON prices (recorded_date);
        """)

        print("Normalized tables created successfully.")

        # Step 4: Controlled Migration of Existing Legacy Records (e.g., Sample Brand)
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' AND table_name = 'legacy_medicines';
        """)
        has_legacy = cursor.fetchone()

        if has_legacy:
            cursor.execute("SELECT * FROM legacy_medicines;")
            legacy_rows = cursor.fetchall()
            print(f"\nMigrating {len(legacy_rows)} legacy record(s) into normalized schema...")

            for r in legacy_rows:
                legacy_id = f"LEGACY_{r['id']}"
                b_name = r['brand_name']
                mfg_name = r['manufacturer'] or 'Unknown Manufacturer'
                ing_name = r['active_ingredient'] or r['generic_name'] or 'Unknown Ingredient'
                st_val = r['strength'] or ''
                d_form = r['dosage_form'] or 'Tablet'

                # Insert Manufacturer
                cursor.execute("""
                    INSERT INTO manufacturers (name) 
                    VALUES (%s) 
                    ON CONFLICT (name) DO UPDATE SET name=EXCLUDED.name 
                    RETURNING id;
                """, (mfg_name,))
                mfg_id = cursor.fetchone()['id']

                # Insert Ingredient
                norm_ing = ing_name.strip().lower()
                cursor.execute("""
                    INSERT INTO ingredients (name, normalized_name) 
                    VALUES (%s, %s) 
                    ON CONFLICT (name) DO UPDATE SET normalized_name=EXCLUDED.normalized_name 
                    RETURNING id;
                """, (ing_name, norm_ing))
                ing_id = cursor.fetchone()['id']

                # Insert Medicine
                cursor.execute("""
                    INSERT INTO medicines (source_id, brand_name, manufacturer_id, dosage_form, pack_size, is_discontinued, source_dataset) 
                    VALUES (%s, %s, %s, %s, %s, %s, %s) 
                    ON CONFLICT (source_id, source_dataset) DO UPDATE SET brand_name=EXCLUDED.brand_name 
                    RETURNING id;
                """, (legacy_id, b_name, mfg_id, d_form, '10 Tablets', False, 'Legacy System'))
                med_id = cursor.fetchone()['id']

                # Insert Medicine Ingredient Relationship
                cursor.execute("""
                    INSERT INTO medicine_ingredients (medicine_id, ingredient_id, strength, ingredient_order) 
                    VALUES (%s, %s, %s, 1) 
                    ON CONFLICT (medicine_id, ingredient_id) DO UPDATE SET strength=EXCLUDED.strength;
                """, (med_id, ing_id, st_val))

                # Insert Price
                cursor.execute("""
                    INSERT INTO prices (medicine_id, price, currency, price_status, source) 
                    VALUES (%s, 0.00, 'INR', 'ZERO', 'Legacy System') 
                    ON CONFLICT DO NOTHING;
                """, (med_id,))

                print(f"  - Migrated legacy record: '{b_name}' (ID: {med_id})")

        if dry_run:
            conn.rollback()
            print("\n[DRY-RUN COMPLETE] Transaction rolled back. No database changes were persisted.")
        else:
            conn.commit()
            print("\n[MIGRATION COMPLETE] Schema created and legacy records migrated successfully.")

    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] Migration failed: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="MedCompare PostgreSQL Schema Migration")
    parser.add_argument('--dry-run', action='store_true', help="Run migration in a transaction and rollback at the end.")
    args = parser.parse_args()
    run_migration(dry_run=args.dry_run)
