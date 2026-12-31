---
title: tenant-spend-status
authors:
  - omer-vishlitzky
creation-date: 2026-12-16
last-updated: 2026-12-16
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8095
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-3784-billing-integration-mvp"
---

# Tenant spend status

The billing adapter gains a spend-status capability and a `GetSpendStatus` operation, and a new
public, tenant-scoped `SpendStatuses.Get` answers whether a tenant can still spend and how much
is left. The private server resolves the tenant's active billing assignment to its billing
account, the adapter reads the provider once per request, and the server normalizes the answer
with per-value provenance; prepaid wallets and postpaid budgets share the read model. A
deployable billing stub and the deterministic fake cover every state without a provider; the
M360 adapter reads the Dynamic Consumption Wallet best-effort pending live verification. See
[PRD](prd.md) for detailed requirements.

## High-Level Design

```mermaid
flowchart LR
    TA(["Tenant Admin"]) -->|"own tenant"| PUB
    CPA(["Cloud Provider Admin"]) -->|"any tenant"| PUB
    subgraph FS["fulfillment-service"]
        PUB["SpendStatuses public (new)"]
        PRIV["SpendStatuses private (new)"]
        STORE[("assignment + account store")]
    end
    ADP["billing Adapter + GetSpendStatus (new)"]
    M360["M360 wallet read (new)"]
    STUB["billing-stub deployable fake (new)"]
    PUB --> PRIV
    PRIV --> STORE
    PRIV -->|"read-through"| ADP
    ADP --> M360
    ADP --> STUB
```

The public server enforces tenant visibility, then delegates to the private server. The private
server resolves the tenant's active billing assignment to its billing account through the
existing assignment store and reads the provider once per request through the adapter. Nothing
is stored: no new tables, no poller, no cache. The `Adapter` interface gains
`GetSpendStatus(ctx, ref AccountRef) (SpendStatus, error)` and `Capabilities() []Capability`;
`BillingProviderStatuses.Get` reports the declaration instead of the hardcoded `PRICING` list.
M360 reports `PRICING` and `SPEND_STATUS`; a provider without wallet reads reports the capability
absent, and the read then returns `UNKNOWN` with reason `UNSUPPORTED` rather than a provider
failure.

The provider answer is normalized, never passed through: funding mode (`PREPAID_WALLET` or
`POSTPAID_BUDGET`), balance, optional ceiling, provider-reported state (`FUNDED`, `LOW`,
`DEPLETED`, `UNKNOWN`), optional provider-reported percentage, and the retrieval time. Amounts
are decimal text with an uppercase three-letter currency, exactly like rate-card values; nothing
is invented or defaulted. The response derives the eligibility signal (`ELIGIBLE`,
`NOT_ELIGIBLE`, `UNKNOWN`) from the state and staleness from the age of `retrieved_at`.

### Definitions

- **Wallet** — money already settled, held by the provider (M360: the Dynamic Consumption
  Wallet). **Budget** — a ceiling on future spend. Both are provider-held.
- **Read-through** — every response comes from a provider read made during the request; nothing
  is stored or cached.
- **Overdraft window** — latency from a unit of consumption to the balance reflecting it.

### Guard Rails

1. Unknown is distinct from zero everywhere: a provider failure yields `UNKNOWN` /
   `PROVIDER_UNAVAILABLE`, a provider answering unknown yields `UNKNOWN` / `PROVIDER_REPORTED`,
   and only a provider-reported zero balance is `DEPLETED`; a reported balance is kept even
   when the state is unknown.
2. `UNKNOWN` carries exactly one of five reasons: `NOT_CONFIGURED`,
   `NO_ACTIVE_BILLING_ASSIGNMENT`, `UNSUPPORTED`, `PROVIDER_REPORTED`, `PROVIDER_UNAVAILABLE`.
3. OSAC never derives `LOW` from an amount (threshold evaluation is a separate feature) and
   never invents or defaults an amount or a currency.
4. Every response comes from one provider read made during the request, so an answer's maximum
   age is that read's response time.
5. Each remaining percentage is marked `PROVIDER` or `DERIVED`; it is derived from balance and
   ceiling only when a ceiling exists, and omitted without one.
6. No provider identifier, credential or raw response body reaches the response, logs or
   metrics; provider text is sanitized.
7. A caller without total visibility who cannot see the tenant gets `NotFound`, so a Tenant
   Admin reads only their own tenant.
8. Project scope is rejected with `INVALID_ARGUMENT` / `SPEND_STATUS_PROJECT_SCOPE_UNSUPPORTED`,
   keeping the response shape ready for project funding.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| `osac.public.v1.SpendStatuses/Get` — `GET /api/fulfillment/v1/spend_status/{tenant}` | New tenant-scoped read; the request carries `scope` | Tenant Admins: own tenant only. Platform admins, incl. `cloud-provider-admin`, read any tenant |
| `osac.private.v1.SpendStatuses/Get` — `GET /api/private/v1/spend_status/{tenant}` | New private read backing the public one | Existing private-API callers; the public server delegates after its visibility check |
| Migration 178 | Adds `{"service":"osac.public.spendstatuses","methods":["get"]}` to the `tenant-admin` Role and the managed-tenant-admin limit | Grants human JWT tenant admins. Permission rules live in the database; Rego was removed upstream (OSAC-6936) |
| `BillingProviderStatuses.Get` | Reports adapter-declared capabilities (`PRICING`, `SPEND_STATUS`) instead of hardcoded `PRICING` | Unchanged |
| `osac get spendstatus [TENANT]` | New CLI command; the tenant argument defaults to the selected tenant | Same as the route it calls: public, or private under `osac login --private` |

This public surface is a recorded, deliberate difference from the private-only billing services
of OSAC-6871, stated in the proto service comment and the billing guide. The response carries
`scope`, `tenant`, `funding_mode`, `balance {amount, currency}`, `ceiling {amount, currency}`,
`remaining_percentage`, `remaining_percentage_source`, `state`, `unknown_reason`,
`provisioning_eligibility`, `retrieved_at` and `staleness`. The CLI prints a table; `-o json` and
`-o yaml` go through protojson; keys, `--filter` and `--watch` are rejected.

## Observability

A counter labels each read by outcome — funded, low, depleted, unknown by reason, unsupported,
not configured, no assignment, provider error — next to the existing billing server metrics.
Provider failures reuse the classified, sanitized error model; nothing provider-identifying is
metered or logged.

## Security

The public server enforces tenant visibility before delegating, exactly like
`quota_usage_server.go`; cross-tenant reads by tenant roles return `NotFound`. Human grants come
from migration 178 (tenant-admin) and the existing `cloud-provider-admin` wildcard Role; tenant
users get no grant. A managed service account holding the `tenant-admin` Role inherits that
Role's grant, bounded to its own tenant — standard role-model behavior for public reads.
Provider text is sanitized, provider identities are never returned publicly, and no provider
write is attempted.

## Scale

Each read performs one provider lookup and nothing else; with no poller and no cache there is no
background load, and not-configured or no-assignment requests answer without a provider call.
The first bottleneck is the provider read holding a pooled connection, bounded by a 10-second
server deadline. The wallet read runs outside the pricing circuit breaker, so wallet reads
cannot open the breaker that protects pricing.

## Upgrade and Compatibility

Migration 178 is additive — one new service entry in the `tenant-admin` Role — and has no down
script, by repo convention (`*.down.sql` does not exist); rollback to an older image is
unsupported and recovery is a restore. During a rolling upgrade an old pod can meet the new
tenant-admin rule; stored permission rules naming an unknown service now grant nothing instead
of erroring, so old and new pods are both safe, while write-time validation stays strict. The
API is new, with no prior version to skew against.

## Deployment

The read ships inside fulfillment-service with no new configuration: an unconfigured deployment
answers `UNKNOWN` / `NOT_CONFIGURED` without a provider call, and the M360 adapter uses the
existing billing provider configuration. A new `fulfillment-service/cmd/billing-stub` serves the
billingfake scenario over in-cluster HTTPS with a self-signed CA, so a lab or demo deployment
runs the real M360 adapter against deterministic wallet states.

## Implementation

- **New:** `proto/private/.../spend_status_type.proto`, `spend_status_service.proto`;
  `internal/billing/spend_status.go`; `internal/billing/m360/wallet.go`; `cmd/billing-stub`;
  `internal/servers/spend_status_server.go` and `private_spend_status_server.go`; CLI
  `internal/cmd/cli/get/spendstatus/`; migration 178; `it/it_spend_status_test.go`; billingfake
  wallet scenario fields (per-account funding mode, balance, ceiling, percentage, state; funded,
  low, depleted, unknown, plus an unsupported switch).
- **Changed:** `billing_provider_status_type.proto` (capability value);
  `internal/billing/adapter.go` (two methods); `m360/adapter.go`, `billingfake`;
  `register_servers.go`, `start_rest_gateway_cmd.go` (+ its pinned test);
  `internal/billing/README.md`, `docs/guides/admin/metering-and-billing.md`, `docs/API.md`,
  `docs/AUTH.md`, `docs/testing/fulfillment-service.md`.
- **Unchanged:** assignment and account stores and migrations 157–168; metering; provisioning
  paths.
- The M360 adapter maps the wallet collection at `/wallets` relative to the M360 discovery base
  — balance, available and reserved balances, classification — and selects the wallet of the
  tenant's billing account. The vendor-documented shape is not confirmed against a live tenant;
  the mapping is best-effort and marked unverified until the gated contract test runs. The M360
  wallet object carries no ceiling and no provider percentage, so `remaining_percentage` stays
  empty against M360; OSAC derives it only when a ceiling exists.
- The UI slice lands on the billing console branch (OSAC-6887): a per-tenant spend-status
  surface in the admin console Billing section and a tenant-facing balance view, hand-written
  clients against the public REST route. UI proto bindings stay pinned; advancing them is out
  of scope.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Billing not configured | `UNKNOWN` / `NOT_CONFIGURED`, no provider call | Configure a billing provider | Unknown state with reason |
| No active billing assignment | `UNKNOWN` / `NO_ACTIVE_BILLING_ASSIGNMENT` | Assign the tenant a billing account | Unknown state with reason |
| Provider lacks the capability | `UNKNOWN` / `UNSUPPORTED`, never a synthesized value | Provider must implement the capability | Unknown state with reason |
| Provider lookup fails | Classified, sanitized failure; `UNKNOWN` / `PROVIDER_UNAVAILABLE` | Caller may retry; provider recovery clears it | Unknown state with reason |
| Provider reports unknown | `UNKNOWN` / `PROVIDER_REPORTED` | None needed | The provider's unknown answer |
| Caller cannot see the tenant | `NotFound` before delegating | Use an authorized tenant | Same as any other invisible tenant |

### Gotchas

- The M360-shaped stub cannot express postpaid budgets, ceilings or provider percentages on the
  wire — the documented M360 wallet object has no such fields — so a deployed stub shows
  prepaid states only; postpaid and percentage coverage lives in the billingfake suite.
- Offset paging mid-scan can duplicate or skip wallets during provider churn; it fails safe (a
  sanitized unavailability).
- A wrong billing base URL that 404s reads as `UNSUPPORTED` rather than `PROVIDER_UNAVAILABLE`,
  deliberately: M360's absent-endpoint status is undocumented.
- An empty tenant is `InvalidArgument`; unknown tenants and the built-in `shared` and `system`
  tenants are `NotFound`, following the quota-usage rules.

## Validation Strategy

- **Unit:** normalization and derivation — provider values preserved, percentage derived only
  with a ceiling, eligibility from the state, staleness, unknown reasons classified.
- **Integration:** `it/it_spend_status_test.go` drives funded, low, depleted, unknown and
  unsupported reads end to end through both routes, including visibility and scope rejection.
- **Contract:** the M360 wallet mapping runs against a live tenant under the `M360_TEST_*` gate
  and skips when unset; it closes the feature's first open Definition-of-Done item.
- **Docs:** API reference, CLI reference and the billing feature guide ship with the read.

## Alternatives

- **Admin-only private read.** The PRD's tenant stories demand self-read; a private surface would leave tenants blind.
- **Stored, polled balance cache.** It duplicates provider state and adds a staleness contract no consumer needs yet.
- **Pass the provider response through.** It binds every consumer to one provider's wallet shape.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Verify the M360 wallet mapping against a live tenant and measure the provider-side overdraft window | OSAC-8095 | No live tenant yet; the on-prem M360 effort (OSAC-7776) owns producing one. The gated contract test skips until then |
| Red Hat Cost Management wallet adapter | OSAC-4284 | Blocked on COST-8022; the provider-side wallet work is COST-7938 |
| Route the wallet read through a circuit breaker | OSAC-8095 | The 10-second deadline bounds the hold; add a breaker only if tenant polling pressure appears |
| Keyset paging for the wallet scan | OSAC-8095 | Offset paging can duplicate or skip wallets during provider-side churn; it fails safe today |

## Open questions

None.
