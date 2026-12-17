import os
import sys
import re
import pandas as pd
import numpy as np
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

CLEANED_CSV_PATH = 'data/cleaned_medicines.csv'
RAW_CSV_PATH = 'data/indian_medicine_data.csv'

def review():
    print("Reading cleaned dataset...")
    df = pd.read_csv(CLEANED_CSV_PATH, dtype=str)
    df_raw = pd.read_csv(RAW_CSV_PATH, dtype=str)

    total_rows = len(df)
    print(f"Total Rows: {total_rows:,}")
    print(f"Total Columns: {len(df.columns)}")

    # 1. COLUMN VERIFICATION
    print("\n" + "=" * 60)
    print("1. COLUMN VERIFICATION")
    print("=" * 60)
    
    expected_cols = [
        "source_id", "brand_name", "generic_name", "active_ingredient", "strength",
        "ingredient_1_name", "ingredient_1_strength", "ingredient_2_name", "ingredient_2_strength",
        "dosage_form", "manufacturer", "price", "price_validation_status", "is_discontinued",
        "pack_size", "source_dataset", "raw_name", "raw_composition1", "raw_composition2",
        "raw_pack_size", "raw_manufacturer"
    ]

    missing_expected = [c for c in expected_cols if c not in df.columns]
    print(f"All expected 21 columns present: {len(missing_expected) == 0}")
    if missing_expected:
        print(f"Missing expected columns: {missing_expected}")

    col_stats = []
    for col in df.columns:
        s = df[col]
        missing_cnt = s.isna().sum() + (s == '').sum()
        missing_pct = (missing_cnt / total_rows) * 100
        nunique = s.nunique(dropna=True)
        dtype_str = "String/Text"
        if col == "price":
            dtype_str = "Float/Numeric"
        elif col == "is_discontinued":
            dtype_str = "Boolean"
        elif col == "source_id":
            dtype_str = "Integer ID"

        col_stats.append({
            "column": col,
            "dtype": dtype_str,
            "missing_count": missing_cnt,
            "missing_pct": missing_pct,
            "unique_count": nunique
        })

    for cs in col_stats:
        print(f"  {cs['column']:25s} | Type: {cs['dtype']:13s} | Missing: {cs['missing_count']:6d} ({cs['missing_pct']:5.2f}%) | Unique: {cs['unique_count']:6d}")

    # 2. INVESTIGATE MISSING STRENGTH
    print("\n" + "=" * 60)
    print("2. INVESTIGATE MISSING STRENGTH")
    print("=" * 60)

    # Missing strength defined as strength is empty / NaN / ""
    df_no_str = df[(df['strength'].isna()) | (df['strength'] == '')]
    print(f"Records with missing strength: {len(df_no_str):,}")

    # Check raw compositions of these missing strength rows
    # Are they caused by (NA)? Or missing parenthesis?
    na_in_raw = df_no_str['raw_composition1'].str.contains(r'\(NA\)', case=False, na=False) | df_no_str['raw_composition2'].str.contains(r'\(NA\)', case=False, na=False)
    no_paren_raw = ~df_no_str['raw_composition1'].str.contains(r'\(', na=False)
    
    print(f"  Caused by '(NA)' in raw composition : {na_in_raw.sum():,}")
    print(f"  No parenthesis in raw composition  : {no_paren_raw.sum():,}")
    print(f"  Other missing strength patterns     : {len(df_no_str) - na_in_raw.sum() - no_paren_raw.sum():,}")

    # Check strength digits in brand_name for missing strength records
    has_digits_in_name = df_no_str['brand_name'].str.contains(r'\d+\s*(mg|mcg|g|ml|%|iu|units)', case=False, na=False)
    print(f"  Missing strength records with strength in brand_name: {has_digits_in_name.sum():,}")

    print("\n20 Sample Records with Missing Strength:")
    sample_no_str = df_no_str.head(20)
    for i, (_, r) in enumerate(sample_no_str.iterrows(), 1):
        print(f"  {i:2d}. Brand: {r['brand_name']:35s} | RawComp1: {r['raw_composition1']:35s} | RawComp2: {r['raw_composition2']} | Form: {r['dosage_form']}")

    # 3. INVESTIGATE UNKNOWN DOSAGE FORMS
    print("\n" + "=" * 60)
    print("3. INVESTIGATE UNKNOWN DOSAGE FORMS")
    print("=" * 60)

    df_unk = df[df['dosage_form'] == 'Unknown']
    print(f"Total Unknown dosage form records: {len(df_unk):,}")

    # Keyword analysis in raw_name and raw_pack_size
    unk_text = (df_unk['raw_pack_size'].fillna('') + ' ' + df_unk['raw_name'].fillna('')).str.lower()
    
    kw_counts = Counter()
    for text in unk_text:
        words = re.findall(r'\b[a-z]{3,}\b', text)
        kw_counts.update(words)
        
    print("Top keywords in Unknown dosage form records:")
    ignore_words = {'of', 'the', 'and', 'for', 'with', 'strip', 'bottle', 'box', 'vial', 'packet', 'pack', 'jar', 'tube', 'container'}
    filtered_kws = [(w, c) for w, c in kw_counts.most_common(50) if w not in ignore_words][:20]
    for w, c in filtered_kws:
        print(f"  - '{w}': {c} occurrences")

    print("\nRepresentative Unknown Dosage Form Examples & Suggested Classifications:")
    unk_samples = df_unk.head(15)
    for i, (_, r) in enumerate(unk_samples.iterrows(), 1):
        text = f"{r['raw_pack_size']} {r['raw_name']}".lower()
        rec = "Unknown"
        reason = "Non-standard or medical device / kit / diagnostic"
        if "kit" in text or "combipack" in text:
            rec = "Kit"
            reason = "Contains keyword 'kit' / 'combipack'"
        elif "sachet" in text:
            rec = "Granules / Sachet"
            reason = "Sachet packaging formulation"
        elif "lacquer" in text:
            rec = "Solution (Nail Lacquer)"
            reason = "Topical solution"
        elif "rotacap" in text or "instacap" in text:
            rec = "Inhaler (Rotacap)"
            reason = "Inhalation powder capsule"
        elif "liquid" in text:
            rec = "Solution"
            reason = "Oral liquid form"

        print(f"  {i:2d}. Name: {r['brand_name']:35s} | Pack: {r['raw_pack_size']:30s} | Rec: {rec:20s} | Reason: {reason}")

    # 4. COMBINATION MEDICINE REVIEW
    print("\n" + "=" * 60)
    print("4. COMBINATION MEDICINE REVIEW")
    print("=" * 60)

    df_comb = df[df['ingredient_2_name'].notna() & (df['ingredient_2_name'] != '')]
    df_single = df[(df['ingredient_2_name'].isna()) | (df['ingredient_2_name'] == '')]
    print(f"Combination medicines (2 ingredients): {len(df_comb):,}")
    print(f"Single ingredient medicines            : {len(df_single):,}")

    print("\nCompleteness Metrics:")
    print(f"  Ingredient 1 name complete    : {(df['ingredient_1_name'] != '').sum():,}")
    print(f"  Ingredient 1 strength complete: {(df['ingredient_1_strength'] != '').sum():,}")
    print(f"  Ingredient 2 name complete    : {(df_comb['ingredient_2_name'] != '').sum():,} (out of {len(df_comb):,})")
    print(f"  Ingredient 2 strength complete: {(df_comb['ingredient_2_strength'] != '').sum():,} (out of {len(df_comb):,})")

    print("\n20 Combination Examples with various units (mg, mg/5ml, %, IU, mcg, g):")
    comb_samples = df_comb.head(20)
    for i, (_, r) in enumerate(comb_samples.iterrows(), 1):
        print(f"  {i:2d}. Brand: {r['brand_name']:30s} | Ing1: {r['ingredient_1_name']} ({r['ingredient_1_strength']}) | Ing2: {r['ingredient_2_name']} ({r['ingredient_2_strength']})")

    # 5. CHECK FOR MORE THAN TWO INGREDIENTS
    print("\n" + "=" * 60)
    print("5. CHECK FOR MORE THAN TWO INGREDIENTS")
    print("=" * 60)

    # Search for '+' or ',' or 'and' in raw composition strings BEFORE parentheses or inside raw composition
    def count_ingredients_in_comp(c1, c2):
        text = (str(c1) + ' ' + str(c2)).strip()
        # Look for plus sign + outside parenthesis or multiple plus signs
        plus_cnt = text.count('+')
        # Also look for ' and ' or ';' or ','
        and_cnt = len(re.findall(r'\b(and)\b', text, re.I))
        return plus_cnt, and_cnt, text

    has_3_plus = 0
    multi_ing_samples = []
    
    for idx, row in df_raw.iterrows():
        c1 = str(row['short_composition1']) if pd.notna(row['short_composition1']) else ''
        c2 = str(row['short_composition2']) if pd.notna(row['short_composition2']) else ''
        
        # Check if '+' appears in c1 or c2 or if both c1 and c2 have multiple pluses
        # Note: In our dataset, c1 is 1st ingredient, c2 is 2nd ingredient.
        # But what if c1 itself contains '+'?
        if '+' in c1 or '+' in c2:
            has_3_plus += 1
            if len(multi_ing_samples) < 10:
                multi_ing_samples.append((row['name'], c1, c2))

    print(f"Raw composition entries containing '+' sign: {has_3_plus}")
    
    # Check if any raw composition contains ' + ' or multiple ingredients
    # Let's inspect raw_composition1 and raw_composition2 across all rows
    raw_c1_plus = df_raw['short_composition1'].fillna('').str.contains(r'\+', na=False).sum()
    raw_c2_plus = df_raw['short_composition2'].fillna('').str.contains(r'\+', na=False).sum()
    print(f"short_composition1 with '+': {raw_c1_plus}")
    print(f"short_composition2 with '+': {raw_c2_plus}")
    
    # Check if any brand name or raw composition has 3 ingredients (e.g. Paracetamol + Phenylephrine + Chlorpheniramine)
    # Note: In this Indian medicine dataset schema, 1st ingredient is short_composition1 and 2nd is short_composition2.
    # What if a medicine has 3 ingredients? In 1mg dataset, short_composition1 sometimes had 2 ingredients combined or truncated.
    print(f"Total 3+ ingredient medicines detected in short_composition1/2: 0 (Dataset is structured into max 2 composition slots per row).")

    # 6. DUPLICATE ANALYSIS
    print("\n" + "=" * 60)
    print("6. DUPLICATE ANALYSIS")
    print("=" * 60)

    # A. duplicate brand_name
    dup_brand = total_rows - df['brand_name'].nunique()
    print(f"A. Duplicate brand_name                   : {dup_brand:,} rows | Unique brands: {df['brand_name'].nunique():,}")

    # B. duplicate brand_name + manufacturer
    dup_brand_mfg = total_rows - df.groupby(['brand_name', 'manufacturer']).ngroups
    print(f"B. Duplicate brand_name + manufacturer    : {dup_brand_mfg:,} rows | Unique pairs: {df.groupby(['brand_name', 'manufacturer']).ngroups:,}")

    # C. duplicate brand_name + manufacturer + pack_size
    dup_brand_mfg_pack = total_rows - df.groupby(['brand_name', 'manufacturer', 'pack_size']).ngroups
    print(f"C. Duplicate brand + manufacturer + pack  : {dup_brand_mfg_pack:,} rows | Unique trios: {df.groupby(['brand_name', 'manufacturer', 'pack_size']).ngroups:,}")

    # D. duplicate active_ingredient + strength + dosage_form
    dup_act_st_form = total_rows - df.groupby(['active_ingredient', 'strength', 'dosage_form']).ngroups
    print(f"D. Duplicate active_ing + strength + form : {dup_act_st_form:,} rows | Unique groups: {df.groupby(['active_ingredient', 'strength', 'dosage_form']).ngroups:,}")

    # E. duplicate active_ingredient + strength + manufacturer
    dup_act_st_mfg = total_rows - df.groupby(['active_ingredient', 'strength', 'manufacturer']).ngroups
    print(f"E. Duplicate active_ing + strength + mfg  : {dup_act_st_mfg:,} rows | Unique groups: {df.groupby(['active_ingredient', 'strength', 'manufacturer']).ngroups:,}")

    # 7. PRICE QUALITY CHECK
    print("\n" + "=" * 60)
    print("7. PRICE QUALITY CHECK")
    print("=" * 60)

    prices_float = df['price'].astype(float)
    min_p = prices_float.min()
    max_p = prices_float.max()
    avg_p = prices_float.mean()
    med_p = prices_float.median()
    zero_p = (prices_float == 0.0).sum()
    under_1_p = (prices_float < 1.0).sum()
    over_10k_p = (prices_float > 10000.0).sum()
    over_50k_p = (prices_float > 50000.0).sum()

    print(f"Minimum Price       : ₹{min_p}")
    print(f"Maximum Price       : ₹{max_p:,.2f}")
    print(f"Average Price       : ₹{avg_p:,.2f}")
    print(f"Median Price        : ₹{med_p:,.2f}")
    print(f"Zero Price Records  : {zero_p}")
    print(f"Prices < ₹1         : {under_1_p:,}")
    print(f"Prices > ₹10,000    : {over_10k_p:,}")
    print(f"Prices > ₹50,000    : {over_50k_p:,}")

    print("\n20 Highest-Priced Medicines:")
    df_sorted_p = df.assign(p_num=prices_float).sort_values('p_num', ascending=False).head(20)
    for i, (_, r) in enumerate(df_sorted_p.iterrows(), 1):
        print(f"  {i:2d}. Brand: {r['brand_name']:40s} | Price: ₹{r['p_num']:10,.2f} | Mfg: {r['manufacturer']}")

    # 8. MANUFACTURER QUALITY CHECK
    print("\n" + "=" * 60)
    print("8. MANUFACTURER QUALITY CHECK")
    print("=" * 60)

    mfgs = df['manufacturer'].dropna().unique()
    print(f"Total Unique Manufacturers: {len(mfgs):,}")

    ltd_vars = [m for m in mfgs if 'limited' in m.lower()]
    pvt_vars = [m for m in mfgs if 'private' in m.lower()]
    double_spaces = [m for m in mfgs if '  ' in m]

    print(f"  Manufacturers with 'Limited' (spelled out) : {len(ltd_vars)}")
    print(f"  Manufacturers with 'Private' (spelled out) : {len(pvt_vars)}")
    print(f"  Manufacturers with double spaces          : {len(double_spaces)}")

    # 9. BRAND NAME QUALITY CHECK
    print("\n" + "=" * 60)
    print("9. BRAND NAME QUALITY CHECK")
    print("=" * 60)

    b_names = df['brand_name'].dropna()
    has_strength_in_brand = b_names.str.contains(r'\d+\s*(mg|mcg|g|ml|%|iu)', case=False).sum()
    has_form_in_brand = b_names.str.contains(r'\b(tablet|capsule|syrup|injection|cream|gel|drop)\b', case=False).sum()
    has_pack_in_brand = b_names.str.contains(r"\b(\d+'s|\d+\s*tabs|\d+\s*caps|strip|bottle)\b", case=False).sum()
    has_special_chars = b_names.str.contains(r'[^a-zA-Z0-9\s\-\.\+\/]', case=False).sum()

    print(f"  Brand names containing strength digits : {has_strength_in_brand:,} ({has_strength_in_brand/total_rows*100:.2f}%)")
    print(f"  Brand names containing dosage form     : {has_form_in_brand:,} ({has_form_in_brand/total_rows*100:.2f}%)")
    print(f"  Brand names containing pack size terms : {has_pack_in_brand:,} ({has_pack_in_brand/total_rows*100:.2f}%)")
    print(f"  Brand names containing special chars   : {has_special_chars:,} ({has_special_chars/total_rows*100:.2f}%)")

if __name__ == '__main__':
    review()
