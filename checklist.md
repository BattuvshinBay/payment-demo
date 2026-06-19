# Payment Integration Checklist

Track progress across all four apps.

- `plan.md` — how client apps integrate with payment gateways (redirect flow, endpoints, security)
- `mock-payment/` — mock payment processor for testing (`https://mock-payment.tuvshin.dev`)
- `architecture.md` — system overview

Legend: ✅ done · ⬜ todo · 🚧 in progress

---

## Architecture

Each app talks directly to the org's payment processor (no shared Payment Service layer).
The processor is configured per-org: `checkoutApiUrl`, `checkApiUrl`, shared secret.
All processors must implement the redirect flow documented in `plan.md`.

Backend outbound HTTP calls include `User-Agent: tovloy-backend/1.0` to pass Cloudflare bot checks.

---

## book — tovloy.com ✅

### Backend
- ✅ `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id` on Booking (migration 0021)
- ✅ `payment_gateways` JSON on Organization (`id`, `name`, `enabled`, `checkoutApiUrl`, `checkApiUrl`, `secretHash`)
- ✅ `PaymentGatewaysView` — admin CRUD (add / update / delete, secret hashed on create)
- ✅ `SetPaymentMethodView` — saves `cash`, `transfer`, or gateway id to `payment_method`
- ✅ `GatewayCheckoutView` — POSTs to `checkoutApiUrl` with `{ref, amount, callbackUrl, returnUrl}`, persists `invoiceId` + `payment_method`, returns `{invoiceId, redirectUrl}`
- ✅ `GatewayCheckPaymentView` — POSTs to `checkApiUrl` with `{ref}`, marks paid if `status=paid`
- ✅ `PaymentCallbackView` — HMAC-SHA256 verify on `X-Tovloy-Signature`, marks booking paid
- ✅ Lookup response includes `payment_method`, `paid_at`, `payment_gateway_id`, `org_theme_palette`, `org_theme_mode`
- ✅ `User-Agent: tovloy-backend/1.0` on all outbound HTTP calls (bypasses Cloudflare)
- ✅ `callbackUrl` built server-side: `{API_BASE_URL}/api/orgs/{slug}/pay/{gateway_id}/callback/`
- ✅ `returnUrl` forwarded from frontend (`window.location.href`) — not constructed server-side

### Admin
- ✅ Gateway CRUD on payment settings page
- ✅ Modal: inputs at top, "Хэрхэн ажилладаг вэ?" guide, GenAI prompt with copy button
- ✅ Callback URL shown in edit mode (read-only)
- ✅ History/pending pages: human-readable method label, paid status, `paid_at`
- ✅ `PayModal`: emits stable keys (`cash`, `transfer`, gateway id)
- ⬜ Manual "Шалгах" button per booking in admin

### Frontend (booking ref page)
- ✅ Theme applied immediately from lookup response (no flash)
- ✅ All methods shown as unified `MethodRow` components (cash, transfer, gateways)
- ✅ Clicking any method row saves to DB immediately (`setPaymentMethod`)
- ✅ Last selected method restored on page reload
- ✅ Only auto-expand when exactly one method exists; otherwise restore from `payment_method`
- ✅ Gateway row: "Төлбөр хийгээгүй бол" / "Төлбөр хийсэн бол" two-column layout
- ✅ "Төлөх" → `gatewayCheckout` → `window.location.href = redirectUrl`
- ✅ "Шалгах" → `gatewayCheck` → updates paid state if confirmed
- ✅ Blocking overlay + spinner while pay/check in flight
- ✅ On load: if `payment_gateway_id` set and unpaid, silently call check once
- ✅ Paid state shows method label + `paid_at`
- ✅ Error messages shown for both gateway and check failures

---

## shop — neelttei.com

### Backend — existing
- ✅ `is_paid`, `payment_method`, `payment_status`, `payment_gateway_id`, `payment_gateway_name` on Order
- ✅ `ShopSettings.payments` JSON: `{cashOnDelivery, bankTransfer, bankName, accountNumber, accountHolder, gateways[]}`
- ✅ `gateways[]` schema: `{id, name, checkoutUrl, enabled, secretHash}` — note: field is `checkoutUrl` not `checkoutApiUrl`
- ✅ `public_initiate_payment` — SSRF-protected, POSTs to `checkoutUrl`, saves `payment_gateway_id`
- ✅ `public_payment_callback` — HMAC-SHA256 via `X-Neelttei-Signature`, marks `is_paid`/`payment_status`
- ✅ `public_order_detail` — returns full order including `isPaid`, `paymentMethod`, `paymentGatewayId`
- ✅ `User-Agent: Neelttei-Shop/1.0` on outbound HTTP calls (already set)
- ✅ `callbackUrl` built server-side: `https://api.neelttei.com/api/pay/{slug}/{gateway_id}/callback/`

### Backend — needs changing
- ⬜ `paid_at` field on Order (migration needed — currently only Invoice has it)
- ⬜ `initiate_payment`: accept `returnUrl` from frontend, forward to processor, save `payment_method` to gateway id
- ⬜ `initiate_payment`: drop HTML/instructions/bleach handling — only `{invoiceId, redirectUrl}` response needed
- ⬜ `initiate_payment`: add `checkApiUrl` support alongside existing `checkoutUrl`
- ⬜ `payment_callback`: set `paid_at = now()` when marking paid
- ⬜ `public_check_payment` — new endpoint: POST to gateway `checkApiUrl`, mark paid if confirmed
- ⬜ `public_set_payment_method` — new endpoint: save `cash`/`transfer`/gateway-id to `payment_method`
- ⬜ Lookup/order-detail response: include `org_theme_*` or equivalent for immediate theme on order page

### Admin
- ✅ Gateway CRUD in settings form (name, checkoutUrl, enabled, secret shown once)
- ⬜ Gateway modal: add `checkApiUrl` field + guide + GenAI prompt (matching book admin modal)
- ⬜ Manual "Шалгах" button per order

### Frontend (order confirmation page)
- ✅ Shows bank transfer details (bankName, accountNumber, accountHolder)
- ✅ Shows paid/unpaid badge
- ✅ `OnlinePaymentPanel` handles redirect case already (`window.location.href = redirectUrl`)
- ⬜ Replace `OnlinePaymentPanel` with unified `MethodRow` UI matching book (cash, transfer, gateways all as rows)
- ⬜ Gateway row: "Төлбөр хийгээгүй бол / Төлбөр хийсэн бол" two-column layout
- ⬜ On page load: if gateway pending, call check endpoint once silently
- ⬜ Remove polling (3s interval) — replace with on-load check + manual "Шалгах" button
- ⬜ Blocking overlay during pay/check
- ⬜ `payment_method` saved when method row clicked (not just at checkout initiation)

---

## box — delibox.app

### Backend
- ⬜ `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id` on order entity (migration)
- ⬜ `payment_gateways` JSON on org settings
- ⬜ `PaymentGatewaysView` — admin CRUD
- ⬜ `SetPaymentMethodView`
- ⬜ `GatewayCheckoutView` — redirect flow
- ⬜ `GatewayCheckPaymentView`
- ⬜ `PaymentCallbackView` — HMAC verify
- ⬜ `User-Agent: tovloy-backend/1.0` on outbound HTTP calls

### Admin
- ⬜ Gateway CRUD + payment settings modal
- ⬜ Method labels + paid status in order list/detail

### Frontend
- ⬜ Unified method row UI
- ⬜ Redirect flow + on-load check
- ⬜ "Шалгах" manual button, blocking overlay

---

## menu — shiree.com

### Backend
- ⬜ `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id` on order entity (migration)
- ⬜ `payment_gateways` JSON on restaurant settings
- ⬜ `PaymentGatewaysView` — admin CRUD
- ⬜ `SetPaymentMethodView`
- ⬜ `GatewayCheckoutView` — redirect flow
- ⬜ `GatewayCheckPaymentView`
- ⬜ `PaymentCallbackView` — HMAC verify
- ⬜ `User-Agent: tovloy-backend/1.0` on outbound HTTP calls

### Admin
- ⬜ Gateway CRUD + payment settings modal
- ⬜ Method labels + paid status in order list/detail

### Frontend
- ⬜ Unified method row UI
- ⬜ Redirect flow + on-load check
- ⬜ "Шалгах" manual button, blocking overlay
