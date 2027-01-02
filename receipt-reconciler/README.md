# Receipt & Invoice Reconciler

Small businesses lose hours matching payment screenshots and paper receipts to
what customers owe. This tool reads each one with Gemini, matches it to an open
order, and sends anything doubtful to a person.

![Review screen showing a part payment waiting for approval](images/review-screen.png)

*Review screen with made-up test data.*

## How it works

Customers send receipts to a Telegram bot, or the business owner uploads them.
Everything sent by a customer waits for approval.

```mermaid
flowchart LR
    A[Receipt, invoice or<br>transfer screenshot] --> B[Gemini extracts<br>customer, amount, date, reference]
    B --> C{Clean match to<br>an open order?}
    C -- Yes --> D[Order marked paid]
    C -- No --> E[Review screen:<br>correct, approve or delete]
    E -- Approve --> F[Order marked<br>paid or part-paid]
```

A receipt goes to review when:

- the model's confidence is below 8 out of 10
- the currency is not naira
- no open order matches the customer, or more than one fits equally well
- the amount differs from the balance owed by more than ₦1

A transaction reference that was already recorded is refused.

## Built with

Python, Gemini API (structured output), Pydantic, RapidFuzz, PostgreSQL
(Supabase), FastAPI, Streamlit, pytest.

## Testing so far

- Automated tests cover the data rules, extraction handling, matching, API and
  scoring, using stand-ins for Gemini.
- Tried by hand on 2 handwritten receipts and 2 OPay transfers. This is too few
  to quote an accuracy figure.
- Not yet tried: PDF invoices, GTBank and Moniepoint screenshots.

## Limits

- **It does not confirm that money arrived.** Screenshots can be faked, so check
  the bank account before releasing goods.
- It runs on one computer and has no login. Do not expose it to the internet.
- Orders are added one at a time, in the review screen's sidebar.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate      # Git Bash on Windows: source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env           # then add your Gemini key and database URL
pytest
```

In Supabase's SQL Editor, run `db/schema.sql`, then `db/seed.sql` for sample
orders. Check the connections with `python -m scripts.check_setup`.

In the code and database, `vendor_name` holds the customer's name.

## Use

| Task | Command |
|---|---|
| Upload through the API, at http://127.0.0.1:8000/docs | `python -m uvicorn app.api:app` |
| Review flagged receipts | `python -m streamlit run dashboard.py` |
| Preview one file | `python -m scripts.reconcile FILE` |
| Preview and save | `python -m scripts.reconcile FILE --save` |

## Telegram intake (n8n)

Customers send a photo or PDF to a Telegram bot. The workflow in
`n8n/telegram-receipts.json` checks for messages every 30 seconds, uploads each
file to the API and replies that it was received. Every customer upload waits
for the owner's approval, and the bot messages the customer once it is approved.
Run `db/002_telegram_chat.sql` and set `TELEGRAM_BOT_TOKEN` in `.env` for this.

![n8n workflow that takes receipts from Telegram to the API](images/telegram-workflow.png)

1. Create a bot with @BotFather and set `API_KEY` in `.env`.
2. Start the API on the same machine as n8n.
3. Import the workflow, fill in the **Settings** node and activate it.

The bot token is stored in the Settings node, so remove it before exporting or
sharing the workflow.

## Measure accuracy

1. Put test files in `data/samples/` (ignored by git).
2. Copy `data/ground_truth.example.json` to `data/ground_truth.json` and type
   the correct values for each file.
3. Run `python -m scripts.evaluate`.

## Next

- Test on 20–30 varied documents and publish the results
- Warn before adding the same order twice
