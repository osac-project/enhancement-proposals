# Tenant spend status

| Field       | Value                |
|-------------|----------------------|
| Author(s)   | omer-vishlitzky      |
| Jira        | [OSAC-8095](https://redhat.atlassian.net/browse/OSAC-8095) |
| Date        | 2026-12-16           |

## Problem Statement

Tenants are moving from post-payment to pre-payment: they top up a wallet held by
the billing provider and consume against it until the balance runs out. Today
OSAC reads billing accounts and rate cards but has no concept of a monetary
balance, so it cannot answer "does this tenant still have funds": it can show a
price, but not what is left to spend. A depleted prepaid tenant therefore keeps
ordering as if funded, and the cloud provider learns about the empty wallet only
from the billing provider, after tenants are already blocked. The balance itself
belongs outside OSAC — Monetize360 holds it in its Dynamic Consumption Wallet —
so what OSAC lacks is a provider-neutral read path, not a ledger. Without it,
OSAC cannot show a balance, warn on a low one, or say whether a tenant's next
order is allowed.

## In Scope

- One tenant-scoped spend-status read serves a prepaid wallet and a postpaid
  budget; only the funding mode differs, and no second API exists.
- The response carries a scope field. Tenant scope is accepted; project scope is
  rejected with a clear reason, so project-scoped and hybrid funding can be
  added later without changing the response shape.
- The M360 adapter implements the read against the Dynamic Consumption Wallet,
  verified by a contract test against a live M360 tenant under the existing
  `M360_TEST_API_URL` / `M360_TEST_API_KEY` / `M360_TEST_TENANT` gate.
- The deterministic billing fake and a deployable billing stub cover funded,
  low, depleted, unknown and unsupported without a provider, so consumers can be
  tested and demonstrated reproducibly.

## Out of Scope

- A wallet or credit ledger inside OSAC: grants, drawdown, expiry,
  reconciliation and the financial audit ledger stay with the billing provider.
- Wallet write operations: creating a wallet, top-up, adjustment, refund and
  payment capture. Ownership of the top-up experience is unresolved upstream in
  COST-7939.
- Threshold evaluation and low-balance notifications: a separate feature,
  dependent on the Notifications API in OSAC-75.
- Provisioning enforcement: a common gate invoked by provisioning workflows,
  never reimplemented per resource provider.
- Run-time enforcement when a balance is exhausted, including suspending,
  stopping or terminating running resources and any grace period. Until it
  lands, a depleted prepaid tenant keeps consuming unsettled.
- Reservations or holds against a balance: without them, concurrent orders can
  overshoot the available balance. Accepted for now and deliberately named.
- Project-scoped and hybrid funding, where one tenant runs postpaid invoices
  and prepaid wallets side by side. Deferred by Red Hat Cost Management
  (COST-7939 REQ-14); additive later through the scope field.
- Red Hat Cost Management as the serving provider: its wallet work is
  COST-7938, the OSAC-side adapter is OSAC-4284, blocked on COST-8022.
- Soft cap and overage billing: OSAC does not decide whether excess consumption
  is deferred to the next invoice.
- Rating, pricing and invoicing, which stay with the billing provider per
  OSAC-3784.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to see each tenant's remaining balance,
  remaining percentage and funding mode, so that I can tell which tenants are
  close to running out before they are blocked.

  - The read returns funding mode, balance, currency, ceiling, remaining
    percentage, state, a provisioning-eligibility signal, retrieval time and
    staleness. Prepaid wallet and postpaid budget share the one read model,
    distinguished only by funding mode.
  - The M360 adapter implements the read against the Dynamic Consumption
    Wallet.

- As a Cloud Provider Admin, I want every spend status to state when it was
  last retrieved from the provider and how old it is, so that I can judge
  whether a decision based on it is safe.

  - Every answer is a live provider read, so the maximum age of an answer is
    the response time of that read, documented in the billing guide.
  - The overdraft window — the latency from a unit of consumption to the
    balance reflecting it — is defined, measured against the deterministic
    fake, and published to the extent possible without a live provider.

- As a Cloud Provider Admin, I want spend status to say whether each value came
  from the provider or was derived by OSAC, so that I never present a computed
  figure as an authoritative balance.

  - Balance, currency and state are provider values. Remaining percentage is
    provider-reported when the provider sends it and derived from balance and
    ceiling when not, always marked with its source.
  - The provisioning-eligibility signal (`ELIGIBLE`, `NOT_ELIGIBLE`,
    `UNKNOWN`) and staleness are derived by OSAC. Derived values are never
    presented as authoritative balances.

- As a Cloud Provider Admin, I want a tenant whose provider cannot report a
  balance to be reported as unknown rather than as funded, so that a provider
  outage is never mistaken for available credit.

  - The state is one of `FUNDED`, `LOW`, `DEPLETED`, `UNKNOWN`, reported by
    the provider. OSAC never derives `LOW` from an amount; threshold
    evaluation is a separate feature.
  - Unknown is distinct from zero everywhere it is surfaced, and carries a
    reason: billing not configured, no active billing assignment, capability
    unsupported, provider reported unknown, or provider unavailable.

- As a Cloud Provider Admin, I want spend status restricted to callers with
  billing permissions and filtered to their authorized tenants, so that a
  shared billing account never exposes one tenant's balance to another.

  - The read is a public, tenant-scoped API. A Tenant Admin reads only their
    own tenant; platform administrators, including the `cloud-provider-admin`
    realm role, read any tenant through the existing admin rule. No tenant
    role grants access to another tenant's status.
  - Reads are counted by outcome, and provider lookup failures, staleness and
    capability gaps are observable without provider identifiers, credentials
    or raw response bodies.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want OSAC to report whether the
  configured provider supports spend status at all, so that I can tell a
  deployment with no prepaid capability from one whose provider is unreachable.

  - A spend-status capability is reported through the billing provider status.
    A provider lacking it yields an unsupported outcome rather than a failure
    or a synthesized balance.

- As a Cloud Infrastructure Admin, I want provider balance lookups to fail
  without affecting provisioning or metering, so that a billing outage does not
  spread into unrelated services.

### Tenant Admin

- As a Tenant Admin, I want to see my tenant's balance, remaining percentage
  and state, so that I know when to top up before my teams are blocked.

  - `osac get spendstatus` prints tenant, funding mode, balance, remaining
    percentage, state, eligibility and freshness. API reference, CLI reference
    and the billing feature guide ship with the read.
  - A UI slice shows balance, remaining percentage, state, staleness and the
    unknown state, building on the billing console work (OSAC-6887).

- As a Tenant Admin, I want to see the same figure OSAC would use to decide
  whether my next order is allowed, so that what I see matches what happens.

### Tenant User

- Not affected by this feature. Tenant Users meet spend status through later
  features — threshold notifications and provisioning rejection — not through
  this read.

## Assumptions

- The documented M360 Dynamic Consumption Wallet shape (fields, pagination,
  state vocabulary) matches the live service. It is unverified until a live
  tenant is available, so the adapter mapping is best-effort and marked as such
  until the gated contract test runs against one; the on-prem M360 effort
  (OSAC-7776 track) owns producing a live tenant.
- The provider-side component of the overdraft window cannot be measured
  without a live provider. The definition and the OSAC-side measurement land
  first.

## Dependencies

- **Billing integration (OSAC-3784):** provides the billing adapter boundary,
  account discovery and tenant billing assignments that this read builds on.
- **Monetize360:** provides the Dynamic Consumption Wallet read; its wallet
  shape is vendor-documented and unverified until a live tenant exists.
- **Billing console work (OSAC-6887):** the UI slice lands on that work's
  console patterns.
- **Later features that consume this read:** threshold evaluation and
  low-balance notifications (dependent on the Notifications API, OSAC-75),
  provisioning enforcement and run-time enforcement build on the spend-status
  read.
