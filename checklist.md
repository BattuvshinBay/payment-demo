# Payment Integration Checklist

Overall status: **✅ complete across all four products**.

Legend: ✅ implemented and deployed.

## Shared contract

- ✅ Static cash and bank-transfer methods.
- ✅ Dynamic external gateways configured per organization/store.
- ✅ Stable gateway ID stored as `payment_method`.
- ✅ Processor invoice ID stored before redirect.
- ✅ Redirect-only processor UI.
- ✅ Server-generated callback URL.
- ✅ One-time return-page check; no continuous polling.
- ✅ Manual customer and admin check actions.
- ✅ Signed, idempotent callbacks.
- ✅ SSRF-protected HTTPS checkout/check requests.
- ✅ Public storefront responses exclude callback secrets.
- ✅ Admin method/status controls.
- ✅ Paid timestamp displayed.

## Book — tovloy.com ✅

### Backend

- ✅ Booking payment fields: `is_paid`, `payment_method`, `paid_at`, `payment_gateway_id`.
- ✅ Organization `payment_gateways` configuration.
- ✅ Admin gateway create/update/delete and secret rotation.
- ✅ Static/gateway method selection.
- ✅ Checkout, check, and callback endpoints.
- ✅ `X-Tovloy-Signature` callback verification.
- ✅ Server callback URL and frontend-supplied return URL.
- ✅ Outbound `tovloy-backend/1.0` user agent.

### Admin

- ✅ Payment settings independent of confirmation-fee settings.
- ✅ Gateway modal, instructions, GenAI prompt, and callback URL.
- ✅ Method, paid state, and timestamp in pending/history views.
- ✅ Manual processor check and manual override.

### Customer

- ✅ Immediate themed booking-reference page.
- ✅ Unified method rows.
- ✅ Redirect, return, one-time check, and manual check.
- ✅ Blocking gateway action state and errors.
- ✅ Restored selection and paid state.

## Shop — neelttei.com ✅

### Backend

- ✅ Order payment fields including `paid_at` and gateway-compatible method length.
- ✅ `ShopSettings.payments` with static methods and gateways.
- ✅ Compatibility for legacy `checkoutUrl`; canonical `checkoutApiUrl` and `checkApiUrl`.
- ✅ SSRF-safe checkout/check requests.
- ✅ Redirect initiation persists gateway ID and invoice ID.
- ✅ Public check and static-method endpoints.
- ✅ `X-Neelttei-Signature` callback verification.
- ✅ Order payload includes paid state and timestamp.

### Admin/customer

- ✅ Gateway CRUD, one-time secret, guide, prompt, and callback URL.
- ✅ Manual order check.
- ✅ Unified confirmation-page methods and transfer details.
- ✅ Redirect, return-page check, manual check, blocking state, and paid timestamp.

## Box — delibox.app ✅

### Backend

- ✅ Order payment fields and store gateway settings.
- ✅ Gateway add/enable/rotate/delete.
- ✅ Set-method, checkout, check, and callback operations.
- ✅ `X-Delibox-Signature` callback verification.
- ✅ Outbound `delibox-backend/1.0` user agent.

### Admin/customer

- ✅ Cash, transfer, and external processor settings.
- ✅ Separate paid-status toggle and payment-method modal.
- ✅ Method/status in dashboard and order views.
- ✅ Unified storefront method rows.
- ✅ Redirect, one-time return check, manual check, and blocking state.

## Menu — shiree.app ✅

### Backend

- ✅ Order payment fields (orders migration 0004).
- ✅ Restaurant gateways (restaurants migration 0012).
- ✅ Cash/transfer settings and descriptions (restaurants migration 0013).
- ✅ Gateway admin API and write-only/generated secret.
- ✅ Set-method, checkout, check, callback, and admin-check operations.
- ✅ SSRF-safe DNS-pinned outbound HTTPS.
- ✅ `X-Shiree-Signature` callback verification.
- ✅ Table payment proof token and confirmation order reference.
- ✅ Staff method/status PATCH and history serializer fields.
- ✅ Callback base defaults to `https://api.shiree.app`.
- ✅ Outbound `shiree-menu/1.0 (+https://shiree.app)` user agent.

### Admin

- ✅ Autosaving cash/transfer settings.
- ✅ External gateway CRUD, prompt, callback URL, and one-time secret.
- ✅ Separate paid toggle and click-to-close method modal.
- ✅ Manual gateway check.
- ✅ Two independent notification switches:
  - new-order notification;
  - payment-completion notification.

### Customer

- ✅ Payment methods on the sent/confirmation page.
- ✅ Centered brand “Төлбөр төлөх” divider.
- ✅ Confirmation URL carries order ID with session fallback.
- ✅ Static and gateway method rows.
- ✅ Redirect, invoice persistence, one-time return check, and manual check.
- ✅ Dark-theme paid/total styling and paid timestamp.

### Notifications

- ✅ New-order alerts can be enabled independently.
- ✅ Payment-completion alerts can be enabled independently.
- ✅ Payment transition is claimed once across callback, check, and admin paths.
- ✅ Payment-only mode sends all order items/options, note, total, method, status, and timestamp.
- ✅ Compatibility migration preserves the earlier paid-only preference.

## Test processor

- ✅ Mock redirect processor supports checkout, hosted pay page, return URL, check, callback, reset, and callback replay.
- ✅ Dashboard available at `https://mock-payment.tuvshin.dev`.

## Operational follow-up

No client-app payment implementation remains. Future work is operational:

- provision real provider adapter URLs and credentials;
- monitor callback/check failures;
- rotate gateway secrets as required;
- keep provider research in `processors/` aligned with the generic redirect contract.
