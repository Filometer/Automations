# Receipt & Invoice Reconciler

Reads receipts, PDF invoices and bank transfer screenshots, matches them to
expected orders, and sends doubtful cases to a person for review.

It tracks money **customers pay you**. In the code and database, `vendor_name`
holds the customer's name.

## Status

- [x] Phase 1: schemas, database tables, test data format
- [x] Phase 2: vision extraction and reconciliation
- [x] Phase 3: API, review dashboard, evaluation script

## Setup

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## Database

Create a Supabase project, then run `db/schema.sql` and `db/seed.sql` in its
SQL Editor.

## Test dataset

1. Put 20-30 files in `data/samples/` (ignored by git).
2. Copy `data/ground_truth.example.json` to `data/ground_truth.json` and type
   the correct values for each file.
3. Run `python -m scripts.validate_ground_truth`.

## Reconcile a file

```bash
python -m scripts.reconcile data/samples/001_handwritten.jpg          # preview
python -m scripts.reconcile data/samples/001_handwritten.jpg --save   # store it
```

## Run the API

```bash
python -m uvicorn app.api:app
```

Open http://127.0.0.1:8000/docs to upload a file. The API has no login, so
keep it on your own computer.

## Review flagged receipts

```bash
python -m streamlit run dashboard.py
```

## Measure accuracy

After filling in the test dataset:

```bash
python -m scripts.evaluate
```
