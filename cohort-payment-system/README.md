# FiloTech AI Automation Cohort – Payment System

n8n workflow that handles enrollment and payment for the FiloTech Analytics AI Automation cohort.

## What it does
1. **Enrollment webhook** – validates the enrollment, calculates the amount, and blocks duplicate enrollments (409).
2. **Paystack checkout** – initializes a Paystack transaction, saves the participant and a pending transaction, and returns the checkout URL.
3. **Paystack webhook** – verifies the transaction with Paystack, uses an idempotency lock, and updates the participant's payment status.
4. **Confirmation email** – sends a payment confirmation via Brevo.
5. **Balance follow-up** – for part payments, waits 30 days, re-checks, and sends a balance payment link if still unpaid.
6. **Failures** – failed, abandoned, or mismatched payments are marked as not successful.

## Stack
n8n · Paystack · Brevo · n8n Data Tables

## Setup
1. In n8n: **Workflows → Import from File** and select `workflow.json`.
2. Create these credentials and reassign them on the relevant nodes:
   - **Paystack secret key** (HTTP custom auth, header `Authorization: Bearer <key>`)
   - **Brevo API key**
3. Recreate the Data Tables the workflow uses (participants and transactions).
4. Point your enrollment form at the Enrollment Webhook URL and set the Paystack dashboard webhook to the Paystack Webhook URL.

> No secrets are stored in this repo. The export only contains n8n credential references, never the keys.
