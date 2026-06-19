# Khanbank Payment Processor

> **Provider research, not a client-app UI contract.** A Khanbank adapter owns statement polling, matching, and customer instructions. It must present that experience on its hosted page and expose the generic redirect/check contract in [../plan.md](../plan.md). Product frontends do not implement provider-specific polling.

Khanbank provides a corporate banking API for checking incoming transfers. Unlike QPay there is no payment link or QR — the user simply makes a regular bank transfer to your account, and your system matches the transfer against pending orders by amount + reference code.

## How it works

1. Your backend authenticates with the Khanbank API using HTTP Basic auth (client credentials → Bearer token).
2. When a user wants to pay, you show them: account number, exact amount, and a unique reference code to put in the transfer description.
3. The user opens their own bank app (any bank) and sends a transfer to your Khanbank account.
4. Khanbank may POST a callback, but this is unreliable.
5. You poll the statement endpoint to download new transactions, then match transactions to pending orders by searching the description for the reference code and verifying the amount.

## Authentication

- **Type:** HTTP Basic → Bearer token (client_credentials grant)
- **Token lifespan:** ~28 minutes (store expiry as `now + 28 minutes`)
- **Refresh:** Re-authenticate with Basic auth — no refresh token
- **Storage:** Store token + expiry in `SiteSetting` or equivalent
- **Required env vars:**
  - `KHAN_CRED` — Base64-encoded `client_id:client_secret` (provided by Khanbank corporate portal)

```
POST https://api.khanbank.com/v1/auth/token?grant_type=client_credentials
Authorization: Basic <KHAN_CRED>
Content-Type: application/x-www-form-urlencoded

(body: = )
```

## Polling Statement

```
GET https://api.khanbank.com/v1/statements/<account_number>/record?record=<last_record_index>
Authorization: Bearer <token>
```

- `record` is a monotonic index — store the highest seen record number and use it to paginate new transactions only
- Returns `{ transactions: [{ record, postDate, tranDate, amount, description, relatedAccount? }] }`
- Call this on a schedule (e.g. every 3 minutes) or when manually triggered

## Matching Logic

Each unpaid order/booking should have a short unique **reference code** (e.g. 7 alphanumeric characters like `AB3XK9Q`). The user puts this code in their transfer description.

To match:

1. Download new transactions via the statement endpoint
2. For each transaction, strip non-alphanumeric chars from the description, split into words
3. Look for any 7-char alphanumeric word — that's the reference code
4. Find the pending entity with that code AND matching amount (integer comparison)
5. If found → mark as paid, link transaction to entity

```python
cleaned = re.sub(r"[^A-Za-z0-9]", " ", transaction.description)
for word in cleaned.split():
    if re.fullmatch(r"[A-Za-z0-9]{7}", word):
        match = PendingEntity.objects.filter(code=word.upper(), amount=int(float(tx.amount))).first()
        if match:
            # mark paid
```

## What to show the user

Display as a clean payment instruction box:

| Field | Value |
|-------|-------|
| Банк | Хаан Банк |
| Дансны дугаар | `5219597558` (your account number) |
| Хүлээн авагчийн нэр | Your business name |
| Гүйлгээний утга | `AB3XK9Q` (the reference code — **must copy exactly**) |
| Дүн | `15,000₮` |

- Make the reference code easy to copy (tap-to-copy button)
- Warn clearly: "Гүйлгээний утгад код оруулна уу — оруулаагүй тохиолдолд автоматаар баталгаажихгүй"
- Show a "Би шилжүүллээ" (I transferred) button that triggers a manual poll

## Callback

Khanbank may POST a callback but it is unreliable. Treat it as a trigger to run the matching poll immediately — don't rely on callback body for the amount or reference. Always re-download the statement and run your own matching logic.

## Manual Check

Build an admin action and a user-facing button to trigger `check_for_khan_transactions()` on demand. Throttle to prevent hammering the API (e.g. don't re-check if last check was <3 minutes ago).

## Quirks & gotchas

- Amount matching: Khanbank returns amounts as strings that may be floats (`"15000.00"`) — normalize with `int(float(amount))`
- The `record` index is monotonic across the account lifetime — never reset it
- Tokens expire in ~28 minutes — always check expiry before calling; re-auth if stale
- Reference codes must be unique per pending payment but short enough that users can type them correctly; 7 alphanumeric chars is a good balance
- Users often forget or misspell the reference code — build admin tooling to manually match transactions
