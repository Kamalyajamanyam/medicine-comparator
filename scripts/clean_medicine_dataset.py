import os
import sys
import re
import pandas as pd
from collections import Counter

# Ensure UTF-8 output encoding for Windows terminal
sys.stdout.reconfigure(encoding='utf-8')

RAW_CSV_PATH = 'data/indian_medicine_data.csv'
CLEANED_CSV_PATH = 'data/cleaned_medicines.csv'

# Pre-compile composition parsing regex
# Matches ingredient name and parenthesized strength at the end of the string
COMP_REGEX = re.compile(r'^(.*?)\(([^()]*?)\)\s*$')

# Pre-compile dosage form patterns in order of specificity
DOSAGE_FORM_PATTERNS = [
    (re.compile(r'\beye\s+drops?\b', re.I), 'Eye Drop'),
    (re.compile(r'\bear\s+drops?\b', re.I), 'Ear Drop'),
    (re.compile(r'\bnasal\s+spray\b', re.I), 'Nasal Spray'),
    (re.compile(r'\bnasal\s+drops?\b', re.I), 'Nasal Drop'),
    (re.compile(r'\bdusting\s+powder\b', re.I), 'Dusting Powder'),
    (re.compile(r'\boral\s+suspension\b', re.I), 'Suspension'),
    (re.compile(r'\boral\s+solution\b', re.I), 'Solution'),
    (re.compile(r'\brespules?\b', re.I), 'Respules'),
    (re.compile(r'\brotacaps?|\binstacaps?\b', re.I), 'Inhaler'),
    (re.compile(r'\binhalers?\b', re.I), 'Inhaler'),
    (re.compile(r'\binfusion\b', re.I), 'Infusion'),
    (re.compile(r'\bsuppositor(?:y|ies)\b', re.I), 'Suppository'),
    (re.compile(r'\bpessar(?:y|ies)\b', re.I), 'Pessary'),
    (re.compile(r'\bmouthwash\b', re.I), 'Mouthwash'),
    (re.compile(r'\bshampoo\b', re.I), 'Shampoo'),
    (re.compile(r'\bsoap\b', re.I), 'Soap'),
    (re.compile(r'\bsachet\b|\bgranules?\b', re.I), 'Granules'),
    (re.compile(r'\bpatch(?:es)?\b', re.I), 'Patch'),
    (re.compile(r'\bspray\b', re.I), 'Spray'),
    (re.compile(r'\bpowder\b', re.I), 'Powder'),
    (re.compile(r'\bointment\b', re.I), 'Ointment'),
    (re.compile(r'\bcream\b', re.I), 'Cream'),
    (re.compile(r'\bgel\b', re.I), 'Gel'),
    (re.compile(r'\blotion\b', re.I), 'Lotion'),
    (re.compile(r'\binjection\b|\bvial\b|\bampoule\b', re.I), 'Injection'),
    (re.compile(r'\bsyrup\b|\bexpectorant\b', re.I), 'Syrup'),
    (re.compile(r'\bsuspension\b', re.I), 'Suspension'),
    (re.compile(r'\bsolution\b|\bliquid\b', re.I), 'Solution'),
    (re.compile(r'\bcapsules?\b|\bcap\b', re.I), 'Capsule'),
    (re.compile(r'\btablets?\b|\btab\b', re.I), 'Tablet'),
    (re.compile(r'\bdrops?\b', re.I), 'Drops'),
    (re.compile(r'\blozenges?\b', re.I), 'Lozenge'),
    (re.compile(r'\bkit\b|\bcombipack\b', re.I), 'Kit')
]

def clean_text(val):
    if pd.isna(val) or val is None:
        return ""
    text = str(val).strip()
    return re.sub(r'\s+', ' ', text)

def parse_composition(comp_val):
    text = clean_text(comp_val)
    if not text:
        return "", ""
    match = COMP_REGEX.search(text)
    if match:
        ing_name = clean_text(match.group(1))
        st_val = clean_text(match.group(2))
        if st_val.upper() == 'NA' or not st_val:
            st_val = ""
        return ing_name, st_val
    else:
        return text, ""

def extract_dosage_form(pack_val, name_val):
    combined = f"{clean_text(pack_val)} {clean_text(name_val)}"
    for regex, label in DOSAGE_FORM_PATTERNS:
        if regex.search(combined):
            return label
    return "Unknown"

def process_price(price_val):
    if pd.isna(price_val) or price_val is None or str(price_val).strip() == '':
        return 0.0, "INVALID"
    try:
        val = float(price_val)
        if val < 0:
            return val, "INVALID"
        elif val == 0.0:
            return 0.0, "ZERO"
        else:
            return val, "VALID"
    except (ValueError, TypeError):
        return 0.0, "INVALID"

def process_discontinued(disc_val):
    if pd.isna(disc_val) or disc_val is None:
        return False
    return str(disc_val).strip().upper() == 'TRUE'

def run_cleaning_pipeline():
    print(f"Reading raw dataset from: {RAW_CSV_PATH}")
    df_raw = pd.read_csv(RAW_CSV_PATH, dtype=str)
    total_input_rows = len(df_raw)
    print(f"Total input rows read: {total_input_rows:,}")

    # Prepare lists for new columns
    source_ids = []
    brand_names = []
    generic_names = []
    active_ingredients = []
    strengths = []
    ing1_names = []
    ing1_strengths = []
    ing2_names = []
    ing2_strengths = []
    dosage_forms = []
    manufacturers = []
    prices = []
    price_statuses = []
    is_discontinued_list = []
    pack_sizes = []
    source_datasets = []

    raw_names = []
    raw_comp1s = []
    raw_comp2s = []
    raw_pack_sizes = []
    raw_manufacturers = []

    # Process row by row efficiently
    for idx, row in df_raw.iterrows():
        # Traceability columns
        s_id = clean_text(row.get('id', ''))
        r_name = clean_text(row.get('name', ''))
        r_comp1 = clean_text(row.get('short_composition1', ''))
        r_comp2 = clean_text(row.get('short_composition2', ''))
        r_pack = clean_text(row.get('pack_size_label', ''))
        r_mfg = clean_text(row.get('manufacturer_name', ''))

        source_ids.append(s_id)
        raw_names.append(r_name)
        raw_comp1s.append(r_comp1)
        raw_comp2s.append(r_comp2)
        raw_pack_sizes.append(r_pack)
        raw_manufacturers.append(r_mfg)

        # 2. Clean brand_name & manufacturer
        b_name = r_name
        mfg = r_mfg

        brand_names.append(b_name)
        manufacturers.append(mfg)

        # 4 & 5. Parse Ingredient 1 & Ingredient 2
        i1_name, i1_st = parse_composition(r_comp1)
        i2_name, i2_st = parse_composition(r_comp2)

        ing1_names.append(i1_name)
        ing1_strengths.append(i1_st)
        ing2_names.append(i2_name)
        ing2_strengths.append(i2_st)

        # 6. Active Ingredient & Strength Combinations
        if i2_name:
            act_ing = f"{i1_name} + {i2_name}" if i1_name else i2_name
            if i1_st and i2_st:
                comb_st = f"{i1_st} + {i2_st}"
            elif i1_st:
                comb_st = i1_st
            elif i2_st:
                comb_st = i2_st
            else:
                comb_st = ""
        else:
            act_ing = i1_name
            comb_st = i1_st

        active_ingredients.append(act_ing)
        strengths.append(comb_st)

        # 7. Generic Name (Matches normalized active ingredient combination)
        generic_names.append(act_ing)

        # 8. Dosage Form
        d_form = extract_dosage_form(r_pack, r_name)
        dosage_forms.append(d_form)

        # 9. Price
        p_val, p_status = process_price(row.get('price(₹)', ''))
        prices.append(p_val)
        price_statuses.append(p_status)

        # 10. Discontinued Status
        disc = process_discontinued(row.get('Is_discontinued', ''))
        is_discontinued_list.append(disc)

        # 11. Pack Size
        pack_sizes.append(r_pack)

        # 12. Source Dataset
        source_datasets.append("Indian Medicine Dataset")

    # Build output DataFrame
    df_cleaned = pd.DataFrame({
        'source_id': source_ids,
        'brand_name': brand_names,
        'generic_name': generic_names,
        'active_ingredient': active_ingredients,
        'strength': strengths,
        'ingredient_1_name': ing1_names,
        'ingredient_1_strength': ing1_strengths,
        'ingredient_2_name': ing2_names,
        'ingredient_2_strength': ing2_strengths,
        'dosage_form': dosage_forms,
        'manufacturer': manufacturers,
        'price': prices,
        'price_validation_status': price_statuses,
        'is_discontinued': is_discontinued_list,
        'pack_size': pack_sizes,
        'source_dataset': source_datasets,
        'raw_name': raw_names,
        'raw_composition1': raw_comp1s,
        'raw_composition2': raw_comp2s,
        'raw_pack_size': raw_pack_sizes,
        'raw_manufacturer': raw_manufacturers
    })

    # Save to CSV safely
    os.makedirs('data', exist_ok=True)
    df_cleaned.to_csv(CLEANED_CSV_PATH, index=False, encoding='utf-8')
    print(f"Successfully saved cleaned dataset to: {CLEANED_CSV_PATH}")

    # Calculate validation metrics
    total_output_rows = len(df_cleaned)
    rows_dropped = total_input_rows - total_output_rows
    missing_brand_name = sum(df_cleaned['brand_name'] == '')
    missing_act_ing = sum(df_cleaned['active_ingredient'] == '')
    missing_strength = sum(df_cleaned['strength'] == '')
    unknown_dosage_form = sum(df_cleaned['dosage_form'] == 'Unknown')
    missing_mfg = sum(df_cleaned['manufacturer'] == '')
    invalid_price_cnt = sum(df_cleaned['price_validation_status'] == 'INVALID')
    zero_price_cnt = sum(df_cleaned['price_validation_status'] == 'ZERO')
    comb_cnt = sum(df_cleaned['ingredient_2_name'] != '')
    single_cnt = sum(df_cleaned['ingredient_2_name'] == '')
    disc_cnt = sum(df_cleaned['is_discontinued'] == True)
    duplicate_brand_names = total_output_rows - df_cleaned['brand_name'].nunique()
    duplicate_brand_mfg = total_output_rows - df_cleaned.groupby(['brand_name', 'manufacturer']).ngroups

    # Validation Output
    print("\n" + "=" * 60)
    print("           DATASET VALIDATION & SUMMARY           ")
    print("=" * 60)
    print(f"Total input rows                      : {total_input_rows:,}")
    print(f"Total output rows                     : {total_output_rows:,}")
    print(f"Rows dropped                          : {rows_dropped}")
    print(f"Rows with missing brand_name          : {missing_brand_name}")
    print(f"Rows with missing active_ingredient   : {missing_act_ing}")
    print(f"Rows with missing strength            : {missing_strength:,}")
    print(f"Rows with Unknown dosage_form         : {unknown_dosage_form:,}")
    print(f"Rows with missing manufacturer        : {missing_mfg}")
    print(f"Rows with invalid price               : {invalid_price_cnt}")
    print(f"Rows with zero price                  : {zero_price_cnt}")
    print(f"Rows with combination ingredients     : {comb_cnt:,}")
    print(f"Rows with single ingredients          : {single_cnt:,}")
    print(f"Rows with discontinued medicines      : {disc_cnt:,}")
    print(f"Duplicate brand names                 : {duplicate_brand_names:,}")
    print(f"Duplicate brand + manufacturer pairs  : {duplicate_brand_mfg:,}")

    # Requirement 16: Show 20 Transformed Examples
    print("\n" + "=" * 60)
    print("           SAMPLE TRANSFORMED EXAMPLES (20)           ")
    print("=" * 60)

    # Select specific representative indices
    # 1. Single ingredient tablet
    # 2. Combination tablet
    # 3. Syrup
    # 4. Injection
    # 5. Cream
    # 6. Percentage strength
    # 7. mg/5ml strength
    # 8. IU strength
    # 9. NA strength
    # 10. Combination medicine
    
    sample_indices = []
    
    # 1. Single tab
    idx_single_tab = df_cleaned[(df_cleaned['ingredient_2_name'] == '') & (df_cleaned['dosage_form'] == 'Tablet')].index[0]
    sample_indices.append(idx_single_tab)

    # 2. Comb tab
    idx_comb_tab = df_cleaned[(df_cleaned['ingredient_2_name'] != '') & (df_cleaned['dosage_form'] == 'Tablet')].index[0]
    sample_indices.append(idx_comb_tab)

    # 3. Syrup
    idx_syrup = df_cleaned[df_cleaned['dosage_form'] == 'Syrup'].index[0]
    sample_indices.append(idx_syrup)

    # 4. Injection
    idx_inj = df_cleaned[df_cleaned['dosage_form'] == 'Injection'].index[0]
    sample_indices.append(idx_inj)

    # 5. Cream
    idx_cream = df_cleaned[df_cleaned['dosage_form'] == 'Cream'].index[0]
    sample_indices.append(idx_cream)

    # 6. Percentage strength
    idx_pct = df_cleaned[df_cleaned['strength'].str.contains('%', na=False)].index[0]
    sample_indices.append(idx_pct)

    # 7. mg/5ml strength
    idx_5ml = df_cleaned[df_cleaned['strength'].str.contains('/5ml', na=False)].index[0]
    sample_indices.append(idx_5ml)

    # 8. IU strength
    idx_iu = df_cleaned[df_cleaned['strength'].str.contains('IU', case=False, na=False)].index[0]
    sample_indices.append(idx_iu)

    # 9. NA strength (empty strength)
    idx_na = df_cleaned[df_cleaned['strength'] == ''].index[0]
    sample_indices.append(idx_na)

    # 10. Comb medicine
    idx_comb = df_cleaned[df_cleaned['ingredient_2_name'] != ''].index[1]
    sample_indices.append(idx_comb)

    # Fill remaining up to 20 with varied indices
    for i in range(10, 20):
        idx_other = (i * 12500) % total_output_rows
        if idx_other not in sample_indices:
            sample_indices.append(idx_other)

    sample_df = df_cleaned.loc[sample_indices]

    for i, (_, row) in enumerate(sample_df.iterrows(), 1):
        print(f"\n--- Example {i} ---")
        print(f"Raw name           : {row['raw_name']}")
        print(f"Ingredient 1       : {row['ingredient_1_name']}")
        print(f"Strength 1         : {row['ingredient_1_strength']}")
        print(f"Ingredient 2       : {row['ingredient_2_name']}")
        print(f"Strength 2         : {row['ingredient_2_strength']}")
        print(f"Active ingredient  : {row['active_ingredient']}")
        print(f"Strength           : {row['strength']}")
        print(f"Dosage form        : {row['dosage_form']}")
        print(f"Price              : ₹{row['price']}")

    # Requirement 17: Final Data Quality Report
    print("\n" + "=" * 60)
    print("DATASET CLEANING COMPLETE")
    print("=" * 60)
    print(f"Input: {total_input_rows:,}")
    print(f"Output: {total_output_rows:,}")
    print(f"Dropped: {rows_dropped}")
    print(f"Combination medicines: {comb_cnt:,}")
    print(f"Unknown dosage forms: {unknown_dosage_form:,}")
    print(f"Invalid prices: {invalid_price_cnt}")
    print(f"Zero prices: {zero_price_cnt}")
    print(f"Missing strengths: {missing_strength:,}")
    print("=" * 60)

if __name__ == '__main__':
    run_cleaning_pipeline()
