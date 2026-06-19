# Payment Architecture Overview

## The Big Picture

There are two layers:

```
┌─────────────────────────────────────────────────────────────┐
│                    CLIENT APPS (4 systems)                   │
│   shop (neelttei.com) · box (delibox.app)                   │
│   book (tovloy.com)   · menu (shiree.com)                   │
│                                                             │
│  Each app only knows one thing: the Payment Service URL      │
│  and its own API secret. Nothing else.                       │
└────────────────────┬────────────────────────────────────────┘
                     │  HTTP — simple JSON in both directions
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              PAYMENT SERVICE  (payment app)                  │
│                  payment.yourdomain.mn                       │
│                                                             │
│  Handles ALL payment processors:                            │
│  QPay · Khanbank · Golomt · TDB · SocialPay · StorePay     │
│  + ~80 more — all in one place                              │
│                                                             │
│  Talks to each processor API, manages tokens, polls         │
│  statements, stores invoice state, fires callbacks          │
└──────────┬──────────────────────────────────┬──────────────┘
           │                                  │
           ▼                                  ▼
   [QPay API]  [Khanbank API]  [Golomt]  [TDB]  [...]
```

### Why this separation

- The four apps never need to know how QPay or Khanbank work
- Adding a new processor (Golomt, TDB, SocialPay...) means updating only the payment service — zero changes to shop/book/box/menu
- Credentials for all processors live in one place
- The payment service can be shared across all four apps simultaneously
- Frontend developers on the apps work against one simple, documented API

---

## How the Client Apps Connect

Each app stores one gateway entry per payment processor it wants to offer. The gateway points to the payment service.

```json
{
  "id": "abc12345",
  "name": "QPay",
  "enabled": true,
  "checkoutUrl": "https://payment.yourdomain.mn/api/checkout/qpay/",
  "secretHash": "<sha256 of shared secret — for verifying callbacks>"
}
```

That's the entire config. The app sends orders to `checkoutUrl`, gets back display data, and the payment service calls back when paid.

---

## Data Flow: User Pays

```
1. User selects QPay on the order page
         │
         ▼
2. App backend → POST payment.yourdomain.mn/api/checkout/qpay/
   { ref, amount, description, callbackUrl, meta }
         │
         ▼
3. Payment service creates a QPay invoice, returns display data:
   { type: "qpay", invoiceId, qrImage, deeplinks, amount }
         │
         ▼
4. App backend stores invoiceId as payment_gateway_id,
   sets payment_method = "qpay", returns display data to frontend
         │
         ▼
5. Frontend renders QR code + deeplink buttons
         │
         ▼
6a. User pays in their banking app
         │
         ▼
6b. QPay notifies payment service → payment service POSTs callback
    to app's callbackUrl with HMAC signature
         │
         ▼
7. App backend verifies signature, marks entity as paid

   ALSO (parallel path — for when 6b is late or fails):
6c. Frontend auto-polls: POST app/pay/<ref>/check/
         │
         ▼
    App backend → POST payment.yourdomain.mn/api/check/
    { invoiceId }  → returns { paid: true/false }
         │
         ▼
    App marks paid if confirmed
```
