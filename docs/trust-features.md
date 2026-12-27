# Trust and reporting features

Added after the first demo. The current screens are unchanged. The new pages are reached by URL,
and none of them appear in the navigation yet.

| Feature | Where | Notes |
|---|---|---|
| Ratings | `/rate.html?order=<id>` (farmer or distributor) | Available once an order is `closed`. Each side rates the other once. Scores are shown as an average. Comments are stored but not shown to anyone. |
| Invoices | `/invoice.html?order=<id>` | Printable. The number is derived from the order id, so it never changes. Shows that payment is settled directly between the parties. |
| Admin reports | `/admin/reports.html` (admin) | Totals, breakdowns by status and crop, and CSV exports. Exports exclude names, emails, phone numbers and free text. |
| Chain anchors | Reports page, or `POST /api/v1/admin/chain/anchors` | Records every batch's latest hash. Verify with `GET /api/v1/admin/chain/anchors`. |

## Chain anchors: what they do and don't prove

An anchor stores each batch's head sequence number and hash, plus a digest over them. Verification
checks that the stored digest matches the stored list, and that each anchored event still has its
anchored hash. Because hashes chain, changing any earlier event changes the head.

- **Without `CHAIN_ANCHOR_URL`:** the anchor lives in our own database. It shows changes made after
  the anchor was taken, but someone with database access could rewrite the anchor as well.
- **With `CHAIN_ANCHOR_URL`:** the digest is POSTed to that service as JSON
  (`{"digest", "batch_count", "anchored_at"}`) and the response is stored as the receipt. Use a
  timestamp service you don't operate. The operator then cannot rewrite history without
  contradicting a record that was published.
- **`CHAIN_ANCHOR_INTERVAL_MINUTES`** takes anchors on a schedule (0 turns this off).

## Not included

These need outside accounts, real data or people, so they are not in the code:
payments (UPI or escrow), SMS and WhatsApp messaging, logistics, government scheme links, voice
input, a PWA, native-speaker review of Bengali and Hindi, and pilots with farmers and cold stores.
The Bengali and Hindi text added for these pages is a first draft and needs review.
