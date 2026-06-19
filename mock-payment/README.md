# Mock Payment Processor

A minimal fake payment gateway for testing the shared redirect/check contract locally and on staging.

**Dashboard:** https://mock-payment.tuvshin.dev  
**Port (local):** 5099

---

## What it does

- Accepts `/checkout` calls and returns a `redirectUrl` pointing to the payment page
- Stores invoices in memory (resets on container restart)
- The user visits `/pay/<ref>`, clicks "Pay", gets marked paid, and is redirected to `returnUrl`
- Fires a callback to `callbackUrl` after payment
- Exposes a dashboard to manually mark refs paid, reset them, and re-fire callbacks
- Signs all outbound callbacks with HMAC-SHA256 using `SHARED_SECRET`

---

## Run

```bash
cd /home/azureuser/payment/mock-payment

# Start (default secret)
docker compose up -d

# Start with a custom secret
SHARED_SECRET=my-secret docker compose up -d

# Logs
docker compose logs -f

# Stop
docker compose down
```

---

## Configure in book admin

1. Go to **tovloy.com/admin → Захиалгын төлбөр**
2. Under **Гадаад төлбөрийн систем**, click **Нэмэх**
3. Fill in:

| Field | Value |
|---|---|
| Нэр | Mock Payment |
| Checkout API URL | `https://mock-payment.tuvshin.dev/checkout` |
| Check API URL | `https://mock-payment.tuvshin.dev/check` |
| Нууц түлхүүр | `mock-secret-123` (or your `SHARED_SECRET`) |

4. Save. The gateway is now available on the booking page.

---

## API

### `POST /checkout`

Called by the app backend when a user clicks "Онлайн төлбөр". Returns a redirect URL for the user to visit.

**Request:**
```json
{
  "ref": "ABC123",
  "amount": 15000,
  "callbackUrl": "https://api.tovloy.com/api/orgs/my-org/pay/gateway-id/callback/",
  "returnUrl": "https://tovloy.com/booking/my-org/ABC123"
}
```

**Response:**
```json
{
  "invoiceId": "mock-ABC123",
  "redirectUrl": "https://mock-payment.tuvshin.dev/pay/ABC123"
}
```

The app backend saves `invoiceId` to the booking record, then returns `redirectUrl` to the frontend. The frontend does `window.location.href = redirectUrl` — full page redirect.

---

### `POST /check`

Called by the app backend to verify payment status (on page load and manual check button).

**Request:**
```json
{ "ref": "ABC123" }
```

**Response (pending):**
```json
{ "status": "pending", "is_paid": false, "paid_at": null, "gateway_invoice_id": "mock-ABC123" }
```

**Response (paid):**
```json
{ "status": "paid", "is_paid": true, "paid_at": "2026-06-19T10:32:00Z", "gateway_invoice_id": "mock-ABC123" }
```

---

### `GET /pay/<ref>`

Renders the payment page. The user lands here after being redirected from the app.

If the invoice is already paid, shows a success screen with a "← Захиалга руу буцах" link.

### `POST /pay/<ref>`

Marks the ref as paid, fires the callback in a background thread, then redirects to `returnUrl` (back to the order page).

---

### Outbound callback

When a ref is marked paid, the mock POSTs to the registered `callbackUrl`:

**Body:**
```json
{
  "ref": "ABC123",
  "status": "paid",
  "gateway_invoice_id": "mock-ABC123",
  "paid_at": "2026-06-19T10:32:00Z"
}
```

**Header (current mock default):**
```
X-Tovloy-Signature: sha256=<HMAC-SHA256 of body using SHARED_SECRET>
```

The mock sends the same signature in all deployed product headers: `X-Tovloy-Signature`, `X-Neelttei-Signature`, `X-Delibox-Signature`, and `X-Shiree-Signature`.

---

## Dashboard

`https://mock-payment.tuvshin.dev` (or `http://localhost:5099`) shows:

- All invoices seen so far (ref, amount, status, paid_at, callback URL, last callback HTTP status)
- **Mark paid + fire callback** — enter any ref and mark it paid
- **Reset to pending** — reset a paid ref back to pending (to retest the flow)
- **Fire callback** button per row — re-send the callback to the registered URL
- Auto-refreshes every 5 seconds

---

## HTTPS / nginx-proxy

This server runs behind `nginxproxy/nginx-proxy` + `nginxproxy/acme-companion`. The `docker-compose.yml` sets the required env vars (`VIRTUAL_HOST`, `LETSENCRYPT_HOST`, `LETSENCRYPT_EMAIL`) and joins the `nginx-proxy` external network.

---

## HMAC verification (reference)

The mock signs outbound callbacks with `HMAC-SHA256(SHARED_SECRET, body)`.

The deployed product backends verify with their stored `secretHash` string as the HMAC key. If the admin secret entered in a product is `my-secret`, configure the mock callback key as:

```bash
python -c 'import hashlib; print(hashlib.sha256(b"my-secret").hexdigest())'
```

Use that output as `SHARED_SECRET`. See [../architecture.md](../architecture.md#callback-signing).

To verify in Python:
```python
import hmac, hashlib

expected = hmac.new(
    SHARED_SECRET.encode(),
    request.body,       # raw bytes
    hashlib.sha256
).hexdigest()

provided = request.headers["X-Tovloy-Signature"].removeprefix("sha256=")
assert hmac.compare_digest(expected, provided)
```

---

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `SHARED_SECRET` | SHA-256 of `mock-secret-123` | HMAC key. For deployed app callbacks, use the SHA-256 hex digest of the admin-entered secret. |
| `PUBLIC_URL` | `https://mock-payment.tuvshin.dev` | Base URL for the `redirectUrl` returned to clients. |

---

## Notes

- **State is in-memory.** Restarting the container clears all invoices. This is intentional — it's a mock.
- One worker (`--workers 1`) keeps state consistent without needing Redis.
- Product backends send their own identifying User-Agent on outbound calls. The public domain (`mock-payment.tuvshin.dev`) works from inside Docker.
