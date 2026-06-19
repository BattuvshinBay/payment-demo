# Payment Requirements

The definitive spec for how payment works across all four apps.
Written before implementation so nothing gets built inconsistently.

Systems:
- **shop** — neelttei.com (orders)
- **box** — delibox.app (delivery orders)
- **book** — tovloy.com (bookings)
- **menu** — shiree.com (table orders)

---

## 1. Payment Methods

Every org/shop can offer a mix of static and dynamic methods. They are independent — enabling one doesn't require enabling another.

### Static methods (org handles manually)

| Key | Mongolian label | Who confirms payment |
|-----|----------------|---------------------|
| `cash` | Бэлнээр | Org sets paid manually |
| `transfer` | Дансаар шилжүүлэх | Org checks their bank, sets paid manually |

Both static methods require a **description** written by the org admin. This is what the user reads after selecting the method — it must tell them exactly what to do.

- Cash description example: "Хүргэлтийн үед бэлэн мөнгөөр төлнө үү."
- Transfer description example: "Голомт банк · 1234567890 · Батбаяр ХХК · Гүйлгээний утганд захиалгын дугаараа бичнэ үү."

A static method without a description is useless to the user. The admin UI must make this obvious — show a placeholder and a warning if left empty.

### Dynamic gateways (Payment Service handles automatically)

Configured by connecting to the Payment Service. Each gateway has a name (e.g. "QPay", "Khanbank"), a `checkoutUrl` pointing to the Payment Service, and a shared secret for callback verification.

The org can enable or disable any gateway at any time. Disabled gateways are not shown to users.

See `plan.md` for the technical integration details.

---

## 2. Org Admin Settings

The payment settings page in each app's admin must cover all of the following, without any of it being gated behind another toggle.

### Static method settings

```
[ ] Бэлнээр (cash)
    ┌─────────────────────────────────────────┐
    │ Хэрэглэгчид харуулах тайлбар            │
    │ (e.g. "Хүргэлтийн үед бэлнээр төлнө үү")│
    └─────────────────────────────────────────┘

[ ] Дансаар шилжүүлэх (bank transfer)
    ┌─────────────────────────────────────────┐
    │ Хэрэглэгчид харуулах тайлбар            │
    │ (e.g. "Голомт · 1234567890 · Нэр")     │
    └─────────────────────────────────────────┘
```

- Checkbox enables/disables the method
- Description textarea is always visible when the method is enabled
- Description is required in spirit — show a warning or placeholder if blank

### Dynamic gateway settings

```
Онлайн төлбөрийн гарц
──────────────────────────────────────────
QPay          [Идэвхтэй ●]  [Засах] [Устгах]
Khanbank      [Идэвхгүй ○]  [Засах] [Устгах]
──────────────────────────────────────────
[+ Шинэ гарц нэмэх]
```

- Each gateway shows: name, active/inactive toggle, edit, delete
- Adding a gateway requires: name, checkoutUrl (from Payment Service), secret
- Editing allows: rename, toggle enabled, rotate secret
- Secret is write-only — shown once at creation, never displayed again
- The callback URL for that gateway is shown in the edit form (read-only, for the Payment Service operator to configure)

### Confirmation fee (book only)

book has a "confirmation fee" concept where the org charges a deposit at booking time to reduce no-shows. This is a separate toggle from payment methods.

```
[ ] Захиалга баталгаажуулах төлбөр
    Дүн: [_____] ₮
    Тайлбар: [___________________________]
```

This is independent of payment methods — an org can require a confirmation fee while offering cash, transfer, or gateway as the payment method for that fee.

---

## 3. What the User Sees After Placing Order/Booking

The payment step appears immediately after the order or booking is created.

### Method selector

Shown when at least one method is enabled. If only one method is enabled, skip the selector and go straight to that method's screen.

```
Төлбөр төлөх
─────────────────────────────
○  Бэлнээр
○  Дансаар шилжүүлэх
○  QPay
○  Khanbank
```

### Cash screen

After selecting cash — show the org's description and a confirmation. No further action from the user.

```
✓  Бэлнээр төлнө үү

   [org's cash description text]

   Захиалга баталгаажлаа.
```

### Bank transfer screen (static)

After selecting transfer — show the org's description. The user reads it and goes to their own bank app. No API call.

```
Дансаар шилжүүлэх

   [org's transfer description text]

   [Би шилжүүллээ]
```

"Би шилжүүллээ" is just a confirmation — it does not trigger any API check. The org will manually verify and mark paid.

### QR payment screen (type = "qpay")

After selecting a QPay-type gateway — call `/initiate/`, then show:

```
QPay-ээр төлөх                     15,000₮

   ┌──────────────────────────┐
   │       [QR image]         │
   └──────────────────────────┘

   Банкны аппаар нээх:
   [Khan]  [Golomt]  [TDB]  [Capitron]  ...

   ↻ Шалгаж байна...
   [Гараар шалгах]
```

- QR image is `data:image/png;base64,<qrImage>` from the Payment Service response
- Deeplink buttons open the respective bank app directly
- Auto-poll `/check/` every 5 seconds silently
- "Гараар шалгах" triggers immediate check and shows a spinner
- On paid → replace entire block with a success message

### Bank transfer screen (type = "bank_transfer", dynamic)

After selecting a Khanbank-type gateway — call `/initiate/`, then show:

```
Дансаар шилжүүлэх                  15,000₮

   Банк          Хаан Банк
   Дансны дугаар 5219597558    [хуулах]
   Нэр           ТА ХХК
   Гүйлгээний утга  AB3XK9Q   [хуулах]
   Дүн           15,000₮      [хуулах]

   ⚠ Гүйлгээний утганд AB3XK9Q кодыг
     заавал бичнэ үү

   [Би шилжүүллээ — шалгах]
```

- All fields come from the Payment Service `/initiate/` response
- Copy buttons on account number, reference code, and amount
- "Би шилжүүллээ" triggers `/check/` and shows a spinner
- Auto-poll every 15 seconds
- On paid → success message

### Redirect screen (type = "redirect")

After selecting a redirect-type gateway — call `/initiate/`, then redirect:

```javascript
window.location.href = redirectUrl;
```

The payment gateway handles the full UI. When the user returns, `/check/` is called to confirm status.

### Success state

When any dynamic payment is confirmed paid:

```
✓  Төлбөр амжилттай хийгдлээ

   QPay · 2026-06-18 14:32
```

---

## 4. Payment Status Display in Admin

### In order/booking lists (table view)

Every row must show:

| What | How |
|------|-----|
| Payment method | Text label: "Бэлнээр", "Шилжүүлэг", "QPay", etc. |
| Paid status | Toggle or badge: paid / unpaid |
| Paid at | Small timestamp, shown only when paid |

The method label is always shown, even when unpaid — it tells the org what to expect (e.g. "this person said they'll pay cash").

### In order/booking detail (expanded or modal view)

Show all three fields clearly:

```
Төлбөр
───────────────────────────
Арга:      QPay
Статус:    ✓ Төлөгдсөн
Огноо:     2026-06-18 14:32
```

If not paid:

```
Төлбөр
───────────────────────────
Арга:      Дансаар шилжүүлэх
Статус:    ○ Төлөгдөөгүй
```

### Manual paid toggle

The org can manually mark any order/booking as paid or unpaid from the admin. This is always available regardless of payment method — needed for cash, transfer, and as a manual override for failed gateway confirmations.

When toggling to paid manually, optionally ask for the payment method if not already set.

---

## 5. Payment Fields on Every Entity

```python
is_paid            = BooleanField(default=False)
payment_method     = CharField(max_length=40, blank=True, default="")
# "cash" | "transfer" | gateway name (e.g. "QPay", "Khanbank")

paid_at            = DateTimeField(null=True, blank=True)
# Set to now() when is_paid becomes True. Never updated after that.

payment_gateway_id = CharField(max_length=128, blank=True, default="")
# Invoice/transaction ID from the Payment Service. Empty for cash/transfer.
```

Rules:
- `paid_at` is set exactly once — when `is_paid` first becomes `True`
- `paid_at` is cleared if `is_paid` is manually set back to `False`
- `payment_method` can be set before payment (user selected a method) or at time of payment
- `payment_gateway_id` is only set for dynamic gateway payments

---

## 6. What Is Currently Broken / Missing Per App

### book (tovloy.com)
- Admin payment page gates everything (static methods, gateways) behind `confirmation_fee_enabled` — must be independent
- Admin history page shows payment column only when `confirmation_fee_enabled` — same problem
- `paid_at` and `payment_gateway_id` now exist on Booking (added in migration 0021)
- `payment_method` uses the Mongolian label string (e.g. "Бэлнээр") as the stored value instead of the key (`cash`) — partially fixed for new bookings, legacy values need normalising on display

### shop (neelttei.com)
- Uses `cashOnDelivery` setting key instead of `cash` — inconsistent with the standard
- Static methods (cash / transfer) have bank account fields but no freeform description field for cash
- `paid_at` field missing on Order
- No `/check/` endpoint for manual/poll verification

### box (delibox.app)
- No payment fields on order entity
- No payment settings on org
- No payment endpoints
- No payment UI

### menu (shiree.com)
- No payment fields on order entity
- No payment settings on restaurant
- No payment endpoints
- No payment UI

---

## 7. Implementation Priority

1. **book** — fix the admin payment page (remove confirmation_fee gate), fix history page payment column, add payment type display to booking ref page
2. **shop** — add `paid_at`, add `/check/` endpoint, add cash description field, normalise `cashOnDelivery` → `cash` key
3. **box** — build from scratch following this spec
4. **menu** — build from scratch following this spec
5. **Payment Service** — build as a separate project; until it exists, gateways work via the current generic proxy (checkoutUrl / checkApiUrl) already in book and shop
