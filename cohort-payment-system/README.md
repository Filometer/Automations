# FiloTech AI Automation Cohort: Payment System

An n8n workflow that takes a participant from **enrollment form to verified payment**, with automatic collection of the second instalment 30 days later. It handles fee calculation, duplicate-enrollment protection, Paystack checkout, secure payment verification, payment tracking, confirmation emails and balance reminders, with no manual follow-up.

![Overview](images/overview.png)
![Workflow from n8n](images/payment_workflow.png)

## The problem it solves

Running a paid training cohort by hand means chasing payments, checking bank alerts, tracking who paid half, and remembering to chase the balance. This workflow replaces all of that:

- Participants enroll through a form and get a secure Paystack checkout link instantly.
- Every payment is **independently verified** before it is recorded, so a fake or tampered webhook cannot mark someone as paid.
- Instalment participants are tracked automatically and receive their balance link exactly 30 days after their first payment.
- Every state change is stored in n8n Data Tables, so there is always a clear record of who has paid what.

## Pricing logic

| Training format | Full fee | Pay in full | Instalment plan |
|---|---|---|---|
| Virtual | NGN 120,000 | NGN 120,000 now | NGN 60,000 now + NGN 60,000 after 30 days |
| Physical | NGN 180,000 | NGN 180,000 now | NGN 90,000 now + NGN 90,000 after 30 days |

The fee is calculated **on the server** from the training format, never taken from the request, so the amount cannot be tampered with.

## Architecture

The system is three connected flows in one workflow:

| Flow | Trigger | Purpose |
|---|---|---|
| **1. Enrollment & Checkout** | `POST /webhook/filo-cohort-enroll` | Validate, de-duplicate, calculate the fee, create the Paystack checkout, return the payment link |
| **2. Payment Verification** | `POST /webhook/filo-paystack-webhook` | Verify the payment with Paystack, record it once, update the participant, send the confirmation email |
| **3. Balance Reminder** | Continues from Flow 2 | Wait 30 days, re-check, and email a new payment link if the balance is still unpaid |

---

## Flow 1: Enrollment & Checkout

![Flow 1](images/flow-1-enrollment.png)

**Request**

```http
POST /webhook/filo-cohort-enroll
Content-Type: application/json

{
  "name": "Ada Okafor",
  "email": "ada@example.com",
  "phone": "08012345678",
  "training_format": "virtual",
  "payment_option": "installment"
}
```

**What happens**

1. **Validate & Calculate Amount** cleans the input (trims, lowercases the email), accepts alternative field names (`full_name`, `phone_number`, `format`), checks the name, email format, phone length, training format and payment option, then calculates the total fee and the first payment.
2. **Is Enrollment Valid?** sends bad requests to a `400` response that lists exactly what is wrong.
3. **Find Existing Enrollments / Check Already Enrolled** looks up the email and blocks the enrollment if the same person already has a `PARTIALLY PAID` or `FULLY PAID` record for the **same training format** (`409`). Someone who abandoned a checkout can still try again.
4. **Prepare Paystack Payload** generates a unique enrollment ID (`ENR-...`) and payment reference (`FILO-ENR-...-1`) and builds the Paystack payload. The amount is converted to kobo, and metadata (enrollment ID, name, phone, format, plan) travels with the transaction.
5. **Initialize Paystack Transaction** calls `POST /transaction/initialize`. It retries on failure and has a dedicated error path.
6. **Save Participant Record** and **Save Pending Transaction** store the participant (`PENDING`, nothing paid) and the pending transaction.
7. **Respond Checkout URL** returns the link to the form or website.

**Responses**

| Code | When | Body |
|---|---|---|
| `200` | Checkout created | `{ success, enrollment_id, reference, amount_ngn, total_fee_ngn, currency, checkout_url }` |
| `400` | Invalid details | `{ success: false, error, details: [...] }` |
| `409` | Already enrolled for this format | `{ success: false, error }` |
| `502` | Paystack unreachable after retries | `{ success: false, error }` |

---

## Flow 2: Paystack Webhook & Payment Verification

![Flow 2](images/flow-2-payment-verification.png)

This is the security-critical part. **The webhook event is never trusted.** It is only used as a signal that something happened.

1. **Extract Reference** pulls the payment reference out of the event and ignores events without one.
2. **Verify Paystack Transaction** calls `GET /transaction/verify/:reference` to fetch the real status directly from Paystack (with retries).
3. **Find Transaction Record** loads the transaction saved in Flow 1, including the amount we **expected** to receive.
4. **Evaluate Verification Result** decides what to do:

| Situation | Decision |
|---|---|
| Transaction already marked `SUCCESS` (duplicate webhook) | Ignore |
| Paystack says `success` **and** reference, currency (NGN) and amount (in kobo) all match what we stored | Process |
| Paystack says `success` but the amount, currency or reference does not match | Mark `AMOUNT_MISMATCH` |
| Paystack says `failed`, `abandoned` or `reversed` | Mark with that status |

5. **Claim Transaction (Idempotency Lock)** is an atomic update: it only flips the row to `SUCCESS` if it is **not already** `SUCCESS`. If Paystack sends the same webhook twice, or two arrive at once, only one can claim it, so money is **never double-counted**.
6. **Get Participant Record** and **Compute Payment Update** add the verified amount to what has been paid, work out the outstanding balance and set the status (`PARTIALLY PAID` or `FULLY PAID`). For a first instalment it also sets `balance_due_at = first payment time + 30 days`. It also builds the right confirmation email (instalment received, paid in full, or balance cleared).
7. **Update Participant Payment Status** writes the new totals and dates to the participant record.
8. **Send Payment Confirmation Email** emails the participant through Brevo with the amount received, total, amount paid so far, outstanding balance and due date.
9. **Balance Outstanding?** hands instalment participants over to Flow 3.

---

## Flow 3: 30-Day Balance Reminder

![Flow 3](images/flow-3-balance-reminder.png)

1. **Wait Until 30 Days After First Payment** pauses the execution and resumes at exactly `balance_due_at`.
2. **Re-check Current Payment Record** re-reads the participant, because they may have paid in the meantime.
3. **Balance Still Unpaid?** stops if the balance is cleared. Otherwise it continues.
4. **Prepare Balance Payment** creates a new reference (`FILO-ENR-...-BAL-...`) for the exact outstanding amount.
5. **Initialize Balance Paystack Transaction** creates a fresh Paystack checkout for the balance.
6. **Save Balance Transaction** stores it as a `BALANCE` transaction, and **Record Balance Reference & Reminder** logs the reference and the time the reminder was sent on the participant record.
7. **Send Balance Payment Link Email** emails the participant their secure payment link.

When the participant pays that link, Paystack calls the same webhook, and **Flow 2 verifies it the same way**, marking them `FULLY PAID`.

---

## Data model

The workflow uses two n8n Data Tables.

**`filo_cohort_participants`** (one row per enrollment)

| Column | Description |
|---|---|
| `enrollment_id` | Unique ID, e.g. `ENR-...` |
| `full_name`, `email`, `phone` | Participant details |
| `training_format` | `virtual` or `physical` |
| `payment_option` | `full` or `installment` |
| `total_fee`, `first_payment_amount` | Fee and first charge (NGN) |
| `amount_paid`, `outstanding_balance` | Running totals |
| `payment_status` | `PENDING`, `PARTIALLY PAID`, `FULLY PAID` |
| `first_reference`, `balance_reference` | Paystack references |
| `first_paid_at`, `balance_due_at`, `balance_paid_at` | Payment dates |
| `reminder_sent_at` | When the balance link was emailed |

**`filo_payment_transactions`** (one row per Paystack reference)

| Column | Description |
|---|---|
| `reference` | Unique Paystack reference (the idempotency key) |
| `enrollment_id` | Links back to the participant |
| `payment_type` | `FIRST` or `BALANCE` |
| `amount_expected`, `amount_paid`, `currency` | What we expected vs. what was verified |
| `status` | `PENDING`, `SUCCESS`, `FAILED`, `ABANDONED`, `REVERSED`, `AMOUNT_MISMATCH` |
| `gateway_status`, `paid_at` | Paystack's reported status and time |

## Reliability and security design

- **Server-side pricing.** The amount is derived from the training format, not from the client.
- **Webhook events are never trusted.** Every reference is re-verified directly with Paystack.
- **Amount, currency and reference are cross-checked** against the stored expected values, so underpayments and tampering are flagged as `AMOUNT_MISMATCH`.
- **Atomic idempotency lock** prevents duplicate webhooks from double-recording a payment.
- **Duplicate-enrollment guard** per email and training format.
- **Retries and error paths** on Paystack calls, with a clean `502` back to the user.
- **Secrets stay in n8n credentials.** The Paystack key is never written to emails, responses or tables.
- **Balance reminder re-checks first**, so nobody who already paid gets chased.

## Setup

1. In n8n, go to **Workflows → Import from File** and select `workflow.json`.
2. Create the two **Data Tables** above (`filo_cohort_participants`, `filo_payment_transactions`) and point the Data Table nodes at them.
3. Create the credentials and assign them to the nodes:
   - **Paystack**: *Custom Auth* credential that sends the header `Authorization: Bearer <your secret key>` (used by the three Paystack HTTP nodes).
   - **Brevo**: your Brevo API key, with a verified sender address on both email nodes.
4. In the **Paystack dashboard**, set the webhook URL to your n8n `/webhook/filo-paystack-webhook` production URL.
5. Point your enrollment form at `/webhook/filo-cohort-enroll`.
6. **Publish** the workflow.

## Testing

Use Paystack **test mode** keys first.

```bash
curl -X POST https://<your-n8n-host>/webhook/filo-cohort-enroll \
  -H "Content-Type: application/json" \
  -d '{"name":"Test User","email":"test@example.com","phone":"08012345678","training_format":"virtual","payment_option":"installment"}'
```

Open the returned `checkout_url` and pay with a Paystack test card. Then check that the participant row shows `PARTIALLY PAID`, the transaction row shows `SUCCESS`, and the confirmation email arrives. Repeating the same request should now return `409`.

## Tech stack

n8n · Paystack API · Brevo · n8n Data Tables · JavaScript (Code nodes)

## Author

**Amoo Samuel Akinkunmi**: Automation & AI Agent Developer
[LinkedIn](https://www.linkedin.com/in/amoo-samuel-akinkunmi-2026now) · filometer95@gmail.com
