# AI Inquiry Responder (Make.com)

An automation for an online shoe store that handles customer inquiries from start to finish. Every inquiry is recorded, answered with a personalised AI-written email, and passed to the sales team instantly, with no manual copying or typing.

![Scenario overview](scenerio.png)

## The business problem

An online store receives inquiries through its contact form. Without automation:

- Staff copy each inquiry into a spreadsheet by hand, which is slow and error-prone.
- Replies are delayed, so interested customers go to competitors.
- Every customer gets the same generic reply, regardless of budget or what they asked for.
- The sales team finds out about new inquiries late, or misses some entirely.

## How the automation solves it

1. **Customer submits the form (Tally).** The submission triggers the workflow immediately.
2. **The inquiry is saved (Google Sheets).** A new row is added automatically, giving the business a complete record with no data entry.
3. **AI writes a personalised reply (Google Gemini).** The AI reads the customer's shoe type, size and message, and writes a short, friendly paragraph that addresses them directly. It is instructed not to mention prices, stock or delivery times, so the reply is safe to send automatically.
4. **The inquiry is sorted by budget (Router).** Higher-budget and lower-budget customers take different paths, so each receives an email suited to them.
5. **A one-minute pause (Sleep).** The email goes out after a short delay, so the reply feels considered rather than robotic.
6. **The customer gets an email (Gmail).** It opens with the AI paragraph, followed by content matched to their budget.
7. **The sales team is alerted (Telegram).** The full inquiry details and the suggested reply are posted to the team's group chat, so staff can follow up quickly from their phones.
8. **Error handling.** If the AI step fails, a fallback message is used so the customer still gets a reply and the team still gets the alert.

## Results

- Inquiries are recorded and answered automatically, around the clock.
- Customers get a personalised response within about a minute.
- The sales team is notified instantly and can focus on closing sales rather than admin.
- No inquiry is lost, because every one is logged in the sheet.

## Tools

Make.com, Tally, Google Sheets, Google Gemini, Gmail, Telegram

## Files

| File | Description |
|---|---|
| `scenario.png` | Screenshot of the Make scenario |
| `blueprint.json` | Exported Make blueprint |
