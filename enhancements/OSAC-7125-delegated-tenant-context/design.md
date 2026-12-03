---
title: delegated-tenant-context
authors:
  - danielerez@gmail.com
creation-date: 2026-11-24
last-updated: 2026-12-03
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7125
prd:
  - prd.md
see-also:
  - /enhancements/OSAC-3058-configurable-named-roles
replaces: []
superseded-by: []
---

# Delegated tenant context for Cloud Provider Admins

## Summary

A Cloud Provider Admin signs in as themselves and selects a tenant. Fulfillment checks three things: the provider permits the caller to impersonate, the caller has a grant to use that tenant’s support account in the relevant projects, and the account’s role permits the action. The provider can audit the individual; the tenant sees only “Cloud Provider Admin.” See the [PRD (PR #554)](https://github.com/osac-project/enhancement-proposals/pull/554).

## Motivation

A client-side tenant filter can narrow a list, but it cannot protect a direct read by VM ID. Every client needs the same server-side tenant and project checks.

### Goals

- Let provider admins read tenant VMs within their granted permissions without creating a human User in each tenant.
- Use the same verified tenant for authorization, data access and audit.
- Allow incremental delivery with delegation disabled.

### Non-Goals

Admins do not act as individual tenant users or use a service account’s credentials. They keep their own login and use only the [permissions granted through the tenant’s service account](#service-account-impersonation-at-request-time) for a delegated request.

New admin tiers, changes to recovery access, new VM operations, a permission-discovery API, a new audit viewer and the full OSAC-6837 sign-in workflow are outside this feature.

## Proposal

Fulfillment verifies each delegated request at the public API and passes the verified context to its private handlers. It stores no active-tenant session. Workload controllers, operators, AAP, workload annotations and provider credentials stay unchanged.

### Workflow Description

**Who grants access?** A tenant or provider admin authorized to manage the relevant RoleBindings in the target tenant can grant or revoke access. To grant it, they must also be allowed to delegate the account’s permissions in every selected project. The recipient is a provider user identified by their existing login; receiving a grant gives them neither provider privileges nor the right to grant access to others.

1. On explicit setup, create tenant A’s support account if needed. Creating or selecting a tenant, listing VMs and checking permissions never trigger setup. Account creation alone grants nothing.
2. Once the account is ready, the grantor binds VM List to it and grants the recipient use of it in selected projects. If the account already has VM List, only the recipient’s use grant is needed.
3. With the provider-side `impersonate` permission, the recipient selects A and lists VMs using their own login. No tenant-admin countersignature or human `User` in A is required. Ordinary superuser access is unchanged; it cannot satisfy a missing delegated grant.
4. The grantor can revoke one person’s use in A or remove the account’s VM role for everyone in A. Revoking the last sufficient tenant grant denies the next List in that tenant. Access in other tenants is unchanged. Removing the human’s last provider-side `impersonate` grant instead stops delegation in every tenant.

### API Extensions

| Interface | Behavior | PRD anchor |
|---|---|---|
| IC-1 · REST/gRPC | Send exactly one `X-OSAC-Target-Tenant` (gRPC: `x-osac-target-tenant`) on the delegated route. VM methods and payloads stay unchanged. | Choose tenant; enforce permissions |
| IC-2 · CLI | `--as-tenant A` applies to this invocation, including lookups and `can-i`. Show A on stderr; preserve structured stdout, saved defaults and ordinary `osac tenant` / `--tenant` behavior. | Choose tenant; switch correctly |
| IC-3 · Provider UI (later) | Show the tenant on pages and confirmations. On switch, clear the old view and fetch fresh data and permissions. | Choose tenant; switch correctly |
| IC-4 · Audit | Reuse `AuditRecords.List` for separate provider and tenant views. | Keep identity and audit |
| IC-5 · Account use | Extend `ServiceAccounts.Create` with an opt-in support-account setup flag and `RoleBindingSpec` with `account_use`. Both use the ordinary management API, not the delegated read endpoint. | Grant/revoke access |

**One CLI command, two tenant grants.** The CLI creates the account if needed, waits until it is ready, then calls `RoleBindings.Create` for each requested binding that is missing. Requesting only a use grant must not change the account’s role. The recipient needs `impersonate` on their provider role. The setup command does not grant it.

Use a dedicated gRPC listener so a lost selector cannot turn a delegated call into an ordinary one. The delegated REST route and UI proxy forward the selector and caller’s credential to that listener. Reject duplicate selectors (including gateway aliases) and conflicts between explicit flags, metadata or access reviews. Never retry a delegated call on the ordinary endpoint.

### Implementation Details/Notes/Constraints

- **API/CLI first:** Allow only public VM List/Get and their access reviews. CLI descriptor lookup is not a delegated resource read. Private RPCs, writes, Secrets/keys, console tickets and streams are not exposed here. This does not change the ordinary API’s secret policy or limit infrastructure administrators outside OSAC.
- **Reads:** Apply tenant and project restrictions before filtering, counting or paging. Get checks the object’s stored tenant and project; an out-of-scope ID must not reveal the object. If writes are later supported, retain the human creator, default creates to the target tenant and reject conflicting ownership. Shared reads never imply shared writes.
- **UI:** Key caches by user, tenant and relevant project. On switch, clear forms, cancel subscriptions, discard late responses and disable actions until permissions reload. Never replay submissions in another tenant. Show only discoverable tenants; entering a known tenant requires no new discovery permission.

### Security Considerations

Require a validated human token with a group assigned by the trusted provider IdP. A tenant-managed group, UI role or header cannot establish provider identity. If the source cannot be verified, keep delegation disabled. Selection never grants permission, changes organization membership or provisions a tenant user. Fulfillment resolves the account itself. It never trusts a client-supplied account ID, reads the account’s secret or exchanges the human token.

### Failure Handling and Recovery

| Condition | Delegated result |
|---|---|
| Missing, empty, malformed, duplicate or conflicting selector | InvalidArgument / 400 before invoking the handler. |
| Missing or invalid credential | Unauthenticated / 401. |
| Unverified provider, missing `impersonate`, no matching scoped use grant for the recorded account, or no VM grant | PermissionDenied / 403 on the VM request; no tenant or account details. |
| Cannot check provider permission, tenant grants, account state or project scope because a dependency failed | Unavailable / 503; no data or mutation. |
| Delegation disabled | Reject the request; no ordinary fallback. |
| Audit publication fails | Preserve the RPC result and count the dropped record. |

### RBAC / Tenancy

**Provider permission.** Add `impersonate` as an explicit named-role capability, initially granted only to `cloud-provider-admin`. Resolve it from the human’s live provider-side role bindings in `system`, not from the tenant they select. Today the [permission catalog](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/fulfillment-service/internal/authz/catalog/catalog.go#L88-L98) grants RPC methods. The RBAC extension must distinguish this capability from RPC methods: a method wildcard or a tenant-local binding cannot confer it. Check the capability, not a role name in the token. No public impersonation RPC is needed.

**Why a support account?** It is a regular service account identified by the ID recorded for the tenant, not by name or a new account type. Keeping it separate from automation means giving an automation account VM Get does not give delegated admins VM Get.

**Support account setup.** Add a proposed request flag, `ensure_tenant_support` (default false), to the existing `ServiceAccounts.Create` RPC. Without it, Create is unchanged. With it, Fulfillment checks the grantor’s ordinary Create permission in the target tenant, locks the tenant row, and reuses the recorded support account ID if present. Otherwise it inserts the account and its tenant-to-account-ID mapping in the [same database transaction](https://github.com/osac-project/osac/blob/fac8a057fadae27325610e81e6555b0dab0146a3/fulfillment-service/docs/CODEWALK.md#transactions-why-the-interceptor-commits-so-late-and-what-it-buys-us), with one mapping per tenant.

A crash before commit leaves neither row. If the reply is lost after commit, a retry returns the original ID, even after a restart. An unrelated account with the requested name is a conflict (`AlreadyExists`), not a match. Retire the mapping when the recorded account is finally deleted. Only explicit setup can designate a new account; old bindings never move to its ID.

The [existing controller provisions the committed account asynchronously](https://github.com/osac-project/osac/blob/a87c18b099b9a1ee48216fc13336bf229083a341/proto/public/osac/public/v1/service_accounts_service.proto#L104-L110). Wait for `ServiceAccounts.Get` to report `READY` before writing either grant. If provisioning fails, stop without granting access. Never transfer old grants to a replacement ID.

#### API example: let one admin list VMs in project Blue

These are gRPC JSON requests with shortened IDs and response excerpts. The recipient already has the provider-side `impersonate` permission. On first setup, the management calls are:

| Call | Request | Response |
|---|---|---|
| `ServiceAccounts.Create` (proposed setup flag) | `{"object":{"metadata":{"tenant":"tenant-a","name":"provider-support"}},"ensureTenantSupport":true}` | `{"object":{"id":"sa-17"}}` (same ID on retry) |
| `ServiceAccounts.Get` | `{"id":"sa-17"}` | Once provisioned: `{"object":{"id":"sa-17","status":{"state":"SERVICE_ACCOUNT_STATE_READY"}}}` |

If neither grant exists, the grantor calls the [existing `RoleBindings.Create` RPC](https://github.com/osac-project/osac/blob/fac8a057fadae27325610e81e6555b0dab0146a3/proto/public/osac/public/v1/role_bindings_service.proto#L144-L151) twice. The first call uses a **proposed field**, `spec.accountUse`, to grant `provider-42` use of the account in Blue (`project-8`). This field, not the RPC, is missing from today’s API:

```json
{"object": {
  "metadata": {"tenant": "tenant-a", "name": "support-blue-use"},
  "spec": {"accountUse": {
    "issuer": "https://idp.example", "subject": "provider-42",
    "serviceAccount": {"id": "sa-17"}, "projects": [{"id": "project-8"}]
  }}
}}
```

Response: `{"object":{"id":"use-42"}}`. This is the ID of the saved binding, not a credential.

The second says **what the account may do**. It binds the proposed VM List-only role (`role-3`) to the account using the existing binding form:

```json
{"object": {
  "metadata": {"tenant": "tenant-a", "name": "support-vm-list"},
  "spec": {"role": {"id": "role-3", "tenant": "shared"}, "serviceAccounts": [{"id": "sa-17"}]}
}}
```

Response: `{"object":{"id":"vm-list-17"}}`. To add another admin, create only their use grant: the account already has VM List.

The admin now sends `ComputeInstances.List({})` with their own token and `x-osac-target-tenant: tenant-a`. If Blue contains only `vm-a`, the response is `{"size":1,"total":1,"items":[{"id":"vm-a"}]}`; Get is still denied. To revoke just this admin, the grantor sends `RoleBindings.Delete({"id":"use-42"})`, which returns `{}`. The next List is denied if this was their last use grant. Deleting the account’s last VM List binding instead removes List for everyone using it.

**Grant validation.** Add `AccountUse account_use = 4` to the [existing spec](https://github.com/osac-project/osac/blob/a87c18b099b9a1ee48216fc13336bf229083a341/proto/private/osac/private/v1/role_binding_type.proto), leaving ordinary bindings unchanged. It cannot coexist with `role`, `users` or `service_accounts`. On public and private writes, assign the tenant and apply any update mask before validating the resulting object:

- Identify the recipient by trusted provider issuer and nonempty subject, not email or a tenant-local User. Naming the recipient does not grant them the provider-side permission.
- Reuse [`ServiceAccountReference`](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/proto/private/osac/private/v1/service_account_type.proto#L47-L54) for `service_account`; add a `ProjectReference` with an `id` for each entry in `projects`. For this binding form, accept only IDs: the account must be the tenant’s recorded, active, provisioned support account, and the nonempty project list must resolve in that tenant. Reject names, wildcards, unknown IDs, mixed binding forms and changes of tenant, identity, account or binding form (`InvalidArgument`). A same-name replacement never inherits access: create a grant for a replacement support account, or explicitly update the scope for a replacement project.
- A tenant or provider grantor needs binding-management authority over the affected scope to grant, edit or revoke use. On grant or scope change, apply the [assignment ceiling](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-3058-configurable-named-roles/design.md): the grantor must be able to delegate the account’s permissions in every named project, or the write is denied (`PermissionDenied`). Use alone grants no management rights. Restrict account-use Get/List, including filters and counts, to authorized grant administrators. No second approval is needed.

#### Service-account impersonation at request time

1. Verify the human’s provider identity and current `impersonate` permission. The tenant selector identifies where to check next; it grants nothing.
2. Match the token’s `iss` and `sub` to live `account_use` bindings in the selected tenant. Require exactly one distinct active, provisioned account ID and verify it equals the tenant’s recorded support account ID. Combine only this person’s live project IDs for that account; intersect their exact paths with the existing resource restrictions. No live scope means deny. Do not inherit the account’s [all-project visibility](https://github.com/osac-project/osac/blob/a87c18b099b9a1ee48216fc13336bf229083a341/fulfillment-service/internal/auth/default_tenancy_logic.go#L111-L121) or implicitly include the default project.
3. Check the account’s [current role grants](https://github.com/osac-project/osac/blob/a87c18b099b9a1ee48216fc13336bf229083a341/fulfillment-service/internal/authz/resolver.go#L75-L91) for the VM method. Never add the human’s ordinary VM permissions.

Access reviews preview the same checks; `allowed=false` is valid, and a positive preview never authorizes a later read.

**What needs implementing.** Store both forms as RoleBindings. Resolve account-use grants only on the delegated path; the RoleBinding reconciler must skip Keycloak role sync for this form. The [account role allowlist](https://github.com/osac-project/osac/blob/a87c18b099b9a1ee48216fc13336bf229083a341/fulfillment-service/internal/serviceaccounts/roles.go#L13-L19) also needs least-privilege VM roles; do not substitute `tenant-admin`. [Named roles](https://redhat.atlassian.net/browse/OSAC-6936), [workload authorization](https://redhat.atlassian.net/browse/OSAC-8510) and [provider staffing](https://redhat.atlassian.net/browse/OSAC-8511) do not supply IC-5 on their own.

### Observability and Monitoring

Classify a read as delegated from the verified request context, not the account’s name or type. Capture successful delegated GETs normally skipped by [OSAC-63](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-63-audit-log-api/design.md#41-architecture).

| Audience | Completion record |
|---|---|
| Authorized provider auditor | Human actor, verified target, effective account ID when resolved, method and outcome. Two humans using the same account remain distinguishable. Provider request/response records retain actor-tenant ownership (`system` if unknown). |
| Target tenant | For a verified target, write a separate entry, e.g. **Cloud Provider Admin · VM List · OK**. Store the actor category explicitly. Omit the individual, account ID and identifying creator metadata, including from filtered results. Never write a tenant entry for an unverified target; provider-side denials remain with OSAC-63. |

Each entry has its own event ID and shares the request ID. Mark records identifying the human as provider-only even if the actor’s home tenant is the target. Enforce this and [record ownership](https://redhat.atlassian.net/browse/OSAC-7950) before audit filters, counts or pagination.

### Risks and Mitigations

Expanding the support account’s role affects everyone who may use it. Review its use grants before widening its role. Live grant checks add read cost: look up bindings by tenant and identity, not by scanning all bindings or caching permissions past revocation. The two audit entries can arrive independently; correlate them by request ID and monitor dropped records rather than retrying the VM action.

### Drawbacks

A separate tenant entry costs storage and may arrive independently of the provider record. It avoids exposing provider identities or changing audit ownership rules.

## Alternatives (Not Implemented)

- **Filter only in the client:** leaves direct reads unprotected.
- **Copy the human into each tenant:** ties VM grants to duplicate human records.
- **Share the service-account login:** loses individual attribution.
- **Store the active tenant in a session:** concurrent requests can interfere.

## Test Plan

### Unit Tests

Check selector validation, account ID and tenant mismatches, overlapping grants, project limits, CLI flag precedence and stale UI responses.

### Integration Tests

Exercise REST, gRPC, CLI and the UI proxy. With one login, grant and revoke each permission independently. Verify that VM List does not allow Get or Secrets, that both audit audiences see the right record, and that an audit outage does not change the RPC result.

### E2E Tests

Switch between two tenants with distinct VMs. Neither data nor permission previews may carry over. See the [test plan](testplan.md).

## Graduation Criteria

Keep delegation disabled until the provider permission, both tenant grants, independent revocation, tenant/project isolation, disabled-route behavior and both audit views pass. Deliver and document API/CLI first, including grant and revoke steps. The UI workflow and browser acceptance tests follow.

## Upgrade / Downgrade Strategy

Upgrades and downgrades are outside this phase.

## Version Skew Strategy

Use one release across clients, gateway, proxy and Fulfillment. Mixed versions are outside scope.

## Support Procedures

Trace the request ID. Check the human’s provider permission, then their use grant and project scope in the target tenant, then the recorded account’s state and VM bindings. To remove one admin’s access in one tenant, revoke their use grants there without changing the account’s VM role. To contain an incident, disable delegation; before restoring it, verify an allowed and a denied call with the same login and inspect both audit views.

## Infrastructure Needed

Reuse Fulfillment, the gateway, the UI proxy and the OSAC-63 audit pipeline. No new deployed service or provider infrastructure is required.

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace codex/OSAC-7125-design @ 46531b8c4
Final: respond @ design 0.15.0 - 760cf64, workspace codex/osac-7125-delegated-vm-api-cli @ bbb95f1ec (dirty)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"bbb95f1ec (dirty)","source_repo_branch":"codex/osac-7125-delegated-vm-api-cli","commits_behind_main":0,"commits_ahead_main":407,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
