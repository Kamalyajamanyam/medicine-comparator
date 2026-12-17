import csv
import sys
import re
import json
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

CSV_PATH = 'data/indian_medicine_data.csv'

def run_full_dataset_inspection():
    with open(CSV_PATH, 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.reader(f)
        header = next(reader)
        col_idx = {name: i for i, name in enumerate(header)}
        all_rows = list(reader)

    total_rows = len(all_rows)
    total_cols = len(header)

    # Missing counts & percentages
    missing_counts = {}
    missing_pcts = {}
    for col in header:
        c_idx = col_idx[col]
        missing = sum(1 for r in all_rows if not r[c_idx] or r[c_idx].strip() == '' or r[c_idx].strip().lower() in ['nan', 'null', 'none'])
        missing_counts[col] = missing
        missing_pcts[col] = (missing / total_rows) * 100

    # Duplicates
    row_tuples = [tuple(r) for r in all_rows]
    duplicate_rows = total_rows - len(set(row_tuples))

    # Medicine Names
    names = [r[col_idx['name']].strip() for r in all_rows]
    empty_names = sum(1 for n in names if not n)
    unique_names = len(set(names))
    duplicate_names = total_rows - unique_names

    # Manufacturers
    mfgs = [r[col_idx['manufacturer_name']].strip() for r in all_rows]
    empty_mfgs = sum(1 for m in mfgs if not m)
    unique_mfgs = len(set(mfgs))

    # Dosage / Type
    types = [r[col_idx['type']].strip() for r in all_rows]
    empty_types = sum(1 for t in types if not t)

    # Composition
    comp1_list = [r[col_idx['short_composition1']].strip() for r in all_rows]
    comp2_list = [r[col_idx['short_composition2']].strip() for r in all_rows]
    empty_comps = sum(1 for c1, c2 in zip(comp1_list, comp2_list) if not c1 and not c2)
    combined_comps = [(c1 + (" + " + c2 if c2 else "")).strip() for c1, c2 in zip(comp1_list, comp2_list)]
    unique_comps = len(set(combined_comps))

    # Discontinued
    disc_col = col_idx.get('Is_discontinued')
    disc_counter = Counter([r[disc_col].strip().upper() for r in all_rows])

    # Prices
    price_str_list = [r[col_idx['price(₹)']].strip() for r in all_rows]
    valid_prices = []
    invalid_prices = 0
    zero_prices = 0
    missing_prices = 0

    for p in price_str_list:
        if not p:
            missing_prices += 1
            continue
        try:
            val = float(p)
            if val == 0:
                zero_prices += 1
            valid_prices.append(val)
        except ValueError:
            invalid_prices += 1

    min_price = min(valid_prices) if valid_prices else None
    max_price = max(valid_prices) if valid_prices else None
    avg_price = sum(valid_prices) / len(valid_prices) if valid_prices else None

    # Print Summary Report
    print("=" * 60)
    print("      MEDICINE DATASET INSPECTION & VALIDATION REPORT     ")
    print("=" * 60)
    print(f"Total Rows: {total_rows}")
    print(f"Total Columns: {total_cols}")
    print(f"Column Names: {header}")
    print("\nData Types (Inferred):")
    print("  id: Integer")
    print("  name: String")
    print("  price(₹): Float")
    print("  Is_discontinued: Boolean (TRUE/FALSE strings)")
    print("  manufacturer_name: String")
    print("  type: String")
    print("  pack_size_label: String")
    print("  short_composition1: String")
    print("  short_composition2: String")

    print("\nMissing Values & Percentages:")
    for col in header:
        print(f"  {col:20s}: {missing_counts[col]:7d} missing ({missing_pcts[col]:6.2f}%)")

    print("\nKey Counts & Metrics:")
    print(f"  Duplicate Rows: {duplicate_rows}")
    print(f"  Empty Medicine Names: {empty_names}")
    print(f"  Unique Medicine Names: {unique_names}")
    print(f"  Duplicate Medicine Names: {duplicate_names}")
    print(f"  Empty Manufacturer Names: {empty_mfgs}")
    print(f"  Unique Manufacturers: {unique_mfgs}")
    print(f"  Empty Dosage/Type: {empty_types}")
    print(f"  Empty Compositions: {empty_comps}")
    print(f"  Unique Compositions: {unique_comps}")
    print(f"  Discontinued Status Breakdown: {dict(disc_counter)}")

    print("\nPrice Metrics:")
    print(f"  Valid Prices Count: {len(valid_prices)}")
    print(f"  Min Price: {min_price}")
    print(f"  Max Price: {max_price}")
    print(f"  Avg Price: {avg_price:.2f}")
    print(f"  Zero Price Count: {zero_prices}")
    print(f"  Missing Price Count: {missing_prices}")
    print(f"  Invalid/Non-Numeric Price Count: {invalid_prices}")

if __name__ == '__main__':
    run_full_dataset_inspection()
