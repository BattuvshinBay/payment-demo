# Payment Architecture — Deployed Design

## Overview

All four products use the same redirect-oriented payment pattern:

```
Customer storefront
       │
       ▼
Product backend (Book / Shop / Box / Menu)
       │  HTTPS JSON
       ▼
Configured gateway adapter / payment processor
       │
       ├─ hosted payment page
       ├─ status-check endpoint
       └─ signed callback to product backend
```

The gateway adapter may wrap QPay, Khanbank, SocialPay, or another provider. The product apps do not need provider-specific frontend code. A centralized payment microservice may be built later, but it is not part of the deployed dependency graph.

## Responsibilities

### Product frontend

- Shows enabled cash, transfer, and gateway methods as unified rows.
- Saves method selection immediately.
- Initiates a gateway invoice through its own backend.
- Redirects with `window.location.href = redirectUrl`.
- Checks once after returning when an invoice exists.
- Offers a manual check button; it does not poll continuously.
- Shows paid method and timestamp.

### Product backend

- Stores payment configuration per organization/store.
- Validates enabled methods and gateway IDs.
- Builds callback URLs server-side.
- Sends checkout/check requests with SSRF protection.
- Persists the processor invoice ID before redirect.
- Verifies signed callbacks.
- Makes paid transitions idempotent.
- Exposes admin method/status controls.

### Gateway adapter

- Owns all provider-specific credentials and UI.
- Implements the generic `/checkout` and `/check` JSON contract.
- Hosts the customer payment page.
- Redirects customers back to the supplied `returnUrl`.
- Sends a signed server-to-server callback.

## Entity fields

Every payable entity uses:

```python
is_paid = BooleanField(default=False)
payment_method = CharField(max_length=64, blank=True, default="")
paid_at = DateTimeField(null=True, blank=True)
payment_gateway_id = CharField(max_length=128, blank=True, default="")
```

`payment_method` is `cash`, `transfer`, or the configured gateway ID. `payment_gateway_id` is the processor invoice ID and is empty for static methods.

## Gateway configuration

```json
{
  "id": "gateway-id",
  "name": "QPay",
  "enabled": true,
  "checkoutApiUrl": "https://processor.example/checkout",
  "checkApiUrl": "https://processor.example/check",
  "secretHash": "sha256-of-admin-secret"
}
```

Public storefront responses never expose `secretHash`. Some existing product payloads also include gateway adapter URLs for compatibility, although storefront code uses only the gateway ID, name, and enabled flag.

Shop retains compatibility with the legacy `checkoutUrl` field but normalizes new entries to `checkoutApiUrl`.

## Redirect payment sequence

```
1. Customer selects a gateway.
2. Frontend POSTs gatewayId + current returnUrl to product backend.
3. Backend validates the entity, method, gateway, and amount.
4. Backend POSTs { ref, amount, callbackUrl, returnUrl } to checkoutApiUrl.
5. Adapter returns { invoiceId, redirectUrl }.
6. Backend stores invoiceId and gateway ID.
7. Frontend redirects to redirectUrl.
8. Adapter handles payment and redirects to returnUrl.
9. Confirmation page checks status once.
10. Adapter also sends a signed callback.
11. Either path may mark paid; repeated confirmations are harmless.
```

There is no embedded processor HTML, QR payload, or bank deeplink rendering in the product apps.

## Callback signing

The deployed backends store `SHA256(adminSecret)` as `secretHash` and use that stored hash string as the HMAC-SHA256 key:

```python
key = sha256(admin_secret).hexdigest().encode()
signature = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
```

The callback header value is `sha256=<hex>`. This derived-key convention must be implemented by gateway adapters.

| Product | Callback header |
|---|---|
| Book | `X-Tovloy-Signature` |
| Shop | `X-Neelttei-Signature` |
| Box | `X-Delibox-Signature` (legacy Tovloy header also accepted) |
| Menu | `X-Shiree-Signature` |

## Status convergence

Paid state can arrive from:

- signed processor callback;
- one-time confirmation-page check;
- customer manual check;
- admin manual check;
- admin paid toggle.

All paths must set `is_paid` and `paid_at` consistently. Repeated callbacks/checks must not create duplicate side effects.

Shiree additionally sends idempotent Tuvshin notifications. New-order and payment-completion alerts have independent settings; payment-only mode sends the complete order payload after payment.

## Security boundaries

- Only public HTTPS gateway URLs are accepted.
- Backends resolve and reject private, loopback, link-local, or reserved destinations.
- DNS is pinned for outbound gateway requests where supported.
- Callback signatures are verified against raw request bytes.
- Public order actions require the product's order/table/booking proof token.
- Callback URLs are server-generated.
- Processor `redirectUrl` is returned to the browser; the backend does not follow it.
- Secrets and hashes are excluded from storefront APIs.

## Static methods

Cash and bank transfer do not call a gateway. Selecting them records intent; the organization verifies payment and uses the admin paid toggle. Each enabled static method may include storefront instructions.
