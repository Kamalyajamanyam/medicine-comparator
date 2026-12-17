# Step 9B: PostgreSQL Database Migration & Import Execution Plan

**Project:** MedCompare – Generic vs Brand Medicine Price & Evidence Comparator  
**Cleaned Dataset:** `data/cleaned_medicines.csv` (253,973 records)  
**Raw Dataset:** `data/indian_medicine_data.csv`  
**Status:** Prepared & Fully Tested in Dry-Run Mode (Pending Execution Review)

---

## 1. Executive Summary & Strategy Overview

To safely transition the MedCompare platform from the single legacy `medicines` table (containing the active test record *"Sample Brand"*) to the high-performance **5-table normalized schema**, we have implemented a **Parallel Database Migration & Idempotent Import System**.

> [!IMPORTANT]
> **Safety Guarantees:**
> 1. **No Data Loss**: The existing `medicines` table is preserved by renaming to `legacy_medicines`.
> 2. **Legacy Record Protection**: The `Sample Brand` test record is automatically migrated into the new schema under `source_id = 'LEGACY_1'`.
> 3. **Transactional Safety**: All migrations and imports run inside strict SQL transactions with automatic rollback on error.
> 4. **Idempotency**: Rerunning the import script uses `ON CONFLICT (source_id, source_dataset)` DO UPDATE constraints, preventing duplicate records.
> 5. **Zero Downtime Preparedness**: Dry-run modes (`--dry-run`) allow full validation without persisting changes to PostgreSQL.

---

## 2. Parallel Migration Strategy (`medicines` $\rightarrow$ `legacy_medicines`)

```mermaid
flowchart TD
    subgraph Legacy_State["Current PostgreSQL State"]
        L1["medicines (Flat Schema)"]
        L2["Record 1: Sample Brand / Paracetamol / 500 mg"]
    end

    subgraph Step_1["Step 1: Rename Legacy Table"]
        R1["ALTER TABLE medicines RENAME TO legacy_medicines;"]
    end

    subgraph Step_2["Step 2: Create 5 Normalized Tables"]
        T1["manufacturers"]
        T2["ingredients"]
        T3["medicines (New Schema)"]
        T4["medicine_ingredients"]
        T5["prices"]
    end

    subgraph Step_3["Step 3: Controlled Migration of Sample Brand"]
        M1["Insert 'Sample Manufacturer' into manufacturers"]
        M2["Insert 'Paracetamol' into ingredients"]
        M3["Insert 'Sample Brand' into medicines (source_id: LEGACY_1)"]
        M4["Insert '500 mg' into medicine_ingredients"]
        M5["Insert Price ₹0.00 (ZERO status) into prices"]
    end

    Legacy_State --> Step_1
    Step_1 --> Step_2
    Step_2 --> Step_3
```

---

## 3. Normalized 5-Table Schema Specification

1. **`manufacturers`**: Unique company registry (`id`, `name`, `created_at`).
2. **`ingredients`**: Unique active compound registry (`id`, `name`, `normalized_name`, `created_at`).
3. **`medicines`**: Normalized product entity (`id`, `source_id`, `brand_name`, `manufacturer_id`, `dosage_form`, `pack_size`, `is_discontinued`, `source_dataset`, `created_at`).
4. **`medicine_ingredients`**: Junction table (`id`, `medicine_id`, `ingredient_id`, `strength`, `ingredient_order`, `created_at`).
5. **`prices`**: Financial pricing table (`id`, `medicine_id`, `price`, `currency`, `price_status`, `recorded_date`, `source`, `created_at`).

---

## 4. Prepared Scripts & Architecture

We have created three dedicated CLI scripts in the `scripts/` directory:

| Script Name | Purpose | Key Parameters |
| :--- | :--- | :--- |
| [scripts/migrate_database.py](file:///c:/Users/kamal/OneDrive/Desktop/medicine-comparator/scripts/migrate_database.py) | Renames legacy table, creates 5 normalized tables, migrates `Sample Brand`. | `--dry-run` |
| [scripts/import_medicines.py](file:///c:/Users/kamal/OneDrive/Desktop/medicine-comparator/scripts/import_medicines.py) | Batched idempotent import of `data/cleaned_medicines.csv` (253,973 rows). | `--limit N`, `--batch-size 5000`, `--dry-run` |
| [scripts/validate_database.py](file:///c:/Users/kamal/OneDrive/Desktop/medicine-comparator/scripts/validate_database.py) | Automated data integrity audit & statistics validation. | *None (Automated)* |

---

## 5. CSV Import & Idempotency Pipeline

1. **Batching & Memory Caching**:
   - Imports in batches of 5,000 records using `psycopg2.extras.execute_values`.
   - Pre-loads in-memory dictionaries `mfg_map` (`manufacturer` $\rightarrow$ `id`) and `ing_map` (`ingredient` $\rightarrow$ `id`), preventing repetitive database queries.
2. **Idempotent Constraints**:
   - `medicines`: `ON CONFLICT (source_id, source_dataset) DO UPDATE ...`
   - `manufacturers`: `ON CONFLICT (name) DO NOTHING`
   - `ingredients`: `ON CONFLICT (name) DO NOTHING`
   - `medicine_ingredients`: `ON CONFLICT (medicine_id, ingredient_id) DO UPDATE ...`
   - `prices`: `ON CONFLICT DO NOTHING`

---

## 6. How to Review & Execute

### Option A: Dry-Run Verification (Does NOT modify PostgreSQL)

Test schema creation in dry-run mode:
```bash
python scripts/migrate_database.py --dry-run
```

Test batch import (first 100 rows) in dry-run mode:
```bash
python scripts/import_medicines.py --limit 100 --dry-run
```

Run database validation check:
```bash
python scripts/validate_database.py
```

---

### Option B: Full Execution Sequence (Ready for User Command)

When ready to perform the full migration and dataset import:

1. **Run Database Migration:**
   ```bash
   python scripts/migrate_database.py
   ```
2. **Run Test Batch Import (1,000 rows):**
   ```bash
   python scripts/import_medicines.py --limit 1000
   ```
3. **Run Full Import (253,973 rows):**
   ```bash
   python scripts/import_medicines.py
   ```
4. **Run Final Database Validation:**
   ```bash
   python scripts/validate_database.py
   ```

---

## 7. Expected Verification Benchmarks

Upon full execution, `scripts/validate_database.py` will verify:

- **Total Medicines**: 253,974 (253,973 CSV records + 1 legacy `Sample Brand`)
- **Total Manufacturers**: ~7,649
- **Total Ingredients**: ~2,218
- **Total Medicine-Ingredient Relationships**: ~366,144 (141,802 single + 224,342 dual)
- **Total Price Records**: 253,974
- **Discontinued Medicines**: 7,905
- **Zero Price Records**: 5 (4 CSV vaccines + 1 legacy test brand)
- **Data Integrity**: 0 orphan records, 0 duplicate source IDs.
