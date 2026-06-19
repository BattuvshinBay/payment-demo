# Payment Integration Context

Status: **implemented across all four products** as of 2026-06-19.

This folder is the source of truth for storefront payments in:

| Product | Public domain | Entity |
|---|---|---|
| Book | tovloy.com | Booking |
| Shop | neelttei.com | Order |
| Box | delibox.app | Delivery order |
| Menu | shiree.app | Table order |

## Canonical documents

- [architecture.md](architecture.md) — deployed system design and data flow.
- [plan.md](plan.md) — processor contract and client-app integration rules.
- [requirements.md](requirements.md) — completed product requirements and acceptance rules.
- [checklist.md](checklist.md) — implementation inventory for all four products.
- [mock-payment/README.md](mock-payment/README.md) — redirect-flow test processor.
- [processors/](processors/) — provider-specific research; adapters must still expose the generic redirect contract.

## Current operating model

There is no mandatory shared payment-service layer. Each organization configures one or more HTTPS gateway adapter endpoints in its own product. The product backend calls those endpoints, redirects the customer to the processor-owned payment page, accepts an HMAC callback, and supports one-time/manual status checks.

Static cash and bank-transfer methods remain product-managed and can be marked paid manually.

## Completion rule

The integration is considered complete when:

1. Payment settings expose cash, transfer, and external gateways.
2. The confirmation page records the chosen method and supports redirect payment.
3. The invoice ID is persisted before redirect.
4. Callback, return-page check, manual check, and admin override converge on the same paid state.
5. Admin order/booking views show and can change method and paid status.
6. Secrets never reach public storefront responses.

All four products currently satisfy these rules. See [checklist.md](checklist.md) for product-specific details.
