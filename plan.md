# Client App Payment Integration Plan

Status: **implemented across Book, Shop, Box, and Menu**.

This is the canonical integration contract for future maintenance and new gateway adapters. See [architecture.md](architecture.md) for system boundaries.

## User flow

```
Order / booking created
        │
        ▼
Confirmation page
        │
        ├─ cash / transfer
        │    save method → show instructions → staff verifies manually
        │
        └─ external gateway
             save method → initiate invoice → redirect
             processor page → return to confirmation
             one-time status check + signed callback
```

No continuous polling and no processor HTML/QR rendering occur in product frontends.

## Standard entity fields

```python
is_paid = BooleanField(default=False)
payment_method = CharField(max_length=64, blank=True, default="")
paid_at = DateTimeField(null=True, blank=True)
payment_gateway_id = CharField(max_length=128, blank=True, default="")
```

`payment_method` values are `cash`, `transfer`, or gateway ID.

## Gateway configuration

```json
{
  "id": "stable-gateway-id",
  "name": "Online Bank",
  "enabled": true,
  "checkoutApiUrl": "https://processor.example/checkout",
  "checkApiUrl": "https://processor.example/check",
  "secretHash": "sha256-hex"
}
```

The browser may receive display fields, but never `secretHash`. New Shop configurations use `checkoutApiUrl`; legacy `checkoutUrl` remains accepted.

## Product-backend operations

Exact URL shapes differ by product, but every backend implements these operations.

### Set payment method

```
POST set-method
{ "method": "cash" | "transfer" | "gateway-id" }
```

Validate that the method is enabled, record it, and do not mark paid.

### Initiate gateway payment

```
POST initiate
{ "gatewayId": "gateway-id", "returnUrl": "current confirmation URL" }
```

Backend steps:

1. Authenticate/validate the public entity reference.
2. Validate the enabled gateway.
3. Calculate amount server-side.
4. Generate the callback URL server-side.
5. POST to `checkoutApiUrl`:

```json
{
  "ref": "entity-reference",
  "amount": 15000,
  "callbackUrl": "https://api.product/callback/",
  "returnUrl": "https://product/confirmation"
}
```

6. Require `invoiceId` and `redirectUrl`.
7. Save gateway ID to `payment_method`.
8. Save `invoiceId` to `payment_gateway_id`.
9. Return the redirect URL to the frontend.

The frontend performs a full-page redirect.

### Check status

```
POST check
{ "ref": "entity-reference" }
```

Backend POSTs the reference to `checkApiUrl`. Treat `status in ["paid", "success"]` or `is_paid: true` as paid. Set `paid_at` and return current state.

Call this:

- once on confirmation-page mount when an invoice exists and the entity is unpaid;
- when the customer clicks “Шалгах”;
- when staff clicks the admin manual-check action.

### Callback

```
POST product-generated callback URL
Product-Specific-Signature: sha256=<hmac-hex>

{ "ref": "entity-reference", "status": "paid", "invoiceId": "..." }
```

The adapter computes:

```python
derived_key = hashlib.sha256(admin_secret.encode()).hexdigest()
signature = hmac.new(derived_key.encode(), raw_body, hashlib.sha256).hexdigest()
```

The backend verifies raw bytes, validates organization/gateway/entity matching, and marks paid idempotently.

## Frontend method rows

All enabled methods appear in one list:

```
[○] Бэлнээр
[○] Дансанд шилжүүлэх
[●] Online Bank
```

- Clicking a static row saves the method and expands its description.
- Clicking a gateway row selects it.
- “Төлөх” initiates and redirects.
- “Шалгах” performs one status request.
- A blocking overlay prevents duplicate gateway actions.
- Existing `payment_method` restores selection.
- Paid state replaces payment actions with method and timestamp.

## Admin settings

Gateway fields:

- name;
- checkout API URL;
- check API URL;
- enabled flag;
- write-only/generated secret;
- read-only callback URL.

Admin order/booking controls keep method selection and paid status separate. Manual paid override remains available for static methods and recovery.

## Per-product callback details

| Product | Callback header | Primary callback base |
|---|---|---|
| Book | `X-Tovloy-Signature` | `api.tovloy.com` |
| Shop | `X-Neelttei-Signature` | `api.neelttei.com` |
| Box | `X-Delibox-Signature` | Delibox API |
| Menu | `X-Shiree-Signature` | `api.shiree.app` |

## Shiree-specific notes

- Confirmation URLs carry the order ID and retain session-storage fallback.
- Table data supplies a payment proof token used by public payment actions.
- Payment completion is notification-idempotent.
- New-order and payment-completion notifications are independently configurable.
- When only payment alerts are enabled, the paid alert contains the full order.

## Testing

Use [mock-payment](mock-payment/README.md) for redirect, return, check, and callback behavior. Test at minimum:

1. static method selection;
2. pending gateway redirect;
3. paid return-page check;
4. valid and invalid callbacks;
5. repeated callback/check idempotency;
6. admin method/status override;
7. disabled gateway/method rejection;
8. public proof-token rejection;
9. Shiree notification combinations.
