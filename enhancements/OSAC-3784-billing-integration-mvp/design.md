---
title: osac-billing-integration
authors: amoren@redhat.com, gfarache@redhat.com
creation-date: 2026-10-04
last-updated: 2026-12-23
tracking-link: https://redhat.atlassian.net/browse/OSAC-3784
prd: https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-3784-billing-integration-mvp/prd.md
see-also: https://redhat.atlassian.net/browse/OSAC-3793
replaces: N/A
superseded-by: N/A
---

# OSAC Billing Integration and Catalog Pricing

| Field       | Value |
|-------------|-------|
| Author(s)   | Amit Oren, Gabriel Farache |
| Jira        | [OSAC-3784](https://redhat.atlassian.net/browse/OSAC-3784), [OSAC-3793](https://redhat.atlassian.net/browse/OSAC-3793) |
| PRD         | [OSAC-3784 PRD](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-3784-billing-integration-mvp/prd.md); [OSAC-3793 PRD](https://github.com/osac-project/enhancement-proposals/tree/main/enhancements/OSAC-3793-billing-catalog-pricing-integration/prd.md) |
| Date        | 2026-10-07 |

# 1. Overview

OSAC gets rate cards from its configured billing provider and does not store pricing details. The current implementation exposes private provider-status, account, assignment, catalog-pricing-input, and rate-card admin APIs, starting with Monetize360 (M360). Read-time catalog prices and selected-configuration estimates remain design goals, but are not present in the current private API. Billing for BMaaS remains OSAC-3795 and is out of this design.

# 2. Goals and Non-Goals

## 2.1 Goals

- Keep tenant-facing OSAC APIs and response models independent of M360 and other provider-native schemas.
- Allow a deployment to run without a billing provider while preserving normal catalog and resource fulfillment.
- Enforce a time-versioned 1:1 tenant-to-account association for this milestone (one active assignment per tenant and one active tenant per account). Sharing one account across tenants is out of this design.
- Resolve current account state and pricing/coverage in the backend, with tenant authorization enforced before provider calls.
- Provide Cloud Provider Admins a consolidated inventory of billable catalog dimensions and values, with references to the catalog items that use or offer each value, so provider rate-card completeness can be checked.
- Provide Cloud Provider Admins provider-neutral, currency-aware rate-card rows that the Rates UI can display by service, resource match, rate, and related catalog item.
- Enrich visible VMaaS and CaaS catalog list/get responses with read-time prices for default configurations, component details, account currency, freshness, and a price-may-vary indication.
- Keep catalog browsing available with or without billing. When a provider is configured, apply the coverage-gate table in §4.6: a coverage gap still blocks the gated write; a provider outage does not block launch or resize. Catalog items whose `metadata.tenant` is the reserved `shared` or `system` tenant are not coverage-checked at publish; each tenant's launch is checked against that tenant's linked account.
- Preserve the existing metering delivery path and add `external_billing_account_id` to usage events for CONNECTED tenants. During account pairing, match it against the billing provider's `externalId`, when available. `external_billing_account_id` is not the OSAC tenant id or the provider's native `account_id`.
- Return an estimate in the account currency. Time-based provider rates are per second in this increment; OSAC derives the hourly amount (rate × 3600) and the monthly amount (fixed 730-hour month) from the per-second rate.

## 2.2 Non-Goals

- Create billing accounts, author rate cards, edit provider catalog data, or process payments.
- Show account balances or rated transactions in the first billing UI slice.
- Persist provider catalog prices as OSAC catalog records or create a second M360 pricing client in the catalog server.
- Run several billing providers concurrently in one deployment; a deployment may have billing disabled or configure one provider. Switching provider at a period boundary is **unsupported this milestone**.
- Estimate one-time charges or claim that prospective estimates are provider-rated actual charges.
- Convert provider prices between currencies. If a provider amount's currency differs from the linked account `base_currency`, fail the gate or return `UNAVAILABLE` pricing; do not display that amount as the account currency.
- Apply an additional billing-rounding rule to provider amounts. Preserve decimal values; UI formatting to 2–3 fractional digits is sufficient, and configurable display precision is a nice-to-have.
- Price or gate BMaaS ([OSAC-3795](https://redhat.atlassian.net/browse/OSAC-3795)).
- Declare or gate non-metered add-ons, licenses, or setup fees. Coverage and catalog inventory in this increment are **metered** billable dimensions only.
- Implement OSAC-side billing audit storage or an audit List API. Provider installation and tenant-to-account linking have PRD audit stories; those move with the platform audit feature. This design does not select storage, taxonomy, retention, authorization, or a read surface, and does not specify a billing-specific audit table.
- Share one billing account across tenants (PRD 1:N).
- Resolve a tenant-specific rate override on the billing provider (for example, an M360 contract, which can change an item's rate from the value configured globally on that provider's "all services" page). This version reads only the provider's globally configured rate for the service. The override mechanism itself belongs to the billing provider, not OSAC, in every version; OSAC never authors, stores, or owns such an override. A later version could extend the adapter to resolve the provider's already-existing override instead of the global rate.

## 2.3 Assumptions

- The configured billing provider returns pricing in the agreed currency for the linked account. OSAC uses that currency as the account currency. Currency conversion is a non-goal; a mismatch **fails** rather than being displayed as the account currency.
- Provider price values are preserved as decimal amounts without an additional OSAC rounding step. The UI may display 2–3 digits after the decimal point; making that display precision configurable is a nice-to-have.
- Billing may be unconfigured. This is a supported deployment mode, distinct from a configured provider that is temporarily unavailable. The UI skip signal for disabled billing is `BillingProviderStatuses.Get` → `NOT_CONFIGURED`. An empty `BillingAccounts.List` does not mean billing is disabled.
- M360 is this design's baseline billing provider, and every concept here (accounts, rate resolution, coverage gates, correlation attribution) is meant to generalize to other providers. A different provider may represent the same concept differently — for example, a provider with no separate external-correlation concept would need no `externalId`-equivalent at all. Mapping a provider's native shape onto these OSAC concepts, including whether and how that provider supports writing a correlation value, is that provider's adapter's responsibility, not something OSAC's provider-neutral API or storage encodes.
- The billing provider meters and rates usage per second. The current rate-card adapter reports `second` for every supported row; M360's rate-card response does not supply a unit field, and OSAC performs no unit validation or matching. Configuring per-second rates remains a prerequisite. A provider rate that is not time-based (for example, a flat per-unit or one-time charge) is out of scope for this version; see §2.2.
- A rate-card item's `dimension` is the provider priceable-attribute name; `resource_conditions[].dimension` names a separate match attribute. For pricing and catalog matching, names must exactly match OSAC's catalog dimensions; OSAC does not map them. `CatalogPricingInputs.List` and `ProviderRateCardItems.List` let a Cloud Provider Admin verify the mapping manually.
- The account's billing currency is provider-supplied. M360's account response has no currency field, and `BillingAccounts.List` leaves `base_currency` empty for M360; deriving an account currency from rate-card data is not implemented and remains open under OSAC-6890. OSAC configures no default currency.

# 3. Motivation / Background

OSAC already tracks how much VMaaS and CaaS tenants use. It still cannot bill that usage. It cannot link a tenant to a billing account, show a price, or stop a new offering or launch when a rate is missing. Catalog items have no prices, so tenant users either provision first and find out later, or they look the price up outside OSAC.

The billing system (M360 first) still owns rates. OSAC has to find the accounts, attach each tenant, send usage, and show prices from that system. OSAC's own UI, API, and CLI should not have to speak the billing vendor's language.

Billing can be left off: if no billing system is installed, browsing the catalog and creating resources must keep working.

# 4. Design

## 4.1 Architecture

```mermaid
sequenceDiagram
  participant Client as OSAC clients
  participant FAPI as Fulfillment API
  participant Core as Catalog and resource fulfillment
  participant Billing as Billing handlers
  participant Store as Billing association store
  participant Ctrl as Pricing and coverage service
  participant Adapter as Provider-neutral control/query adapter
  participant M360 as M360 account and pricing adapter

  Client->>FAPI: Catalog read / publish / launch request
  FAPI->>FAPI: Enforce authorization and tenant scope
  alt Billing disabled
    FAPI->>Core: Catalog and resource fulfillment
    Core-->>Client: Response (no provider calls, no pricing)
  else Billing enabled
    FAPI->>Billing: Dispatch to billing handlers
    Billing->>Store: Read tenant's billing_account assignment
    Store-->>Billing: assignment (connection_state, external_billing_account_id)
    Billing->>Ctrl: Resolve price / coverage
    Ctrl->>Adapter: Resolve rate for account + service
    Adapter->>M360: Query the linked account's configured service rate
    Note right of Adapter: A later provider plugs in at this same seam
    M360-->>Adapter: Rate or error
    Adapter-->>Ctrl: Normalized rate or coverage gap
    Ctrl-->>Billing: Price / coverage result (not persisted)
    Billing->>Core: Proceed with resolved price/coverage
    Core-->>Client: Response (priced, gated, or rejected)
  end
```

OSAC clients call the fulfillment API. Fulfillment enforces authorization and tenant scope, then applies the single billing gate in the diagram.

On the no branch, catalog and resource operations continue and make no billing-provider calls. Catalog responses omit pricing.

On the yes branch, billing handlers use the association store and the pricing and coverage service. That service calls the provider-neutral control and query adapter. M360 is the first implementation of that adapter. A later provider plugs in at the same point. Catalog reads and launch coverage use this service. OSAC does not store the resolved prices.

Usage stays on `osac-metering`. The private event publisher stamps each usage event with the tenant's `external_billing_id` token and billing state; metering includes `external_billing_account_id` only while the state is `CONNECTED` and the token is non-empty (§4.2). Metering calls no fulfillment API. During tenant/account pairing, fulfillment matches the account token against the provider account's `externalId`, when available. `external_billing_account_id` is distinct from the provider's native `account_id`; OSAC does not write the tenant id onto the provider account.

### Pricing resolution

This design resolves one rate per billable component: the service rate configured globally on the billing provider for the tenant's linked billing account. The billing provider may separately support overriding that rate for one account (an M360 contract); this version does not resolve that override. The override mechanism is, and remains, the billing provider's own — OSAC does not model, author, or own a tenant-specific override tier itself, this version or any other (§2.2).

1. Ask the provider adapter for the linked account's rate for the service, effective on the requested date.
2. Use the rate the provider returns.
3. If the provider lookup fails or the result is unexpectedly ambiguous, return an error. Do not substitute any other rate for that failure.
4. Resolve rates in the account's currency. A missing **metered** component rate is a coverage gap on tenant-owned publish and on launch/resize. OSAC matches provider-supplied rate rules and may calculate a clearly labeled prospective estimate. The provider rates actual usage.

### Day-one account path

OSAC does not create billing accounts.

1. The Cloud Provider Admin creates the account in the billing provider. When the provider exposes a native correlation field (`externalId` in M360), the admin may set it to the value OSAC will store as `external_billing_account_id`. This value is not the OSAC tenant id or the provider's native account id.
2. Discovery runs only when a Cloud Provider Admin calls `BillingAccounts.List`; there is no background poller. A call refreshes provider accounts only when the last successful discovery is outside its freshness window; concurrent calls and recent failed discoveries can fail fast. When the provider exposes a correlation value (`externalId` in M360), copy it to `billing_account.external_billing_account_id` only when the local value is empty and the provider value is non-empty. Discovery never overwrites or clears a non-empty local value and never generates one.
3. When the Cloud Provider Admin assigns or reassigns a tenant with `TenantBillingAssignments.Create` / `Update`, the billing provider adapter resolves `external_billing_account_id` for the selected account before anything else:
   - If neither OSAC nor the provider has a value, the assignment is `PENDING` with no `external_billing_account_id` stored; the admin sets the provider `externalId` and re-submits `Update`. OSAC does not generate the value.
   - If a value is set only on the provider side, fulfillment adopts it. OSAC never writes a value to the provider.
   - If a value is already set on both sides: equal values proceed as already consistent; differing values fail the request with `FAILED_PRECONDITION/BILLING_CORRELATION_ID_CONFLICT`, and neither side is changed.

   This resolution is generic across billing providers; concrete field names and write support are adapter-specific (§2.3). **M360 note:** the documented M360 account API sets `externalId` at account creation (`POST /accounts`) but documents no operation to set it on an account that already exists. The M360 adapter therefore reports correlation-write unsupported: it writes nothing to M360 and generates no value, and the assignment stays `PENDING` with the stable reason `BILLING_PROVIDER_CORRELATION_WRITE_UNSUPPORTED` and a remediation message (set the account's `externalId` in M360 to the `external_billing_account_id` shown by `BillingAccounts.List`). Re-submitting `Update` for the same tenant and account re-runs resolution and the uniqueness check; the assignment becomes `CONNECTED` only when the provider-side value matches and exactly one account carries it. The response never claims a provider-side write succeeded.

   **Conflict remediation (v1 limit):** when both sides hold different values, the request fails with `BILLING_CORRELATION_ID_CONFLICT` and no OSAC API clears or rotates the stored value in this increment. The remediation is to set the provider-side `externalId` to the OSAC-stored `external_billing_account_id` (shown by `BillingAccounts.List`); adopting a different provider-chosen value is not supported in v1.
4. After resolving `external_billing_account_id`, fulfillment checks for local duplicate values and scans provider accounts, requiring exactly one account to carry that value when the provider exposes a correlation field. Do not mark the assignment `CONNECTED` unless both uniqueness checks succeed. A duplicate present at assignment time fails with `ACCOUNT_AMBIGUOUS`. Current account responses do not expose a duplicate warning, and assignments are not continuously revalidated.
5. Enabling billing does not auto-create an account or assignment per existing tenant.
6. No assignment, or an assignment that is not `CONNECTED` (including `PENDING`), fails gated publish/launch with `BILLING_ACCOUNT_UNAVAILABLE`, not `BILLING_COVERAGE_GAP`.
7. The private event publisher stamps each usage event for that tenant with the tenant's `external_billing_id` token and billing state; metering includes `external_billing_account_id` only while the state is `CONNECTED` (§4.2). Where the provider supports a native correlation field (`externalId` in M360), the token is matched against that field; it is not the provider's native `account_id`.

## 4.2 Data Model / Schema Changes

The following tables describe the logical fulfillment-service data model, not protobuf field layouts or database types.

### `billing_account`

Stores the OSAC-side record for an account discovered from the configured billing provider.

This record is created only when a provider is configured and an account is discovered. No billing-account or tenant-assignment rows are required when billing is disabled.

| Field | Description |
|---|---|
| `id` | OSAC-generated opaque identifier used by APIs and assignments; it is not the provider's account ID. |
| `provider_key` | Identifies the configured billing adapter, such as M360. Provider configuration stays server-side. |
| `provider_account_reference` | Provider-native account ID used for backend calls; it is not returned to ordinary clients. |
| `display_name` | Provider-supplied account label shown in authorized OSAC account views. |
| `base_currency` | Provider-supplied ISO-4217 currency, if present. M360 does not supply it; this field remains empty until the OSAC-6890 fallback is implemented. |
| `external_billing_account_id` | API and database name for OSAC's provider-agnostic attribution id. Resolved at tenant-assignment time (§4.1): adopted from the provider's correlation field when already set there, never generated by OSAC (unset on both sides leaves the assignment `PENDING` until the provider `externalId` is set), or left unchanged with the assignment request rejected when the two sides disagree. Usage events carry it as `external_billing_account_id` only while the tenant is `CONNECTED` (§4.2). It is not the OSAC tenant id, `provider_account_reference`, or the provider's native `account_id`. |
| `state` | Last observed normalized state: `ACTIVE`, `INACTIVE`, or `UNKNOWN`. |
| `state_observation_timestamp` | Time the normalized account state was last read from the provider, so its freshness is visible. |

Provider credentials are not fields in this table; they remain in the configured Secret mechanism. Account metadata is refreshed from the provider. There is no database unique index on `external_billing_account_id`: the provider does not enforce uniqueness and `billing_account` mirrors provider data. Assignment-time validation queries local rows for duplicate values and requires exactly one provider account to carry the value (§4.1). Rate-card values, estimates, and rated transactions are not persisted as OSAC-owned prices.

### `tenant_billing_assignment`

Stores each time-bounded association between an OSAC tenant and a billing account. A new row is created when an association starts; reassignment closes the old row and creates a new one so the history remains auditable.

| Field (proposed name) | Description |
|---|---|
| `assignment_id` | Unique OSAC identifier for this particular assignment record. It distinguishes this link interval from later links for the same tenant and account, and lets audit/reconciliation records refer to the exact assignment. |
| `tenant_id` | OSAC tenant whose usage and billing profile use this assignment. |
| `billing_account_id` | Reference to `billing_account.id` for the account assigned to the tenant during this interval. |
| `effective_from` | Timestamp at which this tenant/account assignment became active. |
| `effective_to` | Timestamp at which this assignment stopped being active. `NULL` means it is the current assignment. |
| `connection_state` | OSAC's normalized state for validating the provider account match. `PENDING` means assignment-time validation is incomplete; `CONNECTED` means the required match was validated. |
| `created_by` | Authenticated OSAC principal that created the assignment. |

The assignment table enforces at most one active assignment per tenant and at most one active tenant per billing account. Close the old assignment and create its replacement in one database transaction. Assignment **history** stays time-versioned and has no foreign key on the tenant, so it survives tenant deletion. A billing account row cannot be deleted while an assignment references it; a database trigger enforces this. Sharing one account across tenants is out of this design.

Do not add an assignment audit-correlation field in this design. Billing audit is not part of this EP: no billing-specific audit table, event taxonomy, retention rule, authorization model, or List API is specified here. Those PRD stories remain with the platform audit feature.

### Tenant attribution token and billing state

The tenant object carries a private spec field, `external_billing_id`, that holds the attribution token for usage events. It is not a public API field.

| `TenantBillingState` | Meaning |
|---|---|
| `UNSPECIFIED` | Unset; never reported. |
| `NOT_ASSIGNED` | Billing is configured and the tenant has no current assignment. |
| `BILLING_NOT_CONFIGURED` | Billing is off and the tenant has no current assignment. |
| `PENDING` | Mirrors the current assignment's `connection_state` `PENDING`. |
| `CONNECTED` | Mirrors the current assignment's `connection_state` `CONNECTED`. |
| `FAILED` | Mirrors the current assignment's failed connection state. |
| `ACCOUNT_INACTIVE` | The current assignment is `CONNECTED` and the linked account is not `ACTIVE`; the token is empty. |

- A current assignment decides the state, even when billing is later turned off. An inactive or unknown account clears the token; while the assignment is `CONNECTED`, the state is then `ACCOUNT_INACTIVE`. The assignment's own connection state is unchanged.
- `external_billing_id` holds the account's `external_billing_account_id` only while the current assignment is `CONNECTED` and the account is `ACTIVE`; otherwise it is empty.
- A manual value is allowed only while the tenant has no current assignment. Linking the tenant replaces it with the account token, or clears it when the account is not `CONNECTED` and `ACTIVE`. With billing off, the admin sets this value by hand on the tenant; no provider value is involved. A manual value must be unique across tenants and billing accounts (A17).
- Fulfillment writes the field in the same transaction as assignment create, update and finalize, and in the same transaction as an account refresh that changes a linked account. It writes only when the value changes.
- The private event publisher stamps usage events with the tenant's `external_billing_id` and billing state. Metering includes `external_billing_account_id` only when the token is non-empty and the state is `CONNECTED` or `BILLING_NOT_CONFIGURED` (billing off, manual token). Other states omit it. Events already emitted keep their value.
- Any assignment change, including one that leaves the token unchanged (for example `PENDING` to `CONNECTED` on an `INACTIVE` account, where the token stays empty), produces a tenant event through the publisher so metering stores the new state.

### API schema boundary

Fulfillment-service protos define the API contract; REST is generated through CleanAPI. §4.3 and [openapi.yaml](openapi.yaml) describe the implemented private admin methods under `/api/private/v1`. Tenant assignments and billing accounts use OSAC `Metadata`/`Spec`/`Status` objects; catalog inputs and rate-card rows are flat read models. Proto and JSON field names use `snake_case`; enums use a type-prefixed `*_UNSPECIFIED = 0` value. Validation is method-specific: provider currency filters are optional and passed through, while M360 account `base_currency` may be empty. In the API, the assignment tenant is `metadata.tenant`; its account reference is `spec.billing_account`. Provider-native account references are present only on the private API. The current private API has no `PriceEstimates` RPC or catalog-item `pricing` field; those remain proposed behavior below, not current wire contracts. There is no billing audit schema in this contract.

During assignment creation or reassignment, the billing provider adapter first resolves `external_billing_account_id` for the selected account as described in §4.1 (stay `PENDING` when absent on both sides, adopt the single present value, or fail on conflict). Fulfillment checks local rows for duplicate values and proceeds only if exactly one provider account carries the resolved value, when the provider exposes one. Do not mark the assignment `CONNECTED` unless both uniqueness checks succeed. Resolution and both uniqueness checks run during assignment only; OSAC does not continuously recheck the provider-side value afterward. The Cloud Provider Admin is responsible for revalidating uniqueness and the provider-side value before changing the assignment. Only Cloud Provider Admins may create or replace assignments; `metadata.tenant` identifies the tenant in the API (`tenant_id` in the data model) and is not an authorization credential. Reassignment closes the old effective interval and creates the new one at the operation's effective time. Immediate revocation of normal tenant access on tenant deletion is not implemented in this increment and remains open under OSAC-8145. Assignment history has no tenant foreign key and survives tenant deletion. Suspension does not change the account association or provider account state. The private event publisher stamps usage events from the tenant's `external_billing_id` token and billing state (§4.2); metering makes no fulfillment call. A later reassignment does not rewrite values on events already emitted. The account association comes from assignment-time matching, not from re-resolving the event's `tenant_id`.

## 4.3 API Changes

Fulfillment-service protos define the API contract. CleanAPI generates the private REST routes from proto annotations; the admin API is under `/api/private/v1`, not the public `/api/fulfillment/v1` route. Implemented services return provider-neutral data. Billing accounts and tenant assignments are OSAC objects; catalog inputs and rate-card rows are flat read models. Assignment reconciliation also has a private controller-only `Signal` RPC. Billing methods are authorized for Cloud Provider Admins and OSAC admin/controller service accounts; tenant roles do not get billing-admin access. No public billing methods are exposed.

The JSON contract for implemented methods is in [openapi.yaml](openapi.yaml). Examples use protobuf enum names. `Get`, `Create`, and `Update` return the object itself. List RPCs carry `size`, `total`, and `items`; REST protobuf JSON omits default-valued fields, so clients treat missing zero counts as 0 and missing repeated fields as empty. `BillingAccounts` and assignment lists treat `limit=0` as the default page size; catalog-input and rate-card lists treat it as count-only. CLI list completeness beyond the first 100 entries is an open item tracked by OSAC-8148.

**Implemented private admin API:** `BillingProviderStatuses.Get`, `BillingAccounts.List`, `TenantBillingAssignments.List` / `Get` / `Create` / `Update`, `CatalogPricingInputs.List`, and `ProviderRateCardItems.List`. Read-time pricing on catalog `List`/`Get` and `PriceEstimates.Create` remain proposed design behavior; neither the current private protos nor server registrations expose them.


| Service and method | Caller | Contract |
|---|---|---|
| `BillingProviderStatuses.Get` | Cloud Provider Admin | Report `NOT_CONFIGURED` or normalized **account-API** health and supported capabilities. Available when billing is disabled. This is the UI skip signal for “billing off.” It is not usage-pipeline health. `usage_delivery_state` stays `UNKNOWN` in this design. Delivery health is observed through metering lag/DLQ Prometheus metrics, not this API. |
| `BillingAccounts.List` | Cloud Provider Admin | List discovered account objects with opaque OSAC IDs, `metadata`, empty `spec`, and provider observations under `status` (including optional `external_billing_account_id`). M360 supplies no `base_currency`; do not infer one. The private response also includes provider-native references. An empty list means no discovered accounts; it does **not** mean billing is disabled. |
| `TenantBillingAssignments.List`, `Get`, `Create`, `Update` | Cloud Provider Admin | Read or change a tenant's time-versioned account assignment. Enforce the current 1:1 rule. On `Create` or `Update`, resolve `external_billing_account_id` (adopt, leave `PENDING` when unset on both sides, or fail on conflict) and validate a unique provider-side match, as described in §4.1 and §4.2. |
| `CatalogPricingInputs.List` | Cloud Provider Admin | List **metered** billable dimensions and all default or selectable values in draft and published catalog items, with the items that use or offer each value. Available when billing is disabled. Non-metered components are deferred. |
| `ProviderRateCardItems.List` | Cloud Provider Admin | Return supported provider rate rows across provider services/currencies, with optional exact `service` and `currency_code` filters. `service` is the provider's service name, not an OSAC-mapped enum; clients derive available currencies from returned rows. `dimension` identifies the priced attribute, separately from `resource_conditions`. The API returns global rates; `tenant_id`, when set, validates the tenant's connected active account but does not select an account-specific rate. |
| Catalog `List` / `Get` pricing and `PriceEstimates.Create` | — | Not present in the current private proto/server surface. Their behavior below remains proposed design, not a current API contract. |

The private API also defines `BillingAccounts.Get`, `Create`, `Update`, and `Delete`, and `TenantBillingAssignments.Delete`, so generic CLI commands work. These methods are not part of the method surface in this design; they return `Unimplemented`.

### Request and response formats

The request and response schemas, field descriptions, enum meanings, and shared list parameters are defined in [openapi.yaml](openapi.yaml). The examples below illustrate representative requests and responses.

#### `BillingProviderStatuses.Get`

`GET /api/private/v1/billing/provider_status`. No request body. The response is the status object.

```json
{
  "state": "BILLING_PROVIDER_STATE_AVAILABLE",
  "provider_key": "m360",
  "supported_capabilities": [
    "BILLING_PROVIDER_CAPABILITY_PRICING"
  ],
  "last_successful_check": "2026-10-21T09:00:00Z",
  "usage_delivery_state": "BILLING_USAGE_DELIVERY_STATE_UNKNOWN"
}
```

#### `BillingAccounts.List`

`GET /api/private/v1/billing/accounts`, with the shared list query parameters. Each account uses the `id` / `metadata` / `spec` / `status` object shape; the private status contains `provider_account_reference` and, when present, `provider_external_id`.

```json
{
  "size": 1,
  "total": 1,
  "items": [
    {
      "id": "ba-1",
      "metadata": { "name": "ba-f60ea224274098f8ceebc594e67305aa6358cea6fff07b077e097719dfe0", "tenant": "system" },
      "spec": {},
      "status": {
        "provider_key": "m360",
        "display_name": "Acme production",
        "state": "BILLING_ACCOUNT_STATE_ACTIVE",
        "state_observation_timestamp": "2026-10-21T09:00:00Z",
        "external_billing_account_id": "acct-corr-1001",
        "provider_account_reference": "native-account-1",
        "provider_external_id": "acct-corr-1001"
      }
    }
  ]
}
```

An empty `items` list means no accounts were discovered. It does not mean billing is disabled. Billing off is `BILLING_PROVIDER_STATE_NOT_CONFIGURED`.

#### `TenantBillingAssignments`

`List` is `GET /api/private/v1/billing/tenant_billing_assignments` with the shared list query parameters. `Get` is `GET /api/private/v1/billing/tenant_billing_assignments/{id}`. `Create` is `POST` to the collection. `Update` is `PATCH /api/private/v1/billing/tenant_billing_assignments/{id}`.

Create requires `metadata.name`, `metadata.tenant`, and `spec.billing_account` (a reference with `id`, `name`, or both); there is no `spec.tenant` or scalar `billing_account_id`. Update identifies the assignment by path `id` and accepts an optional `update_mask` query field; the supported masks are `spec.billing_account`, `spec.billing_account.id`, or `spec.billing_account.name`. An empty mask is a no-op, and Update does not require the caller to resend metadata. The server sets `id` and `status`; replacing the account closes the previous interval and returns the new one.

```json
{
  "id": "asg-1",
  "metadata": { "name": "tenant-a-account", "tenant": "tenant-a" },
  "spec": {
    "billing_account": { "id": "ba-1", "name": "ba-f60ea224274098f8ceebc594e67305aa6358cea6fff07b077e097719dfe0" }
  },
  "status": {
    "connection_state": "TENANT_BILLING_ASSIGNMENT_CONNECTION_STATE_CONNECTED",
    "effective_from_timestamp": "2026-10-21T09:00:00Z"
  }
}
```

If `external_billing_account_id` is already set to different values on the OSAC and provider sides, `Create`/`Update` fails with `FAILED_PRECONDITION/BILLING_CORRELATION_ID_CONFLICT` and neither side is changed; see §4.1.

#### `CatalogPricingInputs.List`

`GET /api/private/v1/billing/catalog_pricing_inputs`, with the shared list query parameters. This is an OSAC inventory of metered catalog values, not a price and not a second catalog. It is available when billing is off. Non-metered add-ons, licenses, and setup fees are not in this list.

```json
{
  "size": 1,
  "total": 1,
  "items": [
    {
      "service": "compute_instance",
      "dimension": "instance_type",
      "value": "small",
      "accepts_any_value": true,
      "catalog_items": [
        { "id": "item-1", "name": "vm-fedora-small", "title": "Small Fedora VM", "published": true }
      ]
    }
  ]
}
```

#### `ProviderRateCardItems.List`

`GET /api/private/v1/billing/provider_rate_card_items`.

This response is the Cloud Provider Admin Rates UI payload. It is not a catalog-card price. The UI displays the returned rules; it does not match or sum them. Catalog `List`/`Get` pricing and `PriceEstimates` remain proposed features and are not current private API methods.

`service` is the exact provider service name, including services OSAC does not map. OSAC has catalog inventory only for `compute_instance` and `cluster`; rows for other provider services remain in the response with empty `catalog_item_matches` (the UI can show “Not in catalog”). The CaaS metering `resource_type` `cluster_order` is not the provider service name.

VMaaS is billed on `instance_type`. Image and boot disk appear in `resource_conditions` only when the provider rule matches on them. `catalog_item_matches` may list `vm-fedora-small` without repeating the instance type in another field.

`dimension` is the provider attribute being priced; `resource_conditions` are separate rule restrictions. For example, the priced dimension can be `ComputeRate` while a condition is `InstanceType = large-gpu`. Catalog matches are determined by the conditions and can be empty. The returned `unit` is `second` by OSAC convention, not a unit read from M360.

```json
{
  "size": 1,
  "total": 1,
  "items": [
    {
      "service": "compute_instance",
      "currency_code": "USD",
      "dimension": "ComputeRate",
      "resource_conditions": [
        {
          "dimension": "InstanceType",
          "operator": "BILLING_RATE_MATCH_OPERATOR_EQUALS",
          "value": "large-gpu"
        }
      ],
      "rate": { "amount": "0.00125", "unit": "second" }
    }
  ]
}
```

The adapter lists every provider service and current rate-card currency. M360 services are read through paged `GET /services`; current cards across currencies use `GET /services/{id}/rate-cards`. When both `service` and `currency_code` are set, M360 uses `GET /services/{id}/rate-cards/{currency}`; otherwise the all-currency route is used and currencies are filtered from its rows. There is no currency-list RPC: clients derive distinct currencies from returned `currency_code` values. The provider's service name is preserved as `service`; no OSAC service mapping is applied.

This example has no catalog matches; REST protobuf JSON omits the empty `catalog_item_matches` field, and the Rates UI displays “Not in catalog.”

Only supported rows are returned. Unsupported price methods/shapes, unparseable rates, unknown priceable-attribute IDs, and empty EQUALS values are omitted and counted by reason; they do not become returned unavailable rows. Provider request failures still fail the List call.

#### Proposed `PriceEstimates.Create` (not implemented in the current private API)

The proposed request carries `configuration` and, for an admin preview, `tenant_id`. The configuration carries exactly one selected resource spec — `compute_instance` or `cluster` in this increment; `bare_metal_instance` is reserved for OSAC-3795 and rejected as unsupported. The response is a prospective recurring estimate in the account currency. It is not a provider charge. The proposed call fails with `FAILED_PRECONDITION` when any component is missing or stale, so a successful body uses `PRICE_ESTIMATE_STATUS_CURRENT` only. This is not a current RPC or REST route.

```json
{
  "currency_code": "USD",
  "components": [
    {
      "service": "compute_instance",
      "description": "large",
      "rate_amount": "0.0025",
      "rate_unit": "second",
      "hourly_amount": "9.00",
      "monthly_amount": "6570.00"
    }
  ],
  "hourly_amount": "9.00",
  "monthly_amount": "6570.00",
  "status": "PRICE_ESTIMATE_STATUS_CURRENT"
}
```

#### Proposed catalog `List` and `Get` pricing (not implemented in the current private API)

This proposed extension adds an output-only `pricing` object to VMaaS and CaaS catalog `List` and `Get` responses when billing is configured. Current catalog item protos do not contain that field, and this proposed shape is not in [openapi.yaml](openapi.yaml). It prices the item's default configuration: locked field values, otherwise the editable `default_value`. Each `components[]` row carries the provider amount and the OSAC-conventional `second` unit (§2.3); catalog `List`/`Get` does not add an hourly/monthly rollup. It is not a price for every editable choice; a selected configuration uses the proposed `PriceEstimates` API.

The example is that object on one catalog item. `status` is stale, so the amount is only for browsing and `as_of` is omitted.

```json
{
  "pricing": {
    "status": "CATALOG_PRICING_STATUS_STALE",
    "currency_code": "USD",
    "components": [
      {
        "id": "compute_instance.instance_type.small",
        "attribute": "instance_type",
        "amount": "0.00125",
        "unit": "second",
        "description": "small"
      }
    ],
    "price_may_vary": false
  }
}
```

M360 has no observation timestamp to copy. Each rate the provider returns is valid for the lifetime of the pricing cache, so catalog pricing does not expose provider effective dates.

Billing is optional per deployment. `BillingProviderStatuses.Get` reports `NOT_CONFIGURED`; provider-dependent methods return `FAILED_PRECONDITION/BILLING_NOT_CONFIGURED`. The OSAC-only catalog inventory remains available. Existing catalog methods return catalog data without pricing, and billing-specific publish/launch gates are skipped. Core authorization, catalog validation, and resource checks still apply.

Provider pricing capabilities are reported explicitly. Do not imply that unsupported pricing returns an empty successful result. This increment has no billing audit read surface.

## 4.4 Scalability and Performance

When billing is disabled, make no provider calls. Account, status, and pricing reads use provider timeouts and retries; an open **pricing** circuit returns promptly for catalog browse. For catalog lists, use bounded parallel price lookups and a list-level timeout. Each lookup inherits the remaining time. If the timeout expires, return the catalog items: unfinished current prices are `UNAVAILABLE` without an amount, or use a retained amount only with `STALE` status. A billing-gated single-item publish or launch has its own timeout and requires a fresh provider check. Launch wrappers treat classified provider unavailability as allow; they do not treat `STALE` cache as coverage.

The catalog-pricing cache described here is proposed and is not in the current private API. Cache successful catalog prices in memory for this version. The retention period is configuration. A later version can move the same key to Redis or another storage-backed cache. The cache key includes provider, billing account, catalog item id, a hash of the default configuration, and currency. A global item priced for one tenant must not be served to another. If refresh fails after the cache expires, show the retained amount as `STALE`; it remains useful for browsing but cannot pass a billing gate.

Keep the agreed provider retry policy (up to three retries) and **separate** OPEN-state circuit breakers for (1) pricing/coverage and (2) usage submission. Suggested initial pricing-breaker thresholds remain advisory: five failed pricing requests within 30 seconds, open for 30 seconds, then allow one probe. Tune concurrency and provider rate limits during implementation.

Provider usage submission remains on the existing Kafka path. The usage event gains `external_billing_account_id`, included only while the token is non-empty and the tenant's billing state is `CONNECTED` or `BILLING_NOT_CONFIGURED` (billing off, manual token). The private event publisher stamps it from the tenant's `external_billing_id` token and billing state (§4.2); metering calls no fulfillment API, and no private active-assignment read is used (§5). Implementation remains open under OSAC-6888; the intended usage-event behavior is not withdrawn. Assignment validation matches `external_billing_account_id` against provider account `externalId` when available; it is not the provider's native `account_id`. Do not add tenant, account, or `external_billing_account_id` as metric labels.

## 4.5 Security Considerations

Provider calls stay server-side. Store credentials in the existing Secret mechanism; never return credentials, provider-native account references, or rate-card identifiers to tenant-facing clients. Redact provider response bodies, bearer tokens, and native account IDs from logs, metrics, traces, and API errors unconditionally. Use stable reason codes and request IDs for diagnostics. Those request IDs are not the billing `external_billing_account_id`. The shared client must never log raw bodies.

Billing methods are private. Human callers require the Cloud Provider Admin binding; OSAC admin and controller service accounts are also authorized. Tenant roles and the ordinary `admins` group are not sufficient. Assignment reads and writes remain bounded by the caller's trusted tenant scope, and tenant-context rate-card requests validate that scope before provider calls. Validate identifiers and selected values at the owning API boundary; provider currency filters are optional and are not ISO-validated. Preserve provider amounts as decimal values and do not execute arbitrary provider formula text.

## 4.6 Failure Handling and Recovery

The following coverage and outage policy is the design for publish/launch gates and proposed catalog pricing; the current private admin API exposes no estimate or catalog-price operation.

| Situation | Resource create / billable update | Tenant-owned catalog publish (`metadata.tenant` is a customer tenant) | Catalog item in reserved `shared` or `system` tenant |
|---|---|---|---|
| Billing not configured | Skip gate | Skip gate | Skip gate |
| No connected assignment, or `PENDING` | Fail `BILLING_ACCOUNT_UNAVAILABLE` | Fail if published | Skip |
| Fresh rates, coverage gap or ambiguous | Fail `BILLING_COVERAGE_GAP` / `BILLING_RATE_AMBIGUOUS` | Fail same | Skip |
| Provider timeout, 5xx, open **pricing** circuit (`BILLING_COVERAGE_UNAVAILABLE`) | **Allow**, log warning. Do not treat `STALE` as coverage | Fail closed | Skip |
| Rates current and complete | Allow | Allow | Skip |

Do not check the configured service rate card in order to publish a shared or system catalog item. Those reserved tenants are not billing accounts.

- **Billing is not configured:** status returns `NOT_CONFIGURED`; provider-dependent operations return `FAILED_PRECONDITION/BILLING_NOT_CONFIGURED`. Catalog reads omit pricing, and billing-specific publish/launch checks are skipped. Normal OSAC checks remain in force.
- **Provider is unavailable or a catalog timeout expires:** return catalog data. A cached amount may be shown with `status=STALE`; otherwise return `status=UNAVAILABLE` with no amount. Apply the table above for publish vs launch.
- **Rate coverage is missing:** return `BILLING_COVERAGE_GAP`; never turn a missing rate into zero. A rate-lookup failure or an unexpectedly ambiguous provider result is an error, never silently treated as zero or substituted with another rate.
- **Account is inactive or unknown:** reject a new assignment. For an existing assignment, show the state and block new billing-gated publication/launch. Do not suspend or stop existing resources. The tenant's `external_billing_id` is cleared, the assignment state is unchanged, and usage is still emitted without `external_billing_account_id`. If billing is still configured, **keep submitting usage** for those resources. Rates are not required to emit. M360 rating after deactivation is undocumented; provider rejection handling stays the current metering adapter retry/DLQ policy. This design does not specify park-and-replay for an inactive-account 4xx.
- **`external_billing_account_id` is unset on one or both sides:** during assignment (`Create` or `Update`), no value is generated when neither OSAC nor the provider has one (the assignment stays `PENDING` until the admin sets the provider `externalId`), or a provider value already present is adopted, before the uniqueness check runs. Where the adapter cannot write the provider's correlation field (M360), the OSAC-side value is still stored and the assignment stays `PENDING` with `BILLING_PROVIDER_CORRELATION_WRITE_UNSUPPORTED` until the provider-side value matches and `Update` is re-submitted; see §4.1.
- **`external_billing_account_id` disagrees between OSAC and the provider:** reject the assignment request with `FAILED_PRECONDITION/BILLING_CORRELATION_ID_CONFLICT` and change neither side. Equal values on both sides are not a conflict. No OSAC API clears or rotates the stored value in this increment; the remediation is to set the provider-side value to the OSAC-stored `external_billing_account_id` (§4.1).
- **Account match is missing or ambiguous:** after resolving `external_billing_account_id`, list provider accounts and require exactly one account whose correlation field matches, when the provider exposes one. Do not mark an assignment connected when the match is not unique. Perform this check only during assignment. The Cloud Provider Admin is responsible for revalidating uniqueness before changing an assignment or the provider-side value; OSAC does not continuously check uniqueness. An unvalidated `PENDING` assignment blocks launch with `BILLING_ACCOUNT_UNAVAILABLE`.
- **Provider operation is unsupported:** report the capability in provider status and return `UNIMPLEMENTED/PROVIDER_CAPABILITY_UNSUPPORTED`, not empty data or simulated success.
- **Unauthorized tenant preview or hidden catalog item:** reject before calling the provider and disclose neither the item nor its price.
- **Usage submission:** if billing is configured, **keep submitting usage**. Rates are not required to emit. Deactivating an M360 account does not stop emission; see the inactive-account bullet.
- **Usage arrives after reassignment:** an emitted event keeps the `external_billing_account_id` it was produced with. Assignment validation matches that value to account `externalId` when available; it does not use `tenant_id` as the account key. OSAC assignment history does not rewrite events already sent.
- **Provider switch is unsupported this milestone.** One provider URL and Secret. Changing configuration away from M360 is a new config, not a period-boundary migrate. There is no dual-adapter window and no replay into a second provider. In-flight Kafka/DLQ is not drained by this design.

## 4.7 RBAC / Tenancy

| Service and methods | OSAC persona | Scope enforced by application |
|---|---|---|
| `BillingProviderStatuses.Get` | Cloud Provider Admin | Deployment-wide status only. |
| `BillingAccounts.List`; `TenantBillingAssignments.List`, `Get`, `Create`, `Update` | Cloud Provider Admin | Provider-global account list; assignments limited to tenants the admin may manage. |
| `CatalogPricingInputs.List`; `ProviderRateCardItems.List` | Cloud Provider Admin | Deployment catalog/provider data. |
| Proposed `PriceEstimates.Create` | — | Not a current private API method; if implemented, tenant-context estimates require an authorized target tenant. |
| Proposed catalog `List` / `Get` pricing | Tenant Admin; Tenant User; Cloud Provider Admin preview | Not present in current catalog protos. If implemented, tenant callers see only visible catalog items and pricing for their own accounts. |

Cloud Infrastructure Admin installs provider credentials through installer configuration; this is not a separate billing persona or API. Provider switch is unsupported this milestone. Human billing API callers need the Cloud Provider Admin binding; OSAC admin/controller service accounts are also authorized. Application code enforces the trusted tenant scope for assignments and tenant-context rate-card requests.

`billing_account` is provider-global and has no tenant-isolation annotation. Tenant assignments are keyed by `tenant_id` in the data model and `metadata.tenant` in the API; tenant and owner-reference annotations apply only to tenant-owned assignment objects. Enforce at most one active account per tenant and one active tenant per account for this version. Historical assignments are visible only to Cloud Provider Admins. Immediate revocation of normal tenant access on tenant deletion is not implemented in this increment and remains open under OSAC-8145; assignment history survives deletion. Suspension does not deactivate the provider account.

Tenant callers have no `TenantBillingAssignments.List` or `Get` path. The current private API exposes neither prospective estimates nor catalog-item pricing.

`shared` and `system` are OSAC reserved tenants for platform catalog (visible to everyone, or internal-only). They are not billing accounts and have no `external_billing_account_id`.

## 4.8 Extensibility / Future-Proofing

OSAC-facing services use opaque IDs, normalized state, currency and rate units, and provider-neutral price rows. Provider-specific account and rate-card formats stay behind adapters. Each provider adapter maps OSAC billable components to that provider's query shape and preserves provider-supplied amounts.

Fulfillment and metering may share one M360 HTTP helper module and the same Secret reference, URL, and version. They remain separate processes with **separate circuit breakers**, so a pricing failure cannot open the breaker on usage submission. Fulfillment must not import the metering adapters package. Fulfillment owns billing APIs, authorization, assignments, and provider response mapping. Metering owns Kafka, usage-event translation, retries, and submission. The shared client must not log raw bodies (the current metering adapter putting response bytes into errors is a required fix when that helper is shared).

The time-versioned assignment model records history under a 1:1 active constraint. 1:N account sharing is out of this design. When a provider exposes a native correlation field, assignment-time resolution (adopt or fail on conflict; §4.1) establishes `external_billing_account_id`, and assignment validation matches it against that field; the Cloud Provider Admin preserves uniqueness and the provider-side value between assignment changes. Public/tenant clients do not see native provider fields; the private account admin API includes `provider_account_reference` and `provider_external_id`, while rate-card rows omit provider IDs and raw payloads.

# 5. Interface Changes

Private billing methods are defined in fulfillment-service protos; no public billing methods are exposed. This design proposes catalog pricing on VMaaS and CaaS `List`/`Get`, but current catalog protos have no pricing field; selected-configuration estimates are also not a current RPC (A22). The design calls for account-assignment persistence, optional provider configuration, the private tenant `external_billing_id` field and billing state that the private event publisher uses to stamp `external_billing_account_id` on usage events, and no fulfillment read for metering; implementation remains open under OSAC-6888. It does not persist provider-owned financial data. The current API and method summary is in §4.3, and [openapi.yaml](openapi.yaml) documents only implemented private methods.

| Interface change | User-story basis |
|---|---|
| Discover accounts and link a tenant through `BillingAccounts` and `TenantBillingAssignments` | Cloud Provider Admin: “I want each tenant associated with a billing account … so that charges land on the correct invoice.” Cloud Infrastructure Admin: “I want to install the billing provider connection as part of the OSAC installation.” |
| Check OSAC billable values and provider rate coverage with `CatalogPricingInputs` and `ProviderRateCardItems` | Cloud Provider Admin: “I want OSAC to prevent a resource type from being offered for provisioning until every one of its billable components has a rate in the billing system … and to alert me to any component lacking a rate.” This increment covers **metered** components. Non-metered add-ons/licenses/setup fees are deferred. |
| Enrich VMaaS and CaaS catalog reads and provide tenant-contextual previews | OSAC-3793 Tenant Admin / Tenant User: “I want to see the price of a VMaaS or CaaS catalog item available to my context before provisioning.” BMaaS catalog pricing is out of this design (OSAC-3795). |
| Provide a selected-configuration prospective estimate | OSAC-3784 Tenant User: “I want to view the estimated cost of the resources I have deployed.” The prospective configuration estimate is an additional agreed design capability; it describes a selected configuration, not deployed resource usage. |
| Publish the tenant's private `external_billing_id` token and `TenantBillingState` through the private event publisher, so metering stamps usage events without calling any fulfillment API (no private active-assignment read) | Metering service: “I want each usage event to carry the `external_billing_account_id` of the tenant's connected assignment, without reading billing tables or a public API.” |

The provider-status read remains available when billing is disabled. Provider-dependent billing calls return `BILLING_NOT_CONFIGURED`; core catalog and fulfillment methods continue to work without pricing or billing gates. The catalog inventory is OSAC-only and remains available. Billing audit is out of this EP (see §2.2); PRD audit stories are not closed here.

# Drawbacks

- **Provider abstraction adds maintenance.** Normalized account, price, and charge contracts require adapters for each supported provider.
- **Provider latency affects catalog pricing and billing gates.** A list timeout preserves catalog browsing but may leave some prices unavailable. Launch continues on a classified outage; a coverage gap still blocks.
- **A stale amount can be mistaken for a current price.** The API marks it `STALE`, and it cannot pass a billing gate.
- **Prospective estimates can differ from actual charges.** Usage, non-recurring charges, and provider processing affect the final amount; the provider remains authoritative.
- **Reassignment does not rewrite events already produced.** Those events keep the `external_billing_account_id` they carried. Assignment validation matches that value to account `externalId` when available; `tenant_id` is not the account key.
- **1:1 for this milestone.** Sharing one billing account across tenants is out of this design.
- **A provider-side per-tenant override is invisible to OSAC.** OSAC reads and displays the provider's globally configured service rate; it does not resolve the provider's own override mechanism (§4.1). In M360, a per-account contract can override the "all services" rate when configured, and it is M360, not OSAC, that rates actual usage against whichever applies. If a deployment configures such an override, OSAC's gate/preview price can diverge from what the provider actually bills, until (and unless) a later version extends the adapter to resolve the provider's override too.
- **`external_billing_account_id` resolution depends on provider write support.** Where the billing provider has no documented way to set its native correlation field on an existing account (the case for M360 today), OSAC does not generate `external_billing_account_id`, and the assignment stays `PENDING` with `BILLING_PROVIDER_CORRELATION_WRITE_UNSUPPORTED` until the admin sets the matching provider-side value and re-submits `Update`; see §4.1. A conflicting provider-side value fails every `Update` with `BILLING_CORRELATION_ID_CONFLICT`, and no OSAC API clears or rotates the stored value in this increment — the admin aligns the provider value to the OSAC-stored one.
- **Rate-card-to-catalog-dimension mapping is by name, not validated by OSAC.** A rate rule's dimension name must match the catalog item's billable dimension name; a mismatch is a silent coverage gap rather than a reported mapping error. `CatalogPricingInputs.List` and `ProviderRateCardItems.List` exist for a human to check this.

# 6. Alternatives Considered

- **Expose M360 routes and fields directly to OSAC clients.** This would bind the API to M360 and prevent adding Red Hat Cost Management or another provider behind the same facade.
- **Resolve the provider's tenant-specific override (contract) tier before falling back to its globally configured rate.** Rejected for this version. It adds a two-tier resolution path (and the failure/ambiguity handling that comes with it) for resolving a capability the provider already owns (§2.2); OSAC instead reads the provider's globally configured rate for the linked account.
- **Require a provider quote API and omit estimates otherwise.** M360 has no documented quote API. The design instead matches documented provider rate rules and presents a prospective estimate; it does not interpret arbitrary formula text or claim to calculate actual charges.
- **Allow publish or launch with unresolved coverage.** A coverage gap still blocks. A provider outage does not block launch; tenant-owned publish on outage remains fail-closed because a new offer cannot be confirmed covered.
- **Publish shared catalog against the configured service rate card.** Rejected. `shared` / `system` are not billing accounts.
- **Write the OSAC tenant id onto the provider account's `externalId` and let the provider map `tenant_id` at rating time.** Rejected. Usage events carry OSAC `external_billing_account_id`, which is distinct from `tenant_id` and is matched to `externalId` when supported. Fulfillment validates externalId uniqueness during assignment; the Cloud Provider Admin revalidates before changing the assignment or provider-side value.
- **Add a separate pricing endpoint for each catalog item.** Existing catalog `List` and `Get` methods carry optional pricing, using bounded provider requests and a timeout.
- **Persist catalog prices in OSAC.** Prices remain provider-owned. A short-lived cache supports browsing and clearly labels old values as `STALE`.
- **Dual adapters across a provider-switch boundary.** Rejected for this milestone. One URL, one Secret, switch unsupported.
- **Treat an empty account list as billing disabled.** Rejected. Disabled billing is `NOT_CONFIGURED` on provider status.

# 7. Observability and Monitoring

Expose normalized provider status and the last successful **account-API** health check to Cloud Provider Admins. Treat `NOT_CONFIGURED` as an expected state. Do not set this RPC to `DEGRADED` because usage delivery is stuck; fulfillment has no metering lag signal in this design. Track provider request latency and failures, rate-resolution outcomes, catalog-pricing states, and assignment-time account-match validation failures on fulfillment. Usage-delivery lag and DLQ depth stay on the metering adapter. Metrics may use provider and operation labels, but not tenant, account, resource, or project identifiers. Logs, traces, and API errors contain stable reason codes and request IDs only. Those request IDs are not the billing `external_billing_account_id`. Redact provider payloads, credentials, financial lines, native account IDs, and `external_billing_account_id` unconditionally.

# 8. Impact and Compatibility

The design adds private fulfillment billing methods, account-assignment persistence, and provider configuration. The current implemented private methods are listed in §4.3; catalog-item pricing and selected-configuration estimates remain proposed and are not current API fields or RPCs. Human billing API access uses the Cloud Provider Admin binding, with OSAC admin/controller service-account access. BMaaS pricing and gates are out of this design (OSAC-3795). Deployments without a provider keep existing catalog and fulfillment behavior; no billing credentials or provider calls are needed. OSAC does not persist provider-owned financial data.

The usage event gains `external_billing_account_id`, included only while the token is non-empty and the tenant is `CONNECTED`, or billing is off with a manual token (§4.2). During assignment, fulfillment matches it against the provider account's `externalId`, when available, and verifies uniqueness. The Cloud Provider Admin must revalidate uniqueness before changing an assignment or provider-side `externalId`; OSAC does not monitor uniqueness continuously. Events already produced keep the `external_billing_account_id` they carried. Existing assignments preserve OSAC history, and pre-activation usage is not billed retroactively. Billing audit storage and reads are out of this EP.

# Graduation Criteria

Graduation criteria will be defined when targeting a release. Expected stages: Dev Preview -> Tech Preview -> GA based on production deployment feedback.

## Amendments (implementation decisions)

| ID | Section | Design text (short quote or "new") | Amended position | Basis |
|---|---|---|---|---|
| A1 | §4.2 API schema boundary; §4.3, §4.7; §5 | "public exposure is controlled through CleanAPI" | All billing admin RPCs are private-only; human callers require Cloud Provider Admin, with OSAC admin/controller service-account access. No public billing methods are exposed. | Owner decision; implemented authorization. |
| A2 | §4.5, §4.7, §8 | "Every billing method has an explicit OPA allow-list." | Billing authorization accepts the Cloud Provider Admin binding and OSAC admin/controller service accounts; the ordinary `admins` group and tenant roles do not grant access. | Implemented authorization policy and tests. |
| A3 | §4.7 | new | Tenant `List`/`Get` assignment access is not available. The current private API also does not expose tenant estimates or catalog-item pricing; those remain proposed design features. | Design §4.7 and current private API surface. |
| A4 | §4.1 step 2 | "copies the provider's correlation value" | Discovery copies a non-empty provider value only when the local token is empty; it never overwrites, clears, or generates a token. | OSAC-6883 acceptance criterion; owner decision. |
| A5 | §4.1, §4.2 | new | No database unique index exists on the account attribution token. Assignment-time local duplicate checks, an exactly-one provider carrier scan, and assignment-table active constraints enforce uniqueness. | Owner decision. |
| A6 | §4.2, §4.3 | `correlation_id`, `tenant_id` | The account token is `external_billing_account_id` in API/database; assignment tenant is `metadata.tenant` in API, not `spec.tenant`. `provider_account_reference` is used for backend calls and hidden from ordinary clients. | Owner decisions; implemented API. |
| A7 | §4.3 | `TenantBillingAssignments.*` | Generic-CLI scaffolds are defined but return `Unimplemented` and are not part of the design method surface. | Review thread requirements; owner decision. |
| A8 | §4.2 | "Assignment history stays time-versioned." | History has no tenant foreign key and survives tenant deletion; a database trigger blocks deleting an account referenced by an assignment. | Design §4.2 retention requirement; implementation. |
| A9 | §4.1 | "Account metadata is refreshed from the provider." | Discovery runs only on admin `BillingAccounts.List` calls, with no background poller; a call refreshes only after the successful-discovery freshness window expires. | OSAC-6883 refresh semantics; implementation. |
| A10 | §2.3, §4.2, §4.3, §4.4, §4.7, §5 | new | Open items: tenant-deletion revocation (OSAC-8145), CLI list completeness beyond 100 entries (OSAC-8148), metering read/event correlation (OSAC-6888), and M360 rate-card currency fallback (OSAC-6890). | Jira tickets. |
| A11 | §2.1, §4.1, §4.2, §4.4, §5, §8 | "Usage events copy `correlation_id` from the assignment active when the event is produced"; "a private active-assignment read for metering" | The tenant's private spec field `external_billing_id` is the metering source. The private event publisher stamps each usage event with that token and the published billing state. Metering includes `external_billing_account_id` only when the token is non-empty and the state is `CONNECTED` or `BILLING_NOT_CONFIGURED`, and calls no fulfillment API; the private active-assignment read is removed. Assignment changes, including changes that leave the token unchanged, produce a tenant event so metering stores the new state. Events already emitted keep their value. | OSAC-6888 implementation decisions (PR #14 reopened). |
| A12 | §4.2 | new | Private enum `TenantBillingState`: `UNSPECIFIED` (unset; also a link row with no or an unrecognized connection state), `NOT_ASSIGNED` (billing configured, no current assignment), `BILLING_NOT_CONFIGURED` (billing off, no current assignment), `PENDING`, `CONNECTED`, `FAILED` (mirroring the assignment connection states), and `ACCOUNT_INACTIVE` (current assignment `CONNECTED`, account not `ACTIVE`). A current assignment decides the state even when billing is later turned off. An inactive or unknown account clears the token; the assignment's connection state is unchanged. | OSAC-6888 implementation decisions (PR #14 reopened). |
| A13 | §4.2, §4.6 | new | `external_billing_id` holds the account token only while the current assignment is `CONNECTED` and the account is `ACTIVE`; otherwise it is empty. A manual value is allowed only while the tenant has no current assignment; linking the tenant replaces it with the account token, or clears it when the account is not `CONNECTED` and `ACTIVE`. Fulfillment writes the field in the same transaction as assignment create, update and finalize, and in the same transaction as an account refresh that changes a linked account; it writes only when the value changes. Account inactivity clears the token without changing the assignment state. | OSAC-6888 implementation decisions (PR #14 reopened). |
| A14 | §2.1, §4.1–§4.8, §5, §6, §7, §8 | `correlation_id` for the OSAC attribution token | Renamed to `external_billing_account_id` in the remaining prose. The provider's native field stays described as the provider's account `externalId`. Reason codes and wire names are unchanged. A6 keeps its historical quote. | OSAC-6888 implementation decisions (PR #14 reopened). |
| A15 | [openapi.yaml](openapi.yaml) (`BillingAccount`, conflict descriptions) | `correlation_id` field name and conflict prose | The JSON contract names the attribution field `external_billing_account_id`, matching the proto and the rest of this design. Stable reason codes (`BILLING_CORRELATION_ID_CONFLICT`, `BILLING_PROVIDER_CORRELATION_WRITE_UNSUPPORTED`) and the provider's native `externalId` field are unchanged. A6 keeps its historical quote. | OSAC-6888 implementation decisions; implemented proto field. |
| A16 | §4.1, §4.2, §4.6 | "generated by the billing provider adapter when unset on both sides" and "generates a unique `external_billing_account_id` value" | No token is generated. When neither side has a value, the assignment stays PENDING with no token stored until the provider `externalId` is set. The token is only ever adopted from the provider. With billing off, the admin sets the tenant's `spec.external_billing_id` by hand (A13). | Owner decision, OSAC-6872 review (2026-12-08). |
| A17 | §4.2, §4.6, §8 | new | A manual `spec.external_billing_id` must be unique. Fulfillment rejects a value already used by another tenant or by a billing account, on tenant create and update. Assignment linking is refused when another tenant already holds the account's token. While billing is off and no assignment exists, the manual token is sent on usage events (state `BILLING_NOT_CONFIGURED`). | Owner decision, OSAC-6872 review (2026-12-10). |
| A18 | §4.2 | new | The tenant row is gone when its delete event is published, so the state is `NOT_ASSIGNED` (billing configured) or `BILLING_NOT_CONFIGURED` (billing off). Metering drops the token on `NOT_ASSIGNED`, so a reversal published after tenant deletion carries no account when billing is configured. Corrections match by tenant and resource, not by account. | OSAC-6872 review (2026-12-10). |
| A19 | §4.1 Day-one account path (step 2); §4.2 `billing_account` | "Each call lists provider accounts and refreshes the stored account rows' observation fields." | Refresh semantics are updated in A9; account warning fields and duplicate-provider warnings described in the earlier amendment are not in the current private API (see A30). | Owner decision, OSAC-6872 review (2026-12-11); current implementation. |
| A20 | §4.3 status; [openapi.yaml](openapi.yaml) (`TenantBillingAssignment` status) | new | The typed `reason` enum was proposed; the current implementation omits it (see A27). | Owner decision; reviewer feedback on the billing admin UI requiring a typed reason instead of message parsing. |
| A21 | §4.3 proposed catalog `List` and `Get` pricing | "If the provider supplies `fromDate` / `toDate`, expose them as an effective period, separate from `as_of`." | The proposed catalog-pricing extension has no effective-period fields; if implemented, `as_of` is set only when status is `CURRENT`. The current API has no catalog pricing field (A22). | Owner decision; proposed pricing-cache freshness makes provider effective dates unnecessary. |
| A22 | §4.3; [openapi.yaml](openapi.yaml) | `PriceEstimates.Create` and catalog `List`/`Get` pricing as current methods | The current private protos and server registrations expose neither a `PriceEstimates` RPC nor a catalog-item `pricing` field. These remain proposed behavior, not current API contracts. | Current private proto and fulfillment server surface. |
| A23 | §4.2, §4.3; [openapi.yaml](openapi.yaml) | flat `BillingAccount`; assignment `spec.billing_account_id`, `effective_from`, and `effective_to` | Wire objects use `BillingAccount` `id`/`metadata`/`spec`/`status`; assignments use `metadata.tenant`, `spec.billing_account` reference, and `effective_from_timestamp`/`effective_to_timestamp`. | Current private account and assignment protos. |
| A24 | §2.3, §4.3; [openapi.yaml](openapi.yaml) | OSAC service-named rate rows with conditions as the row's only dimension | `service` is the provider service name, `dimension` is the priced attribute, and `resource_conditions` are separate restrictions. `service` and `currency_code` are optional; empty selectors list all services/currencies. There is no currency-list RPC; unsupported shapes are omitted and counted. | Current private proto, rate-row normalizer and List implementation. |
| A25 | §2.3, §4.3; [openapi.yaml](openapi.yaml) | provider-advertised rate unit is preserved | The current adapter reports `second` by convention; M360's rate-card response has no unit field. | Current M360 response mapping and rate-row normalizer. |
| A26 | §4.1, §4.2 | each `BillingAccounts.List` refreshes observations; M360 currency fallback | Discovery refreshes only after its freshness window. M360 `base_currency` remains empty; deriving account currency from rate cards is still open under OSAC-6890 (A10). | Current billing account server and M360 account adapter. |
| A27 | §4.3 status; [openapi.yaml](openapi.yaml) (`TenantBillingAssignment` status) | A20's typed `reason` enum | The current status has `connection_state`, `effective_from_timestamp`, `effective_to_timestamp`, and optional `message`; there is no `reason` field or `TENANT_BILLING_ASSIGNMENT_REASON_*` enum. | Current private assignment proto. |
| A28 | §4.3; [openapi.yaml](openapi.yaml) | `/api/fulfillment/v1` paths | These billing methods are private REST routes under `/api/private/v1`; the public route mapping does not expose them. | Current private proto annotations and registered gateway routes. |
| A29 | §4.3 `TenantBillingAssignments.Update`; [openapi.yaml](openapi.yaml) | Update sends the assignment object | REST Update accepts `update_mask` as a query field, limited to `spec.billing_account`, `.id`, or `.name`; the selected reference is replaced atomically. | Current private assignment service proto. |
| A30 | §4.1 step 4; §4.2 `billing_account`; [openapi.yaml](openapi.yaml) (`BillingAccountStatus`) | A19 `warning_code` / `warning_message` | The current account status exposes neither field. Duplicate provider external IDs are validated during assignment and fail with `ACCOUNT_AMBIGUOUS`; no ongoing duplicate-warning field is returned. | Current private account proto and assignment validation path. |
