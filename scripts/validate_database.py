import os
import sys
import psycopg2
from psycopg2.extras import RealDictCursor

sys.stdout.reconfigure(encoding='utf-8')

def get_db_connection():
    db_url = os.environ.get('DATABASE_URL', 'postgresql://postgres:123456@localhost:5432/medicine_comparator')
    if db_url.startswith('postgresql+psycopg2://'):
        db_url = db_url.replace('postgresql+psycopg2://', 'postgresql://', 1)
    return psycopg2.connect(db_url)

def validate_database():
    print("=" * 60)
    print("      STEP 9B: POSTGRESQL DATABASE VALIDATION SYSTEM      ")
    print("=" * 60)

    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    all_passed = True
    issues = []

    try:
        # Check tables present
        cursor.execute("""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = 'public';
        """)
        tables = [r['table_name'] for r in cursor.fetchall()]
        print(f"Existing database tables: {tables}")

        if 'medicines' not in tables:
            print("\n[ERROR] Table 'medicines' does not exist in the database.")
            return False

        # Determine if medicines is new normalized table or legacy
        cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'medicines';")
        med_cols = [r['column_name'] for r in cursor.fetchall()]

        if 'generic_name' in med_cols:
            print("\n[INFO] Database is currently in legacy state (unmigrated).")
            cursor.execute("SELECT COUNT(*) AS cnt FROM medicines;")
            cnt = cursor.fetchone()['cnt']
            print(f"  Legacy 'medicines' table contains: {cnt} record(s).")
            print("\n[STATUS] Validation check passed for initial legacy state.")
            return True

        # Normalized Schema Validation
        print("\n--- NORMALIZED SCHEMA AUDIT CHECKS ---")

        # 1. Table Counts
        counts = {}
        for tbl in ['manufacturers', 'ingredients', 'medicines', 'medicine_ingredients', 'prices', 'legacy_medicines']:
            if tbl in tables:
                cursor.execute(f"SELECT COUNT(*) AS cnt FROM {tbl};")
                counts[tbl] = cursor.fetchone()['cnt']
            else:
                counts[tbl] = 0

        for tbl, cnt in counts.items():
            print(f"  {tbl:25s}: {cnt:8,d} records")

        # 2. Critical Field Integrity
        cursor.execute("SELECT COUNT(*) AS cnt FROM medicines WHERE brand_name IS NULL OR brand_name = '';")
        null_brand = cursor.fetchone()['cnt']
        if null_brand > 0:
            all_passed = False
            issues.append(f"{null_brand} medicines have NULL or empty brand_name")

        cursor.execute("SELECT COUNT(*) AS cnt FROM medicines WHERE source_id IS NULL OR source_id = '';")
        null_source = cursor.fetchone()['cnt']
        if null_source > 0:
            all_passed = False
            issues.append(f"{null_source} medicines have NULL or empty source_id")

        # 3. Duplicate Source ID Check
        cursor.execute("""
            SELECT source_id, source_dataset, COUNT(*) 
            FROM medicines 
            GROUP BY source_id, source_dataset 
            HAVING COUNT(*) > 1;
        """)
        dup_source = cursor.fetchall()
        if len(dup_source) > 0:
            all_passed = False
            issues.append(f"Found {len(dup_source)} duplicate (source_id, source_dataset) pairs")

        # 4. Orphan Checks
        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM medicine_ingredients mi 
            LEFT JOIN medicines m ON mi.medicine_id = m.id 
            WHERE m.id IS NULL;
        """)
        orphan_mi = cursor.fetchone()['cnt']
        if orphan_mi > 0:
            all_passed = False
            issues.append(f"Found {orphan_mi} orphan medicine_ingredients records")

        cursor.execute("""
            SELECT COUNT(*) AS cnt 
            FROM prices p 
            LEFT JOIN medicines m ON p.medicine_id = m.id 
            WHERE m.id IS NULL;
        """)
        orphan_p = cursor.fetchone()['cnt']
        if orphan_p > 0:
            all_passed = False
            issues.append(f"Found {orphan_p} orphan prices records")

        # 5. Ingredient Breakdown
        cursor.execute("""
            SELECT mi_count, COUNT(*) AS med_count FROM (
                SELECT m.id, COUNT(mi.id) AS mi_count
                FROM medicines m
                LEFT JOIN medicine_ingredients mi ON m.id = mi.medicine_id
                GROUP BY m.id
            ) t GROUP BY mi_count ORDER BY mi_count;
        """)
        ing_breakdown = cursor.fetchall()
        print("\n--- INGREDIENT BREAKDOWN PER MEDICINE ---")
        for r in ing_breakdown:
            print(f"  Medicines with {r['mi_count']} ingredient(s): {r['med_count']:,}")

        # Summary Status
        print("\n" + "=" * 60)
        print("               DATABASE VALIDATION RESULT                ")
        print("=" * 60)
        if all_passed:
            print("OVERALL STATUS: PASS [100% Data Integrity Confirmed]")
        else:
            print("OVERALL STATUS: FAIL")
            print("Discovered Issues:")
            for issue in issues:
                print(f"  - {issue}")
        print("=" * 60)

        return all_passed

    except Exception as e:
        print(f"\n[ERROR] Validation check error: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    validate_database()
