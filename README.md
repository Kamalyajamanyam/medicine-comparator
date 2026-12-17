# Medicine Comparator

A web-based application for comparing generic and branded medicines based on their active ingredients, strength, dosage form, manufacturer, pricing, and available evidence.

The goal is to make medicine information easier to understand and help users explore potential cost-saving alternatives using documented information.

## Overview

Branded and generic medicines can contain the same active ingredients, but their prices and manufacturers may differ. Finding and comparing this information can be difficult.

Medicine Comparator aims to organize this information in one place and provide a structured comparison to support informed exploration.

## Key Features

- Search for medicines by name.
- Identify generic names and active ingredients.
- Compare medicine strengths and dosage forms.
- View manufacturer information.
- Explore available medicine pricing information.
- Present medicine details in a structured comparison.
- Organize medicine data using a PostgreSQL database.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL |
| Data Processing | Python, Pandas |
| Version Control | Git, GitHub |

## Project Structure

```text
medicine-comparator/
│
├── docs/
│   ├── step9_schema_design.md
│   └── step9b_migration_plan.md
│
├── models/
│   ├── __init__.py
│   └── medicine.py
│
├── scripts/
│   ├── clean_medicine_dataset.py
│   ├── import_medicines.py
│   ├── inspect_dataset.py
│   ├── migrate_database.py
│   ├── review_cleaned_dataset.py
│   └── validate_database.py
│
├── static/
│   ├── css/
│   └── js/
│
├── templates/
│   └── index.html
│
├── app.py
├── config.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## Getting Started

### Prerequisites

- Python 3.10 or later
- PostgreSQL
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Kamalyajamanyam/medicine-comparator.git
```

```bash
cd medicine-comparator
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Configure the required database connection and application secret key.

### 5. Configure PostgreSQL

Create a PostgreSQL database named:

```sql
CREATE DATABASE medicine_comparator;
```

Configure the database connection in your environment variables.

Run the project's database migration and setup scripts as required.

### 6. Run the application

```bash
python app.py
```

Open the local URL displayed by Flask in your browser.

## Database

The application uses PostgreSQL to organize medicine information.

The medicine data model includes fields such as:

- Brand name
- Generic name
- Active ingredient
- Strength
- Dosage form
- Manufacturer
- Creation timestamp

## Important Note

This project is intended for medicine information and comparison purposes only. Price similarity or shared active ingredients should not be interpreted as proof of therapeutic equivalence.

Users should consult qualified healthcare professionals before changing or substituting prescribed medicines.

## Future Enhancements

- Integration with verified medicine pricing sources.
- Regulatory and bioequivalence evidence references.
- Improved medicine search and filtering.
- Detailed comparison reports.
- AI-assisted evidence retrieval with source references.

## Author

**Y. Kamal Kishore**

GitHub: [Kamalyajamanyam](https://github.com/Kamalyajamanyam)

---

*Medicine Comparator — Making medicine information easier to explore and compare.*
