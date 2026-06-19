# Client App Integration Plan

How each of the four apps (shop, book, box, menu) integrates with payment gateways.
The apps do NOT talk to QPay, Khanbank, or any processor directly — all processor logic lives in a separate `payment` microservice.

See `architecture.md` for the system overview.
See `payment-service-spec.md` for the Payment Service API reference.

---

## User Flow

```
User places order / booking
         │
         ▼
   Order/booking confirmation page
         │
         ├── Static methods (cash, transfer)
         │     Shown inline on the page.
         │     User reads the org's instructions and pays offline.
         │     Org marks paid manually from admin.
         │
         └── Dynamic gateways (online payment)
               Shown as a selectable method row (e.g. "QPay", "Онлайн төлбөр").
               Expanding the row shows "Төлөх" + "Шалгах" buttons.
               "Төлөх" → backend initiates payment → redirect user
               to the payment processor's page (full page redirect).
               After payment → processor redirects back to the order page.
               On load → backend checks payment status automatically (once).
               User can also click "Шалгах" to check manually. No auto-polling.
```

---

## Gateway Payment Flow (step by step)

```
1. User opens the order/booking page
         │
         ▼
2. If payment_gateway_id already set and is_paid = false:
   → Backend checks status on load (one-time, no auto-poll)
         │
         ▼
3. User clicks "Онлайн төлбөр"
         │
         ▼
4. Frontend POSTs to app backend: /pay/<ref>/initiate/
   { gatewayId }
         │
         ▼
5. App backend POSTs to gateway's checkoutUrl:
   { ref, amount, callbackUrl, returnUrl }
         │
         ▼
6. Payment processor creates invoice, returns:
   { invoiceId, redirectUrl, ... }
         │
         ▼
7. App backend saves invoiceId → booking.payment_gateway_id
   Returns { redirectUrl } to frontend
         │
         ▼
8. Frontend does: window.location.href = redirectUrl
   (full page redirect to payment processor)
         │
         ▼
9. User completes payment on the processor's page
         │
         ▼
10. Processor redirects user back to returnUrl
    e.g. https://tovloy.com/booking/demo/WRFKY3
         │
         ▼
11. Order/booking page loads → on mount, calls /pay/<ref>/check/
    → backend queries processor → if paid, marks booking paid
    → page shows paid status
         │
    (parallel path — processor also POSTs callback to callbackUrl)
12. App backend verifies HMAC, marks booking paid
```

---

## returnUrl

The `returnUrl` is the order/booking page itself. The processor redirects the user back here after payment (success or failure). On load, the page checks payment status — this handles both successful and failed/cancelled payments correctly.

The **frontend** passes `returnUrl = window.location.href` in the checkout request — it already knows the exact URL the user is on (including the correct subdomain per org). The backend forwards it to the processor as-is. The backend does NOT construct this URL, because app URL structure varies (subdomains, path-based slugs, etc.).

---

## Entity Payment Fields

Every payable entity across all four systems needs exactly these fields:

```python
is_paid            = BooleanField(default=False)
payment_method     = CharField(max_length=40, blank=True, default="")
# "cash" | "transfer" | gateway id (UUID stored in org config)

paid_at            = DateTimeField(null=True, blank=True)
# Set to now() when is_paid first becomes True. Never updated after.

payment_gateway_id = CharField(max_length=128, blank=True, default="")
# The invoice ID from the payment processor.
# Set at INITIATE time (not just at confirm time).
# Empty for cash and transfer.
```

`payment_gateway_id` must be saved when the invoice is created — not only when payment is confirmed. This is what allows the on-load status check to work after a page redirect.

---

## Gateway Configuration (per org / per shop)

Each app stores a list of enabled gateways in a JSON field on its org/settings model.

```json
[
  {
    "id": "abc12345",
    "name": "QPay",
    "enabled": true,
    "checkoutApiUrl": "https://payment.yourdomain.mn/checkout",
    "checkApiUrl": "https://payment.yourdomain.mn/check",
    "secretHash": "e3b0c44298fc1c149afb..."
  }
]
```

| Field | What it is |
|-------|-----------|
| `id` | First 8 chars of a UUID4, assigned at creation. Used in callback URLs. |
| `name` | Display name shown to users on the booking page (e.g. "QPay", "Онлайн төлбөр"). |
| `enabled` | Whether this gateway is offered to users. |
| `checkoutApiUrl` | The processor's endpoint to POST to when initiating payment. Full public HTTPS URL. |
| `checkApiUrl` | The processor's endpoint to POST to when checking payment status. Full public HTTPS URL. |
| `secretHash` | SHA-256 hash of the shared secret. Used to verify inbound callbacks. |

The frontend only ever sees `{ id, name, enabled }` — never `checkoutUrl` or `secretHash`.

---

## App Backend Endpoints

The same 4 URL patterns in every app.

### 1. Set static method (cash / transfer)
```
POST /api/pay/<ref>/set-method/
Body: { "method": "cash" }   or   { "method": "transfer" }
```

Called immediately when the user clicks a static method row. Does NOT mark the booking as paid — it just records the user's intent so the org can see which method was chosen in admin.

What the backend does:
1. Look up entity by `ref`
2. Set `entity.payment_method = method`
3. Return `{ ok: true, payment_method }`

---

### 2. Initiate payment
```
POST /api/pay/<ref>/initiate/
Body: { "gatewayId": "abc12345" }
```

What the backend does:
1. Look up the entity (booking/order) by `ref`
2. Find the gateway in org config by `gatewayId`
3. POST to the gateway's `checkoutUrl`:
   ```json
   {
     "ref":         "WRFKY3",
     "amount":      15000,
     "callbackUrl": "https://api.tovloy.com/api/orgs/demo/pay/abc12345/callback/",
     "returnUrl":   "https://tovloy.com/booking/demo/WRFKY3"
   }
   ```
4. Receive `{ invoiceId, redirectUrl }` from processor
5. Save `invoiceId` → `entity.payment_gateway_id` immediately
6. Return `{ redirectUrl }` to frontend

### 2. Check payment status
```
POST /api/pay/<ref>/check/
Body: { "gatewayId": "abc12345" }
```

Called by the frontend:
- On page load, if `payment_gateway_id` is set and `is_paid` is false
- When user clicks "Төлбөр шалгах"

What the backend does:
1. Look up entity by `ref`
2. If already paid, return `{ is_paid: true }` immediately
3. POST to gateway's `checkApiUrl` with `{ ref }` (no HMAC — app only stores hash, not plaintext)
4. If processor says paid: set `is_paid=True`, `paid_at=now()`, save
5. Return `{ is_paid, paid_at }`

### 3. Inbound callback (processor → app)
```
POST /api/orgs/<slug>/pay/<gateway-id>/callback/
Header: X-Tovloy-Signature: sha256=<hmac-hex>
Body: { "ref": "WRFKY3", "status": "paid", "invoiceId": "..." }
```

What the backend does:
1. Verify HMAC-SHA256: `hmac(secretHash, rawBody)` matches `X-Signature`
2. Reject 401 if invalid
3. If `status == "paid"`: mark entity paid
4. Return HTTP 200 always (processor retries on non-200)

---

## Frontend (order/booking page)

All payment methods — cash, transfer, and gateways — are shown as a unified list of selectable rows. Each row has a radio-style circle indicator on the left and the method name. Clicking expands it and shows details below.

```
Page loads
   │
   ├─ is_paid = true → show "✓ Төлөгдсөн" + method label + paid_at. Done.
   │
   └─ is_paid = false
         │
         ├─ payment_gateway_id set → call /check/ once silently on mount
         │    → if now paid, update UI
         │
         ├─ payment_method already saved → restore expanded row on load
         │
         └─ Payment method list (one row per enabled method):
               [○] Бэлнээр          ← cash (if enabled)
               [○] Дансанд шилжүүлэх ← transfer (if enabled)
               [●] QPay             ← gateway (accent button style)

Static method row clicked (cash / transfer):
   → Row expands showing description
   → POST /set-method/ saves "cash" or "transfer" to booking.payment_method
   → Org sees the selection in admin immediately (pending/history pages)
   → Org marks paid manually

Gateway row clicked:
   → POST /initiate/ → backend saves invoiceId + payment_method (gateway id)
   → Redirect user to processor page (window.location.href = redirectUrl)
   → Processor handles payment UI
   → After payment: processor redirects back to order page
   → Page loads → /check/ fires on mount → paid status updated
   + [Төлбөр шалгах] manual button shown inside expanded gateway row
     Single request on click, no auto-poll
```

No auto-polling. No embedded HTML or QR codes in the app. The payment processor owns its own UI entirely.

---

## What the Payment Processor Must Return

From `/checkout` (initiate):
```json
{
  "invoiceId":   "abc-uuid",
  "redirectUrl": "https://pay.example.com/invoice/abc-uuid"
}
```

From `/check`:
```json
{ "status": "paid" }
```
or
```json
{ "status": "pending" }
```

The app does not render any payment UI beyond the "Онлайн төлбөр" button. Everything visual happens on the processor's own page.

---

## Security

| Concern | Solution |
|---------|----------|
| Fake callbacks | HMAC-SHA256 on raw body. App verifies `X-Tovloy-Signature`. |
| Secret storage | Only `secretHash` stored in app DB. Plaintext never stored. App does NOT sign outbound check calls (it only has the hash). |
| SSRF | App backend validates `checkoutApiUrl` is on a known allowed domain before calling. |
| Double-payment | `is_paid` check inside `select_for_update()` DB transaction before writing. |
| returnUrl | Frontend passes `window.location.href`. Backend forwards as-is but never redirects to it server-side — only the processor does. |

---

## Adding a New Gateway

1. Org admin opens payment settings → adds gateway (name, checkoutApiUrl, checkApiUrl, secret)
2. App stores `{ id, name, enabled, checkoutApiUrl, checkApiUrl, secretHash }`
3. Gateway appears as a selectable method row on the order page (alongside cash/transfer)
4. No frontend code changes needed — the redirect flow works identically for any processor

---

## Per-App Notes

### book (tovloy.com) — reference implementation
- Callback header: `X-Tovloy-Signature`
- Callback URL: `{API_BASE_URL}/api/orgs/{slug}/pay/{gateway_id}/callback/`
- Entity ref field: `booking.ref`
- Gateway config fields: `checkoutApiUrl`, `checkApiUrl`

### shop (neelttei.com)
- Callback header: `X-Neelttei-Signature`
- Callback URL: `https://api.neelttei.com/api/pay/{slug}/{gateway_id}/callback/`
- Entity ref field: `order.order_number`
- Gateway config fields: currently `checkoutUrl` (rename to `checkoutApiUrl` + add `checkApiUrl`)
- Has SSRF protection on `checkoutApiUrl` (DNS-pinned HTTPS connection)
- `payment_method` values: `"cash"` / `"transfer"` / `"online"` → migrate to `"cash"` / `"transfer"` / gateway UUID
- `payment_status` is a separate field (`pending`/`paid`/`failed`) alongside `is_paid`
- Missing `paid_at` on Order model (needs migration)
