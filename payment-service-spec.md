# Payment Service — API Specification

> **Historical proposal — not deployed.** The four products do not depend on this centralized service. Keep this file only as design material if a shared provider adapter is built later. Any future service must expose the redirect contract in [plan.md](plan.md): `{invoiceId, redirectUrl}`, a reference-based check endpoint, and product-specific signed callbacks. QR/deeplink payload rendering and frontend auto-polling described below are not part of the live client-app architecture.

**App name:** `payment`
**Base URL:** `https://payment.yourdomain.mn`
**Purpose:** Central service that handles all payment processors (QPay, Khanbank, Golomt, TDB, SocialPay, StorePay, ~80 total). The four client apps (shop, book, box, menu) talk only to this service — never to payment processors directly.

---

## Authentication

All requests from client apps must include:
```
Authorization: Bearer <APP_API_KEY>
```

Each client app gets its own `APP_API_KEY`, configured in the Payment Service admin. This identifies which app is making the request and allows per-app gateway configuration.

---

## Concepts

### Gateway
A payment processor integration (e.g. QPay, Khanbank). Each gateway has:
- A `type` slug (e.g. `qpay`, `khan`, `golomt`)
- A `checkoutUrl` — the endpoint client apps POST to when initiating payment
- Processor credentials stored in the Payment Service only

### Invoice
A payment request for a specific amount + reference. Created by calling a gateway's `checkoutUrl`. Has a lifecycle: `pending` → `paid` or `failed`.

### Client App
One of the four systems (shop/book/box/menu). Registered in the Payment Service with an API key and a list of enabled gateways.

---

## Endpoints

### List available gateways
```
GET /api/gateways/
Authorization: Bearer <APP_API_KEY>
```

Returns all processors the Payment Service supports. Client app admin uses this to discover what they can enable.

**Response:**
```json
[
  {
    "type":        "qpay",
    "name":        "QPay",
    "checkoutUrl": "https://payment.yourdomain.mn/api/checkout/qpay/",
    "displayType": "qpay"
  },
  {
    "type":        "khan",
    "name":        "Khanbank",
    "checkoutUrl": "https://payment.yourdomain.mn/api/checkout/khan/",
    "displayType": "bank_transfer"
  },
  {
    "type":        "golomt",
    "name":        "Golomt Bank",
    "checkoutUrl": "https://payment.yourdomain.mn/api/checkout/golomt/",
    "displayType": "qpay"
  }
]
```

`displayType` tells the client app frontend which UI component to use:
- `"qpay"` → show QR code + deeplink buttons
- `"bank_transfer"` → show bank account info + reference code
- `"redirect"` → redirect user to a URL (for hosted payment pages)

---

### Initiate payment (checkout)
```
POST /api/checkout/<gateway-type>/
Authorization: Bearer <APP_API_KEY>
Content-Type: application/json
```

**Request body:**
```json
{
  "ref":         "ORD-1234",
  "amount":      15000,
  "description": "Захиалга #1234",
  "callbackUrl": "https://api.neelttei.com/api/pay/ORD-1234/abc12345/callback/",
  "meta": {
    "customerName":  "Батбаяр",
    "customerPhone": "99001234"
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `ref` | string | yes | Your internal order/booking reference. Used as the invoice number. Must be unique per app per gateway. |
| `amount` | integer | yes | Amount in MNT (tugrug). Whole numbers only. |
| `description` | string | yes | Short description shown on the payment screen. Max 100 chars. |
| `callbackUrl` | string | yes | Where to POST when payment status changes. Must be HTTPS. |
| `meta.customerName` | string | no | Customer name, passed to processor if supported. |
| `meta.customerPhone` | string | no | Customer phone, passed to processor if supported. |

**Response — success (HTTP 200):**

The response `type` matches the gateway's `displayType`. The client app passes this entire payload to its frontend.

**type = "qpay":**
```json
{
  "type":      "qpay",
  "invoiceId": "a3f8b2c1-uuid-from-qpay",
  "qrImage":   "iVBORw0KGgoAAAANSUhEUgAA...",
  "deeplinks": [
    { "name": "Khan Bank",  "logo": "https://payment.yourdomain.mn/logos/khan.png",   "link": "khanbank://pay?invoiceId=..." },
    { "name": "Golomt",     "logo": "https://payment.yourdomain.mn/logos/golomt.png", "link": "golomtbank://pay?..." },
    { "name": "TDB",        "logo": "https://payment.yourdomain.mn/logos/tdb.png",    "link": "tdbbank://pay?..." },
    { "name": "Capitron",   "logo": "https://payment.yourdomain.mn/logos/capitron.png","link": "capitronbank://pay?..." }
  ],
  "amount": 15000
}
```

**type = "bank_transfer":**
```json
{
  "type":          "bank_transfer",
  "invoiceId":     "khan-AB3XK9Q",
  "bankName":      "Хаан Банк",
  "accountNumber": "5219597558",
  "accountName":   "ТА ХХК",
  "referenceCode": "AB3XK9Q",
  "amount":        15000,
  "note":          "Гүйлгээний утгад AB3XK9Q кодыг заавал бичнэ үү"
}
```

**type = "redirect":**
```json
{
  "type":        "redirect",
  "invoiceId":   "gp-invoice-xyz",
  "redirectUrl": "https://gateway.mn/pay/gp-invoice-xyz",
  "amount":      15000
}
```

**Response — error (HTTP 4xx/5xx):**
```json
{
  "error": "Human-readable error message",
  "code":  "PROCESSOR_UNAVAILABLE"
}
```

---

### Check payment status
```
POST /api/check/
Authorization: Bearer <APP_API_KEY>
Content-Type: application/json

{ "invoiceId": "a3f8b2c1-uuid-from-qpay" }
```

**Response:**
```json
{
  "invoiceId": "a3f8b2c1-uuid-from-qpay",
  "paid":      true,
  "paidAt":    "2026-06-18T14:32:00Z"
}
```

or:
```json
{
  "invoiceId": "a3f8b2c1-uuid-from-qpay",
  "paid":      false,
  "paidAt":    null
}
```

This is called by the client app when:
- The user clicks "I paid, check again"
- The frontend auto-polls (every 5–15 seconds)
- The inbound callback arrives and the app wants to double-confirm

---

### Inbound callback (Payment Service → Client App)

The Payment Service POSTs this to your `callbackUrl` when payment status changes.

```
POST <callbackUrl>
Content-Type: application/json
X-Signature: sha256=<hmac-hex>
```

**Body:**
```json
{
  "ref":       "ORD-1234",
  "invoiceId": "a3f8b2c1-uuid-from-qpay",
  "status":    "paid",
  "paidAt":    "2026-06-18T14:32:00Z"
}
```

`status` is either `"paid"` or `"failed"`.

**Signature verification (client app side):**
```python
import hmac, hashlib

expected = hmac.new(
    secret.encode(),       # the plaintext shared secret
    request.body,          # raw bytes of the request body
    hashlib.sha256
).hexdigest()

provided = request.headers["X-Signature"].removeprefix("sha256=")

if not hmac.compare_digest(expected, provided):
    return 401
```

The shared secret is the plaintext of the value whose hash is stored as `secretHash` in the gateway config.

**Client app must return HTTP 200.** The Payment Service retries with exponential backoff on non-200 responses (up to 5 attempts over 30 minutes).

---

### Register gateway for a client app
```
POST /api/client-apps/register-gateway/
Authorization: Bearer <APP_API_KEY>
Content-Type: application/json

{
  "gatewayType": "qpay",
  "secret":      "<shared-secret-plaintext>"
}
```

Tells the Payment Service which secret to sign callbacks with for this app + gateway combination. The app generates the secret, stores only its hash, and passes the plaintext here once.

**Response:**
```json
{ "ok": true, "checkoutUrl": "https://payment.yourdomain.mn/api/checkout/qpay/" }
```

---

## Payment Service Internal Architecture

*For developers building the payment service.*

### Tech stack (recommended)
- Django + Django REST Framework (consistent with client apps)
- PostgreSQL — invoice storage, token caching, transaction log
- Single server — no queue needed initially; add Celery later if polling becomes heavy

### Models

```python
class ClientApp(models.Model):
    name       = CharField(max_length=80)       # "shop", "book", etc.
    api_key    = CharField(max_length=64, unique=True)
    created_at = DateTimeField(auto_now_add=True)

class ClientGateway(models.Model):
    """Which gateways each client app has enabled + their callback secret."""
    app          = ForeignKey(ClientApp, on_delete=CASCADE)
    gateway_type = CharField(max_length=40)     # "qpay", "khan", etc.
    secret_hash  = CharField(max_length=64)     # sha256 of shared secret
    enabled      = BooleanField(default=True)
    created_at   = DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("app", "gateway_type")]

class Invoice(models.Model):
    STATUS = [("pending","Pending"), ("paid","Paid"), ("failed","Failed")]

    app              = ForeignKey(ClientApp, on_delete=CASCADE)
    gateway_type     = CharField(max_length=40)
    client_ref       = CharField(max_length=128)   # the ref sent by the client app
    processor_id     = CharField(max_length=256)   # ID from the processor (QPay invoice_id etc.)
    amount           = IntegerField()
    status           = CharField(max_length=10, choices=STATUS, default="pending")
    callback_url     = CharField(max_length=500)
    display_payload  = JSONField(default=dict)      # what was returned to client on checkout
    paid_at          = DateTimeField(null=True, blank=True)
    created_at       = DateTimeField(auto_now_add=True)
    updated_at       = DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("app", "gateway_type", "client_ref")]

class ProcessorToken(models.Model):
    """Cached auth tokens for processor APIs (QPay, Khanbank, etc.)"""
    gateway_type  = CharField(max_length=40, unique=True)
    access_token  = TextField(blank=True)
    refresh_token = TextField(blank=True)
    expires_at    = IntegerField(default=0)   # Unix timestamp
    updated_at    = DateTimeField(auto_now=True)

class KhanTransaction(models.Model):
    """Downloaded Khanbank statement entries."""
    record      = IntegerField(unique=True)   # monotonic Khanbank record index
    post_date   = DateField()
    tran_date   = DateField()
    amount      = DecimalField(max_digits=14, decimal_places=2)
    description = TextField()
    matched     = BooleanField(default=False)
    invoice     = ForeignKey(Invoice, null=True, blank=True, on_delete=SET_NULL)
    created_at  = DateTimeField(auto_now_add=True)
```

### Processor modules

Each processor is a Python module in `processors/`. See `processors/qpay.md` and `processors/khan.md` for implementation details on those two.

```
processors/
  base.py       # abstract interface
  qpay.py       # QPay v2
  khan.py       # Khanbank corporate
  golomt.py
  tdb.py
  socialpay.py
  storepay.py
  ...
```

```python
# processors/base.py
class Processor:
    type: str

    def checkout(self, ref: str, amount: int, description: str, callback_url: str, meta: dict) -> dict:
        """Create invoice. Returns the display payload dict."""
        raise NotImplementedError

    def check(self, processor_id: str) -> bool:
        """Returns True if the invoice has been paid."""
        raise NotImplementedError
```

### Callback flow (inbound from processor → Payment Service)

Each processor that supports push notifications gets its own callback URL:
```
POST /internal/processor-callback/qpay/
POST /internal/processor-callback/khan/
```

These are NOT exposed to client apps. When a processor notifies us:
1. Verify the processor's own signature/secret
2. Find the matching `Invoice` by `processor_id`
3. Call `processor.check(processor_id)` to confirm (don't trust callback body)
4. If paid: update `Invoice.status = "paid"`, `Invoice.paid_at = now()`
5. POST to `Invoice.callback_url` (the client app) with `X-Signature`

### Khan polling

Khanbank has no real-time push. Poll on demand:
- When a client app calls `/api/check/` for a Khan invoice
- On a cron job every 3 minutes for all pending Khan invoices

Polling logic:
1. Authenticate with Khanbank (reuse cached token from `ProcessorToken`)
2. Fetch statement from last known `KhanTransaction.record` index
3. Save new `KhanTransaction` rows
4. For each new transaction: try to match against pending invoices by `referenceCode` + `amount`
5. If matched: mark invoice paid, POST callback to client app

### Admin panel

Django admin is sufficient:
- View all invoices, filter by status / app / gateway
- Manually mark an invoice paid (for edge cases)
- View `ClientApp` records and regenerate API keys
- View `KhanTransaction` records and manually link them to invoices
- Trigger a manual poll for Khan

---

## Error codes

| Code | Meaning |
|------|---------|
| `PROCESSOR_UNAVAILABLE` | The payment processor's API returned an error |
| `DUPLICATE_REF` | An invoice with this `ref` already exists for this app+gateway |
| `INVOICE_NOT_FOUND` | No invoice found for the given `invoiceId` |
| `GATEWAY_NOT_ENABLED` | This gateway is not enabled for this client app |
| `INVALID_AMOUNT` | Amount must be a positive integer |
| `INVALID_CALLBACK_URL` | `callbackUrl` must be HTTPS |
