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
- ✅ Manual "Шалгах" button per booking in admin (pending + history pages + history detail panel)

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
- ✅ `paid_at` field on Order (migration 0014)
- ✅ `payment_method` max_length 16→64 to hold gateway UUIDs (migration 0015)
- ✅ `initiate_payment`: accepts `returnUrl` from frontend, sends `{ref, amount, callbackUrl, returnUrl}` to processor
- ✅ `initiate_payment`: saves gateway UUID to `payment_method` at initiate time
- ✅ `initiate_payment`: redirect-only response `{invoiceId, redirectUrl}` — HTML/bleach removed
- ✅ `initiate_payment`: reads `checkoutApiUrl` (falls back to `checkoutUrl`)
- ✅ `normalize_payment_gateways`: stores `checkoutApiUrl` + `checkApiUrl`, accepts both old and new field names
- ✅ `payment_callback`: sets `paid_at = now()` when marking paid; matches on `payment_method` (gateway UUID)
- ✅ `payment_callback`: accepts `ref` field alongside legacy `orderCode`
- ✅ `order_payload`: includes `paidAt`
- ✅ `public_check_payment` — new: POST to gateway `checkApiUrl`, marks paid if confirmed
- ✅ `public_set_payment_method` — new: saves `cash`/`transfer`/gateway-uuid to `payment_method`
- ✅ Order detail / shop data response: theme applied via layout SSR (no flash — layout fetches `/api/public/<slug>/` server-side before render)

### Admin
- ✅ Gateway CRUD in settings form (name, checkoutApiUrl, checkApiUrl, enabled, secret shown once on create)
- ✅ Gateway modal: `checkoutApiUrl` + `checkApiUrl` fields, "Хэрхэн ажилладаг вэ?" guide, GenAI prompt with copy, callback URL in edit mode
- ✅ Manual "Шалгах" button per order (shown when gateway payment initiated but unpaid)

### Frontend (order confirmation page)
- ✅ `PaymentPanel` client component — unified `MethodRow` for cash, transfer, gateways
- ✅ On load: silently calls check endpoint once if gateway payment was initiated but unpaid
- ✅ No polling — manual "Шалгах" button with blocking overlay
- ✅ "Төлбөр хийгээгүй бол / Төлбөр хийсэн бол" two-column layout in gateway row
- ✅ `payment_method` saved to DB when any method row is clicked
- ✅ Last selected method restored on page reload; auto-expands only if one method total
- ✅ `paidAt` shown on success
- ✅ Bank transfer details shown inline in transfer row (no separate section)
- ✅ Paid/unpaid state fully client-side after initial server render

---

## box — delibox.app

### Backend
- ✅ `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id` on order entity (migration)
- ✅ `payment_gateways` JSON on store settings
- ✅ `PaymentGatewaysView` — admin add, enable/disable, rotate, delete
- ✅ `SetPaymentMethodView`
- ✅ `GatewayCheckoutView` — redirect flow
- ✅ `GatewayCheckPaymentView`
- ✅ `PaymentCallbackView` — HMAC verify
- ✅ `User-Agent: delibox-backend/1.0` on outbound HTTP calls

### Admin
- ✅ Gateway add/toggle/delete + payment settings panel
- ✅ Method labels + paid status in order history/detail + manual override

### Frontend
- ✅ Unified method row UI
- ✅ Redirect flow + on-load check
- ✅ "Шалгах" manual button, blocking overlay

---

## menu — shiree.com

### Backend
- ✅ `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id` on Order (migration 0004)
- ✅ `payment_gateways` JSON field on Restaurant (migration 0012)
- ✅ `payment_gateways` admin CRUD — `GET/PATCH /api/setup/payment-gateways/`
- ✅ `public_set_payment_method` — POST `/api/menu/<slug>/orders/<id>/set-payment-method/`
- ✅ `public_initiate_payment` — redirect flow, SSRF-protected, saves gateway UUID + invoiceId
- ✅ `public_check_payment` — POSTs to checkApiUrl, marks paid if confirmed
- ✅ `public_payment_callback` — HMAC-SHA256 via `X-Shiree-Signature`, marks paid
- ✅ `admin_check_payment` — admin manually checks payment status per order
- ✅ `User-Agent: shiree-menu/1.0` on outbound HTTP calls
- ✅ `validate_table` response includes enabled `payment_gateways`
- ✅ `restaurant_settings` response includes `payment_gateways`
- ✅ `OrderReadSerializer` includes payment fields
- ✅ Cash/COD + bank-transfer toggles and descriptions on Restaurant (migration 0013)
- ✅ Public payment actions require the matching table QR token
- ✅ Staff payment PATCH supports separate method and paid-status changes
- ✅ Order-history row serializer includes payment fields

### Admin
- ✅ Gateway CRUD in setup/account page (add, edit, delete, toggle enabled, secret shown once)
- ✅ GenAI prompt with copy button in gateway form
- ✅ Callback URL shown in edit mode
- ✅ Manual "Шалгах" button per order in order history
- ✅ Static cash/COD and bank-transfer settings beside external gateways
- ✅ Separate paid-status toggle and click-to-close payment-method modal per order

### Frontend
- ✅ Payment panel on `/sent` page — gateway rows with Төлөх / Шалгах
- ✅ On load: silently checks once if gateway payment was initiated but unpaid
- ✅ Last selected method restored from sessionStorage
- ✅ Paid state shown with timestamp
- ✅ Order `id` + payment state passed via sessionStorage from CartScreen
- ✅ Cash, transfer, and external gateways shown as one unified method list
