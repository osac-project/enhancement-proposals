---
title: delegated-tenant-context
authors:
  - danielerez
creation-date: 2026-11-24
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7125
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-3058-configurable-named-roles"
  - "/enhancements/OSAC-63-audit-log-api"
---

# Delegated tenant context for Cloud Provider Admins

Fulfillment routes delegated calls at the existing public API address. It verifies the provider identity, resolves the tenant’s support account and restricts the existing workload handlers to the granted projects. Audit queries present two views of the same records. See the [PRD](prd.md).

## High-Level Design

### Definitions

- **Support account:** The service account a tenant designates for delegation. Its roles determine what delegated admins can do.
- **Use grant:** A RoleBinding that lets one provider identity use that account in specific projects. It grants no credentials or admin rights.

A Tenant Admin or Cloud Provider Admin can grant or revoke use if authorized to manage bindings in the target tenant. Granting use also requires authority to delegate the account’s permissions in every selected project. No second approval is required.

**One CLI command, two tenant grants.** The CLI creates or reuses the account, waits for readiness and adds only missing bindings. It never grants the provider capability.

To allow VM reads in Blue:

```sh
osac create delegated-access --tenant tenant-a --issuer "$PROVIDER_ISSUER" \
  --subject "$ADMIN_SUBJECT" --project-id "$BLUE_ID" --role compute-instance-viewer
```

Repeat `--project-id` to include more projects. Omit `--role` for another admin if the account already has the required role. Save the printed binding IDs for revocation.

The recipient uses their own login:

```sh
osac can-i list computeinstances --as-tenant tenant-a
osac get computeinstances --as-tenant tenant-a
```

The CLI uses the usual public API address. No tenant user is required. The route, not the tenant header, selects delegation. Fulfillment checks each request:

1. The admin has a trusted provider identity and a live `impersonate` capability in `system`. Only `cloud-provider-admin` has it by default. A tenant binding or RPC wildcard cannot grant it.
2. The token issuer and subject identify exactly one active account through live use grants. It must be the designated account. Combine only the projects granted to this identity.
3. The account’s current roles allow the requested method. The admin’s ordinary workload permissions do not count.

### Guard Rails

1. Creating or selecting a tenant, listing VMs and checking permissions never trigger setup. Account creation alone grants nothing.
2. Project grants never include descendants or the default project implicitly.
3. Revoking the last sufficient grant denies the next request with the same login.
4. Writes cannot change ownership or reference another tenant’s private resources.
5. A failed delegated request never falls back to ordinary access.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · REST and gRPC | Prefix REST paths with `/delegated` or use `osac.delegated.v1` for gRPC. Supply exactly one `X-OSAC-Target-Tenant` (`x-osac-target-tenant` in gRPC). Public payloads are unchanged. | Provider permission, use grant and account role. |
| IC-2 · CLI | `--as-tenant` applies to `get`, `create -f`, `edit`, `delete` and `can-i`. Print the target on stderr, ignore the saved project and leave saved settings unchanged. | Same as IC-1. Ordinary `--tenant` does not delegate. |
| IC-3 · Provider UI (planned) | Show the target on pages and confirmations. On switch, clear forms, discard stale results and reload data and permissions. Never resubmit in another tenant. | Same as IC-1. |
| IC-4 · Audit | `AuditRecords.List` returns different views of the same records. | Existing platform or tenant audit permissions. |
| IC-5 · Setup | `ServiceAccounts.Create` accepts `ensure_tenant_support`. `RoleBindingSpec.account_use` records issuer, subject, account ID and project IDs. | Manage bindings and selected projects; be able to delegate the account’s permissions. Setup also requires ServiceAccount Create/Get. |

**IC-5 contract.** Public and private protos use the same fields. The public server forwards `ServiceAccountsCreateRequest.ensure_tenant_support` (`bool`, field 2, default false). Omitted or false preserves ordinary Create. `RoleBindingSpec.account_use` (`AccountUse`, field 4) is optional and mutually exclusive with `role`, `users` and `service_accounts` by validation, not a `oneof`.

`AccountUse` requires `string issuer = 1`, `string subject = 2`, `ServiceAccountReference service_account = 3` and `repeated ProjectReference projects = 4`. References use IDs only. After applying the update mask, validate the resulting binding. Only the project list can change within the grant. Replace the binding to change its form, recipient or account.

**API example: grant VM reads in Blue.** First setup, with shortened IDs:

| Call | Request | Response |
|---|---|---|
| `ServiceAccounts.Create` | `{"object":{"metadata":{"tenant":"tenant-a","name":"provider-support"}},"ensureTenantSupport":true}` | `{"object":{"id":"sa-17"}}` (same ID on retry) |
| `ServiceAccounts.Get` | `{"id":"sa-17"}` | Once provisioned: `{"object":{"id":"sa-17","status":{"state":"SERVICE_ACCOUNT_STATE_READY"}}}` |

If neither binding exists, call `RoleBindings.Create` twice on the ordinary API. First, grant the account `compute-instance-viewer` (List and Get):

```json
{"object": {
  "metadata": {"tenant": "tenant-a", "name": "support-viewer"},
  "spec": {"role": {"name": "compute-instance-viewer"}, "serviceAccounts": [{"id": "sa-17"}]}
}}
```

Then grant `provider-42` use of the account in Blue:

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

To revoke just this admin’s grant, call `RoleBindings.Delete({"id":"use-42"})`. The next request is denied if this was their last sufficient grant.

## Observability

The audit producer captures authenticated delegated calls, including successful List and Get. Ordinary read policy is unchanged. The request (`PENDING`) and completion have different event IDs but share a request ID. Both belong to the caller’s tenant, or `system` if unknown.

| Audience | Completion record |
|---|---|
| Authorized provider auditor | `actor.on_behalf` identifies the admin by issuer, subject and username. The completion adds the verified target and effective account ID once resolved, including when the workload role denies the action. |
| Target tenant | Only the verified target sees the completion as **Cloud Provider Admin**. Hide the individual, account ID and identifying creator metadata before filtering, counting and paging, even if the actor’s home tenant is the target. |

Delivery is asynchronous and best effort. No extra tenant record is published. If `audit_records_dropped_total` increases, Fulfillment operators should check publisher logs and broker availability.

## Security

Verify the human JWT’s issuer, audience, interactive client and provider group. Reject service-account tokens. Never exchange the token or read the account’s secret. A delegated create records the support account ID as creator; the audit record identifies the human.

Require a trusted issuer, a nonblank subject other than `*` and a nonempty list of distinct, live project IDs in the target tenant. Restrict account-use Get/List, including filters and counts, to authorized grant administrators. Fulfillment excludes use grants from Keycloak sync and tenant change events.

## Scale

Live grant checks add read cost: look up bindings by tenant, issuer and subject, not by scanning all bindings or caching permissions past revocation. Delegated reads add audit traffic.

## Upgrade and Compatibility

Ordinary clients keep their routes. Deploy matching gateway, server and CLI versions. In-place upgrades are not supported. For earlier development builds, check role bindings and tenant default roles for `vm-lister` by name or ID. Migration stops on any reference. Remove those references and retry. Grant `compute-instance-viewer` only if Get is also intended; otherwise leave access revoked.

## Deployment

Set `service.delegation.providerGroup` to the provider-only group from the trusted issuer. Use a human-only interactive client (`service.delegation.clientId`, default `osac-cli`) and verified TLS. An empty group or `service.delegation.enabled: false` disables delegation.

Writes require the audit producer. Without it, only reads and their permission checks are available. Audit queries also need the consumer. Verify delivery, both audit views, isolation and revocation before production rollout.

**Documentation:** The API/CLI delivery covers setup, use and revocation in [Fulfillment’s authorization guide](https://github.com/osac-project/osac/blob/5ccf2e4e6eecbe33bc2ef978de6fc8349ec4df82/fulfillment-service/docs/AUTH.md#delegated-tenant-access).

## Implementation

Fulfillment verifies each delegated request at the public API and passes the verified context to its private handlers. It stores no active-tenant session. Workload controllers, operators, AAP, workload annotations and provider credentials stay unchanged.

- **Setup:** Lock the tenant and commit the account and its ID mapping in `tenant_support_accounts` together. Retries return that ID. Never adopt a same-name account or transfer grants to a replacement. Store `impersonate` separately from RPC permissions in `role_capabilities`.
- **Routing:** Use a dedicated internal gRPC listener so a lost selector cannot turn a delegated call into an ordinary one. Reject duplicate selectors (including gateway aliases) and conflicts between explicit flags, metadata or access reviews. The CLI and gateway check the returned `x-osac-delegated-tenant` on success. Reuse enabled public List, Get, Create, Update and Delete handlers. Permission checks use `SelfSubjectAccessReviews.Create`. Exclude streams, private methods, Secrets, console tickets and administrative APIs.
- **Roles:** Match registered services to the predefined `compute-instance`, `volume`, `cluster` and `bare-metal-instance` role families. Viewers get List and Get. Writes require the matching editor, such as `compute-instance-editor`. Only the designated support account can receive these roles as a service account. They do not authorize direct service-account logins.
- **Reads:** Apply tenant and project restrictions in the database before filters, totals and pagination. Get uses the stored owner.
- **Writes:** Create requires an explicit project and takes the selected tenant. Update and Delete use the stored tenant and project. Restrict updates to masked spec fields, labels, annotations and description. CLI edits lock the original version. Normal validation and billing apply.
- **References:** Resolve dependencies within the owning project, allowing eligible tenant-wide and shared resources. A VM in tenant A cannot use tenant B’s private disk image, even by ID or through a template default. Unsupported dependencies and writes to other resource types are denied.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Missing, duplicate or invalid target | No workload call | Send one valid tenant name | 400 |
| Invalid credentials or insufficient grants | Access denied | Sign in or check grants | 401 or 403 |
| Out-of-scope workload ID | Object stays hidden | Check tenant and project | 404 |
| Grant lookup fails | No data or mutation | Restore the dependency | 503 |
| Audit delivery fails | Count dropped records; preserve the RPC result | Restore delivery; do not replay the action | Original result |

### Gotchas

- Adding a role affects everyone using the account within their own projects. Role and use grants are separate writes. If the second fails, check the reported binding ID.
- Remove the account’s last binding for a permission to revoke it for all users of the account. Removing an admin’s last `impersonate` grant stops delegation across tenants.
- `can-i` checks a method, not a specific object or its references.
- VM Start, Stop and Restart use Update (`run_strategy` or `restart_requested_at`). Catalog locks still apply. An accepted update records the desired state.

## Validation Strategy

PostgreSQL-backed tests exercise all four workload types and cross-tenant reference checks. The deployed workflow tests grants, VM reads and writes, tenant switching, revocation and both audit views with two admins. See the [test plan](testplan.md) for scenarios and remaining coverage.

## Alternatives

- **Filter only in the client:** leaves direct reads unprotected.
- **Header-only routing:** Losing it could restore broader access.
- **Share the service-account login:** loses individual attribution.
- **Separate tenant audit records:** Duplicate storage and delivery are unnecessary.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Provider UI, guidance and browser tests | [OSAC-7130](https://redhat.atlassian.net/browse/OSAC-7130) (UI design only) | Implementation and QE tasks are not yet assigned. |

## Open questions

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace codex/OSAC-7125-design @ 46531b8c4
Final: revise @ design 0.19.0 - 65f7773, workspace codex/osac-9658-delegated-integration-tests @ 5ccf2e4e6

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"5ccf2e4e6","source_repo_branch":"codex/osac-9658-delegated-integration-tests","commits_behind_main":0,"commits_ahead_main":944,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
