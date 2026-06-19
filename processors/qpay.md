# QPay Payment Processor

> **Provider research, not a client-app UI contract.** A QPay adapter may use QR images and deeplinks internally, but the deployed Book/Shop/Box/Menu frontends use only the generic redirect flow in [../plan.md](../plan.md). The adapter must host the QPay UI itself and return `{invoiceId, redirectUrl}`; product pages do not render QPay QR/deeplink payloads or auto-poll.

QPay is a Mongolian payment aggregator that supports mobile wallets (Golomt, Khan, TDB, Capitron, etc.) via a single QR code / deeplinks.

## How it works

1. Your backend authenticates with QPay using HTTP Basic auth (username + password → Bearer token).
2. You create an invoice — QPay returns a QR code image (base64), a set of deeplinks for each wallet app, and an invoice ID.
3. The user scans the QR or taps a deeplink on their phone to pay inside their banking app.
4. QPay POSTs a callback to your `callback_url` when payment is confirmed.
5. You can also manually call the check endpoint (`POST /v2/payment/check`) to poll status — useful when callbacks don't arrive.

## Authentication

- **Type:** HTTP Basic → Bearer token with refresh
- **Token lifespan:** `expires_in` field in response is an absolute Unix timestamp (not a duration)
- **Refresh:** POST to `/v2/auth/refresh` with `{ refresh_token }` using Basic auth header
- **Storage:** Tokens should be stored in a site-level settings record (e.g. `SiteSetting`) so they survive restarts and aren't re-fetched on every request
- **Required env vars:**
  - `QPAY_USERNAME`
  - `QPAY_PASSWORD`
  - `QPAY_INVOICE_CODE` — the merchant invoice template code provided by QPay

## Create Invoice

```
POST https://merchant.qpay.mn/v2/invoice
Authorization: Bearer <token>
Content-Type: application/json

{
  "invoice_code": "<QPAY_INVOICE_CODE>",
  "sender_invoice_no": "<your-unique-ref>",     // unique per invoice, your internal ID
  "invoice_receiver_code": "terminal",
  "invoice_description": "<title, max 100 chars>",
  "amount": <integer tugrug>,
  "callback_url": "https://api.yourdomain.mn/pay/<entity-id>/qpay/callback/"
}
```

**Response includes:**
- `invoice_id` — QPay's internal ID, store this to check status later
- `qr_image` — base64 PNG, display directly to user
- `qPay_shortUrl` — a short URL for sharing
- `urls[]` — array of `{ name, logo, link, description }` deeplinks for each bank wallet

## Check Payment (manual poll)

```
POST https://merchant.qpay.mn/v2/payment/check
Authorization: Bearer <token>
Content-Type: application/json

{ "object_type": "INVOICE", "object_id": "<invoice_id>" }
```

Returns payment status. Call this when:
- The callback didn't arrive within a reasonable window
- User reports payment but your system doesn't reflect it
- Admin manually triggers a check from the dashboard

## Callback (inbound webhook)

QPay POSTs to your `callback_url`. The callback body format varies but you should treat any callback as a signal to run `check_invoice` — do not trust the callback body as the source of truth for payment status.

```
POST /pay/<entity-id>/qpay/callback/
```

Your endpoint should:
1. Receive the POST
2. Call `check_invoice(invoice_id)` from QPay
3. If paid → mark entity as paid, record `payment_method = "qpay"`
4. Return HTTP 200 (QPay may retry if it gets non-200)

## What to show the user

Display all of these together on a payment page:

- **QR code image** (`qr_image` base64 PNG) — largest/most prominent element
- **Wallet deeplinks** (`urls[]`) — show as a row of bank logos; tapping opens the bank app directly
- **Amount** — clearly displayed
- **"I paid" / poll button** — lets user trigger a manual check if the callback was slow
- **Auto-poll** — poll the check endpoint every 5-10 seconds while the page is open, update UI when paid

## Quirks & gotchas

- `expires_in` is an absolute Unix timestamp, not seconds-from-now — check `if expires_in > time.time()` before using as an offset
- Always subtract ~60 seconds from expiry to avoid using a token right as it expires
- Callbacks are unreliable — always build a manual check button and/or auto-poll
- `sender_invoice_no` must be unique across all invoices for the same merchant code
- The QR code is a PNG embedded as a base64 string — use `data:image/png;base64,<value>` in `<img src>`
