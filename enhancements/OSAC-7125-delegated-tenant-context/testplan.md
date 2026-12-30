# Testplan — OSAC-7125

## Overview

FR-1 through FR-5 follow the five [PRD scope bullets](prd.md#in-scope) in order.
The 28 case IDs cover 30 API and CLI scenarios across four of the five [interfaces](design.md#api-and-access-changes).
The [provider UI follow-up](#provider-ui-follow-up-out-of-scope) is excluded from these counts.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-FR1-01 | Native gRPC and REST select A | IC-1 | critical |
| TC-FR1-02 | CLI selection is visible and temporary | IC-2 | high |
| TC-FR1-03 | Unscoped client remains compatible | IC-1 | high |
| TC-FR2-01 | Remove the account’s last VM grant | IC-1 | critical |
| TC-FR2-02 | Retain a second sufficient account binding | IC-1 | critical |
| TC-FR2-03 | Revoke one human’s use of a shared account | IC-5 | critical |
| TC-FR2-04 | Permission to use an account does not confer grant authority | IC-5 | critical |
| TC-FR2-05 | Validate account-use bindings before storing them | IC-5 | critical |
| TC-FR2-06 | Combine projects for one account without choosing between accounts | IC-5 | critical |
| TC-FR2-07 | Create one support account on explicit setup without granting access | IC-5 | critical |
| TC-FR3-01 | Scope project visibility and object IDs | IC-1 | critical |
| TC-FR3-02 | Separate staffing authority from resource authority | IC-1 | critical |
| TC-FR3-03 | Reject ambiguous targets | IC-1 | high |
| TC-FR3-04 | Check provider identity separately from VM permission | IC-1 | critical |
| TC-FR3-05 | Disabled delegation does not fall back to ordinary access | IC-1 | critical |
| TC-FR3-06 | Grant lookup failure denies access | IC-1 | critical |
| TC-FR3-07 | Pin the support account and projects by ID | IC-1 | critical |
| TC-FR3-08 | VM delegation does not expose the Secrets API | IC-1 | critical |
| TC-FR3-09 | Write within one project | IC-1 | critical |
| TC-FR3-10 | Reject foreign dependencies | IC-1 | critical |
| TC-FR3-11 | Enforce VM power policy | IC-1 | critical |
| TC-FR3-12 | Enforce workload roles (parameterized) | IC-1 | critical |
| TC-FR3-13 | Use the generic CLI for writes | IC-2 | critical |
| TC-FR3-14 | Verify provider identity with real Keycloak logins | IC-1 | critical |
| TC-FR4-01 | Show two views of each audited call | IC-4 | critical |
| TC-FR4-02 | Audit publication failure does not change the API result | IC-4 | critical |
| TC-FR4-03 | Require audit capture for writes | IC-4 | critical |
| TC-FR5-03 | Use the CLI target for access reviews | IC-2 | high |

## Test Cases

Common fixture: P signs in with a trusted provider identity, has `impersonate` through a provider binding in `system`, and has no human `User` in A or B. Explicitly set up each tenant’s recorded support account (SA-A, SA-B). A grantor authorized to delegate VM access binds List/Get to each account and grants P its use by account and project ID. P may see vm-a in A and vm-b in B, but not vm-hidden in another project in A. A second authorized user has their own provider binding and use grant. No separate tenant approval is required. Cases below override only the grants or fixtures they name.

A and B are `tenant-a` and `tenant-b`. In A, Blue contains vm-a and Red contains vm-hidden. Only Blue is granted. Use `compute-instance-viewer` for VM List/Get. Run requests with the original human credential, never an account secret. Use fresh grants, a separate CLI home and verified TLS for each case. Run ordinary controls with and without `--tenant`.

### Execution matrix

**Evidence:** [OSAC-9658] in [OSAC PR #3530](https://github.com/osac-project/osac/pull/3530) proposes the
[deployed test](https://github.com/osac-project/osac/blob/85a58aee8e5720b371ea40e6852268b633a2babd/fulfillment-service/it/it_delegated_access_test.go)
and [backend additions](https://github.com/osac-project/osac/blob/85a58aee8e5720b371ea40e6852268b633a2babd/fulfillment-service/internal/servers/delegated_reads_test.go).
The proposed Ginkgo case uses `delegatedLogin`, `delegatedGrants` and `checkDelegatedAudit`.
See [grants](https://github.com/osac-project/osac/pull/3486), [API/CLI](https://github.com/osac-project/osac/pull/3525)
and [audit and writes](https://github.com/osac-project/osac/pull/3529) for the implementation.
Run from PR #3530, not upstream `main`. At `5ccf2e4e6`, the focused deployed run passed on
`dev-full` using a local fixture adapter; the full installer suite was not run.
At `85a58aee8`, the focused server and [storage tests](https://github.com/osac-project/osac/blob/85a58aee8e5720b371ea40e6852268b633a2babd/fulfillment-service/internal/cmd/service/start/grpcserver/storage_tier_resolver_test.go#L174) passed (29 + 2 specs).

Run all profiles from `fulfillment-service/`. Each uses the [Component integration tier](https://github.com/osac-project/osac/blob/85a58aee8e5720b371ea40e6852268b633a2babd/docs/testing/fulfillment-service.md#test-tiers).
Fulfillment [DEV] owns the cases below; [OSAC-9658] tracks the shared suite. Combined profiles require both boundaries.
**Partial** means only the named checks ran. **Planned** means not verified in these runs.

| Profile | Suite and boundary | Command and prerequisites |
|---|---|---|
| Live | `it/it_delegated_access_test.go`: deployed Fulfillment, CLI, gateway, Keycloak, PostgreSQL and audit delivery. No provider provisioning. Only TC-FR3-05 simulates a missing confirmation. | `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` on an isolated deployment. Enable delegation and both audit components unless stated otherwise. |
| DB | `internal/servers/delegated_reads_test.go` and `internal/servers/service_account_create_test.go`: in-process gRPC and real PostgreSQL, fixture identities, stubbed CRUD tiers and simulated broker. TC-FR3-10 also uses `internal/cmd/service/start/grpcserver/storage_tier_resolver_test.go`. | Set `TMPDIR` to a Docker-mountable directory. Run `go test -count=1 -p 1 ./internal/servers ./internal/cmd/service/start/grpcserver -ginkgo.focus='Delegated VM access with PostgreSQL\|Service account creation\|resolves only shared storage backends for a delegated volume create'`. |
| RPC | Proposed in `internal/servers/delegated_reads_test.go`: real gRPC and REST endpoints and PostgreSQL-backed account and grant stores. Inject one lookup failure at a time; all other queries use PostgreSQL. Use fixture identities and a fake audit broker, not Keycloak or Kafka. | Proposed: `go test ./internal/servers -ginkgo.focus='Delegated grant lookup failures'` with the DB prerequisites. |

| Case | Tier | Profile | Owner / task | Status | Boundary or evidence |
|---|---|---|---|---|---|
| TC-FR1-01 | Component integration | Live | [DEV] [OSAC-8556] | Partial | CLI gRPC and REST list the granted project; direct header assertion pending. |
| TC-FR1-02 | Component integration | Live | [DEV] [OSAC-8556] | Partial | Verified CLI JSON; stderr and saved defaults pending. |
| TC-FR1-03 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Compare ordinary calls with delegation off and on. |
| TC-FR2-01 | Component integration | Live | [DEV] [OSAC-8555] | Partial | Revoked the account role; full restore sequence pending. |
| TC-FR2-02 | Component integration | Live | [DEV] [OSAC-8555] | Planned | Retain a second sufficient binding. |
| TC-FR2-03 | Component integration | Live | [DEV] [OSAC-8555] | Partial | Verified retries and per-admin revocation; restoration pending. |
| TC-FR2-04 | Component integration | Live+DB | [DEV] [OSAC-8555] | Partial | Verified binding visibility and assignment limits; cross-admin revocation pending. |
| TC-FR2-05 | Component integration | DB | [DEV] [OSAC-8555] | Partial | Tested recipient and binding-form changes; full input matrix pending. |
| TC-FR2-06 | Component integration | DB | [DEV] [OSAC-8555] | Partial | Rejected a non-designated account and injected a conflicting grant; overlapping scopes pending. |
| TC-FR2-07 | Component integration | Live+DB | [DEV] [OSAC-8555] | Partial | Verified rollback, concurrent setup and retry with a fresh handler. Deployed restart pending. |
| TC-FR3-01 | Component integration | Live | [DEV] [OSAC-8556] | Partial | Checked totals and out-of-scope IDs; nonexistent-ID comparison pending. |
| TC-FR3-02 | Component integration | Live | [DEV] [OSAC-8556] | Partial | Checked missing grants; unknown tenant pending. |
| TC-FR3-03 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Conflicting selectors on CLI and both transports. |
| TC-FR3-04 | Component integration | DB | [DEV] [OSAC-8556] | Partial | Verified capability revocation with fixture identities; wildcard and tenant-only grants pending. |
| TC-FR3-05 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Disable the route; simulate missing confirmation only. |
| TC-FR3-06 | Component integration | RPC | [DEV] [OSAC-8556] | Planned | Fail each authorization dependency in turn. |
| TC-FR3-07 | Component integration | Live | [DEV] [OSAC-8555] | Planned | Replace account and project without inheriting access. |
| TC-FR3-08 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Check excluded routes with an ordinary authorized control. |
| TC-FR3-09 | Component integration | Live+DB | [DEV] [OSAC-9723] | Partial | Verified CRUD, creator and revocation; full ownership matrix pending. |
| TC-FR3-10 | Component integration | Live+DB | [DEV] [OSAC-9723] | Partial | Verified image variants and tier resolution; full volume request pending. |
| TC-FR3-11 | Component integration | DB | [DEV] [OSAC-9724] | Partial | Verified power updates, catalog locks, revocation and audit; halted restart pending. |
| TC-FR3-12 | Component integration | DB | [DEV] [OSAC-9723] | Partial | All three viewers: List allowed, Create and Delete denied. Viewer Get success and Update denial remain unverified. |
| TC-FR3-13 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Exercise CLI writes, not just gRPC. |
| TC-FR3-14 | Component integration | Live | [DEV] [OSAC-8556] | Planned | Extend the deployed test with isolated Keycloak identities; no fixture JWTs. |
| TC-FR4-01 | Component integration | Live+DB | [DEV] [OSAC-8558] | Partial | Verified audit views, filters and counts; unverified-target matrix pending. |
| TC-FR4-02 | Component integration | DB | [DEV] [OSAC-8558] | Partial | Verified both results and the drop counter. RPC attempts were not counted, so replay is unverified. |
| TC-FR4-03 | Component integration | Live | [DEV] [OSAC-8558] | Planned | Toggle producer; compare reads, writes and previews. |
| TC-FR5-03 | Component integration | Live | [DEV] [OSAC-8556] | Partial | Verified switching and List previews; Get preview pending. |

[OSAC-7130]: https://redhat.atlassian.net/browse/OSAC-7130
[OSAC-8555]: https://redhat.atlassian.net/browse/OSAC-8555
[OSAC-8556]: https://redhat.atlassian.net/browse/OSAC-8556
[OSAC-8558]: https://redhat.atlassian.net/browse/OSAC-8558
[OSAC-9658]: https://redhat.atlassian.net/browse/OSAC-9658
[OSAC-9723]: https://redhat.atlassian.net/browse/OSAC-9723
[OSAC-9724]: https://redhat.atlassian.net/browse/OSAC-9724

### FR-1: Choose tenant

#### TC-FR1-01: Native gRPC and REST select A

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** At the usual API address, list VMs as P via `/osac.delegated.v1.ComputeInstances/List` and `/delegated/api/fulfillment/v1/compute_instances`. Send A in `x-osac-target-tenant` metadata and the `X-OSAC-Target-Tenant` header, respectively.
**Expected:** Both responses have total 1 and contain only vm-a. Neither the count nor the items include vm-b or vm-hidden. The gRPC response confirms A in `x-osac-delegated-tenant`.

#### TC-FR1-02: CLI selection is visible and temporary

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** With B and its project saved, run `osac get computeinstances --as-tenant tenant-a -o json`. Inspect both saved defaults.
**Expected:** The invocation identifies A on stderr, stdout parses and contains vm-a only, and neither saved value changes.

#### TC-FR1-03: Unscoped client remains compatible

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** On the supported release, list through the ordinary API without a selector, first with delegation disabled and then enabled.
**Expected:** The authorized set and status on the ordinary endpoint do not change.

### FR-2: Grant and revoke

#### TC-FR2-01: Remove the account’s last VM grant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Keep P’s use grants for both accounts. Remove SA-A’s viewer role, grant it again, then revoke it. List A after each change and B at the end.
**Expected:** A returns PermissionDenied, then vm-a, then PermissionDenied. B still returns vm-b.

#### TC-FR2-02: Retain a second sufficient account binding

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Start with exactly two bindings that independently grant SA-A VM List in A and keep P’s permission to use SA-A. List once, remove one binding, then list again with the same login.
**Expected:** The unchanged credential still lists vm-a.

#### TC-FR2-03: Revoke one human’s use of a shared account

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:**
1. Start without a support account or grants in A. Run `osac create delegated-access` for P in Blue with `--role compute-instance-viewer` twice. Add a second admin in Blue without `--role`. Inspect the bindings. As each admin, list VMs in A and Get vm-a.
2. Delete P’s use binding by the ID printed by the CLI. With the same logins, list A as each admin, then list B as P.
3. Recreate P’s use binding for SA-A in Blue. With P’s original login, list A again.

**Expected:** Setup creates one account and two bindings. The retry adds nothing. Adding the second admin creates only a use grant. Both admins can list and get vm-a. After revocation, P’s A List returns PermissionDenied/403, the other admin still lists vm-a, and P still lists vm-b in B. After restoration, P’s A List returns only vm-a, not vm-hidden.

#### TC-FR2-04: Permission to use an account does not confer grant authority

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:**
1. A tenant grantor grants P use of SA-A (viewer) and grants use to a provider user with no grant-management role. As that user on the management API, try to grant use to someone else, widen the project scope, revoke P’s grant or bind `compute-instance-editor` to SA-A.
2. As a binding reader without grant administration, Get the use binding and List filtered by its subject. As a caller with `RoleBindings.Create` but no authority to delegate VM List in Blue, try to grant use there. As a grantor authorized only for Blue, try to extend the grant to another project.
3. An authorized provider grantor deletes P’s use grant without tenant sign-off. Repeat delegated List as P.

**Expected:** Unauthorized writes return PermissionDenied without changing the grants. The reader receives no use-grant details or matching count. Both authorized grantors succeed. P’s next delegated List in A is denied.

#### TC-FR2-05: Validate account-use bindings before storing them

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:** Exercise public Create and private validation with an untrusted issuer, missing subject, inactive account, ordinary automation account, or empty, duplicate, wildcard, unknown or other-tenant project scope. Try name-only references. On a valid use binding, send a masked Update adding `spec.role` or changing the identity or `serviceAccount.id`. Finally replace only `projects` with a reference by ID to another authorized project in A.
**Expected:** Invalid candidates return InvalidArgument and leave no new or altered grant. The valid Update changes only the project list; the next delegated List sees only the new project. No ordinary VM permission or Keycloak role is assigned to P.

#### TC-FR2-06: Combine projects for one account without choosing between accounts

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:** Give P two use bindings for SA-A: Blue, and Blue plus Red. List VMs. Remove the second grant and list again. Create an ordinary automation account. Try granting P use of that account in Blue without changing its roles. In an isolated database, inject the rejected use grant alongside, then instead of, SA-A. Retry List each time.
**Expected:** P sees Blue and Red, then only Blue. The account-use binding for the automation account is rejected. Both inconsistent account selections deny access.

#### TC-FR2-07: Create one support account on explicit setup without granting access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:**
1. Start with a new tenant, a VM in Blue and no support account or grants. As P, select the tenant, check permission and request VM List. As the grantor, inspect accounts and bindings. In a separate control tenant, create an ordinary account named `provider-support` without the setup flag, then request support-account setup there.
2. In the component fixture, fail the setup transaction after inserting the account but before recording its ID. Check both tables from a new transaction, then clear the fault.
3. In the new tenant, hold the account provisioner and issue two authorized setup requests concurrently. Drop the creator’s response after commit; save the ID from the other request. Restart Fulfillment against the same database and retry setup. Inspect accounts and bindings while pending. Release the provisioner, wait for `READY`, inspect again and retry VM List as P.
4. Explicitly bind the viewer role to the account and retry List as P. Then grant P use of that account in Blue and retry with the same login.

**Expected:** Selecting the tenant and requesting List create nothing. Control-tenant setup returns `AlreadyExists` without adopting its ordinary account. In the new tenant, the failed transaction leaves no account or mapping. After commit there is one support account and one mapping; the retry after restart returns the saved ID. Neither provisioning nor setup creates a binding. List is denied with no grants and with only the account’s VM role; after P receives the use grant, List returns only Blue’s VM.

### FR-3: Enforce permissions

#### TC-FR3-01: Scope project visibility and object IDs

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Filter for vm-a and vm-hidden with a page size of one. Verify a total of one. Get vm-a in A, then request vm-hidden, vm-b and a nonexistent VM by ID through the same A context.
**Expected:** Only vm-a is returned. Both out-of-scope IDs produce the same status and non-disclosing error as the nonexistent ID, with no resource data.

#### TC-FR3-02: Separate staffing authority from resource authority

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Give P ordinary VM rights but no use grant for SA-A. Try List and Get in A and an unknown tenant. Grant use in A and retry both reads. Remove SA-A’s viewer role and retry again.
**Expected:** Initial denials disclose no tenant details. Both reads succeed only while both grants exist.

#### TC-FR3-03: Reject ambiguous targets

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** Omit, repeat or send an invalid selector on both delegated routes. Try a conflicting gateway metadata alias, access review tenant and CLI `--tenant`.
**Expected:** REST returns 400 and gRPC returns InvalidArgument. The CLI rejects conflicting flags. No ordinary request runs.

#### TC-FR3-04: Check provider identity separately from VM permission

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. With SA-A’s viewer role unchanged, try List as a provider user with only a Blue use grant, then as a provider admin with only `impersonate`. Try a tenant-local role or an ordinary RPC wildcard instead of the explicit provider grant. Send P’s name or SA-A’s ID in metadata; neither substitutes for the caller’s identity.
2. Confirm P can List in A and B with both grants. Remove P’s last provider binding granting `impersonate`. Without renewing the login or deleting either use grant, repeat both Lists and the List access review in A. Have the other authorized user list A as a control. Restore P’s provider binding and repeat P’s calls.
3. Try as a Tenant Admin with ordinary VM List but no trusted provider identity. Use TC-FR3-14 for real login checks.

**Expected:** Neither permission alone, a tenant-local binding nor an RPC wildcard authorizes impersonation. With both grants and a VM role, P sees only the permitted VMs. On revocation both Lists immediately return PermissionDenied/403, the review reports false, and the other authorized provider user still succeeds. Restoring the provider binding restores P’s scoped access. None of the untrusted callers receives data.

#### TC-FR3-05: Disabled delegation does not fall back to ordinary access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** On a single-release deployment with delegation disabled, use a credential that can list through the ordinary endpoint. Request a delegated list in A.
**Expected:** The client reports failure and never retries through the ordinary endpoint. It also rejects a simulated success without a matching tenant confirmation.

#### TC-FR3-06: Grant lookup failure denies access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** After a successful List, fail the provider, use grant, account state and role lookups individually in an isolated fixture. Repeat over gRPC and REST.
**Expected:** The healthy call returns vm-a. Each store failure returns Unavailable (HTTP 503) and no VM data. No request is retried on the ordinary endpoint.

#### TC-FR3-07: Pin the support account and projects by ID

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. List A as P. Delete SA-A; create an ordinary account of the same name. Retry during deletion and after recreation without changing P’s grant. Try granting use of the ordinary account, then of SA-B, in A. Remove the same-name fixture, run explicit setup again, and bind the viewer role to the new support account. Retry before and after granting P use of its new ID.
2. In a fresh fixture, replace Blue (P’s only granted project in A) with a new project of the same name and put a VM in it. Retry List and Get with the old grant, then explicitly update the grant to the new project ID and retry.

**Expected:** The initial read returns vm-a. Neither account replacement nor a cross-tenant account permits access; both attempted grants are rejected. Access resumes only after explicit setup and a grant for the new support account ID. The replacement project is invisible until explicitly granted by its new ID.

#### TC-FR3-08: VM delegation does not expose the Secrets API

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** P can read a fixture Secret through the ordinary API. With a viewer role on SA-A, call VM List, VM Get, Secrets/Get, console tickets and streaming methods where available on the delegated routes.
**Expected:** List returns only vm-a and Get succeeds for vm-a. Neither delegated transport returns a secret, ticket or stream or falls back to ordinary access.

#### TC-FR3-09: Write within one project

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. As a viewer, try creating vm-new in Blue. Add `compute-instance-editor` and retry without a project, then with Blue and `metadata.tenant=tenant-b` while acting for A. Check each result through the ordinary tenant APIs.
2. Create vm-new in Blue. Save its version, set `metadata.labels.env` to `test`, then try moving it to Red. Retry the label update with `lock=true`, the saved version and value `stale`.
3. Delete vm-new. Revoke the editor role, then Get and try to delete vm-a.

**Expected:** The first three creates return `PermissionDenied`; neither tenant lists vm-new. After the valid create, Get shows A, Blue and SA-A’s ID as creator. The move returns `PermissionDenied` and the stale update returns `Aborted`. Get still shows the same owner, creator and `env=test`. After deletion, Get returns `NotFound` or a deletion timestamp. The viewer can Get vm-a but Delete returns `PermissionDenied` and vm-a remains active.

#### TC-FR3-10: Reject foreign dependencies

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. As a VM editor in A, create a VM using B’s private image by ID, by name with tenant B, falsely marked shared, then as a template default. Retry with an eligible shared image.
2. As a volume editor in A, create a volume using a block tier backed by B’s private backend. Retry with a shared backend. After each attempt, check the requested name through A’s ordinary API.

**Expected:** Direct foreign image references return `InvalidArgument` naming `disk_image`; the template default returns `NotFound`. The tier resolver returns `dao.ErrNotFound` and no provider for B’s backend. After each rejection, List by name returns zero VMs or volumes. For shared dependencies, Get returns the chosen `spec.disk_image.id` or `spec.storage_tier` in A’s Blue project. Neither editor gains permission to modify the dependency.

#### TC-FR3-11: Enforce VM power policy

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Request Start, Restart and Stop as an editor. Try a restart while halted, a catalog-locked strategy change and an update after revocation.
**Expected:** Valid updates persist the requested strategy or restart timestamp. Rejected updates leave it unchanged. Audit outcomes match the calls.

#### TC-FR3-12: Enforce workload roles (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Try each workload with only the VM editor role. Then grant its viewer role. Before adding the editor role, List and Get a Blue object and attempt Create, Update and Delete. As editor, create in Blue and Red, update twice using the original version, then delete.
**Expected:** The VM role grants nothing here. Viewer List and Get succeed only in Blue; all three writes return PermissionDenied. Each editor can also write in Blue. Red stays hidden and stale updates return Aborted, even for an initial version of zero.

| Workload | Expected result |
|---|---|
| Volume | `volume-editor` permits creation with a shared storage tier. |
| Cluster | `cluster-editor` permits creation with an eligible template and version. |
| Bare metal instance | `bare-metal-instance-editor` permits creation with a shared template and image. |

#### TC-FR3-13: Use the generic CLI for writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

**Steps:** With an editor grant, run `osac create -f` with an explicit project, then `osac edit` and `osac delete`. Pass `--as-tenant tenant-a` each time. Inspect the result through the tenant API.
**Expected:** Only A’s selected project changes. The edit sends the original version and changed fields. Saved tenant and project settings stay unchanged.

#### TC-FR3-14: Verify provider identity with real Keycloak logins

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. On an isolated deployment, sign in as P through the configured interactive client. Use the trusted issuer, `osac-api` audience and provider group. Repeat the REST List from TC-FR1-01.
2. Keep P’s grants unchanged. Repeat with fresh Keycloak logins, varying one condition at a time: untrusted issuer, missing API audience, different client or missing provider group. Also try a service-account token. Use real realms and clients, not locally signed test tokens.
3. Restore P’s original login settings and repeat the control.

**Expected:** Both controls return 200 and only vm-a. An untrusted issuer or invalid audience fails authentication (401). A valid API login with the wrong client, group or identity type fails delegation (403). No rejected call returns VM data.

### FR-4: Keep identity and audit

#### TC-FR4-01: Show two views of each audited call

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:**
1. With healthy audit delivery, have P list VMs in A, try a denied write, then create and delete a VM with the editor role. Remove SA-B’s viewer role but keep P’s use grant and try Get in B. Have a second provider admin whose home tenant is A list A with their own grant for SA-A, then try an unverified target.
2. Make an ordinary VM List without delegation. Query `AuditRecords.List` as Tenant Admin A, Tenant Admin B and a platform auditor. Poll by request ID for up to one minute. Compare actor filters, totals and single-item pages.

**Expected:**

| Reader | What the audit API returns |
|---|---|
| Tenant Admin A | Only A’s verified completions labeled “Cloud Provider Admin,” including the denied write. No individual identity, account ID or identifying creator metadata. |
| Tenant Admin B | B’s denied VM Get with the same generic label; no individual identity. |
| Authorized provider auditor | A `PENDING` request and completion per authenticated delegated call, with distinct event IDs, one request ID and the human identity. Only verified completions include the target and account. The two A reads identify different humans using SA-A. |

Neither tenant can read the other’s records or recover an identity through filters, counts or paging, even when the actor’s home tenant is A. No extra tenant record is stored. The unverified target exposes nothing to tenants. The ordinary call is not labeled as delegated.

#### TC-FR4-02: Audit publication failure does not change the API result

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** Stall the fixture broker and fill the publisher queue. List A’s VMs, revoke the viewer binding and Get vm-a with the same login. Keep grant lookup healthy. Count RPC attempts by request ID from receipt through queue drain, including requests denied before the handler.
**Expected:** List succeeds, Get returns PermissionDenied and the drop counter increases. Each request ID has exactly one attempt.

#### TC-FR4-03: Require audit capture for writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** With an editor grant and delegation enabled, start without the audit producer. Try a read, a write and a write preview. Repeat with the producer enabled.
**Expected:** Without the producer, reads work but writes are unavailable and cannot receive a positive preview. With it, authorized writes succeed.

### FR-5: Switch correctly

#### TC-FR5-03: Use the CLI target for access reviews

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** With A saved, remove SA-B’s viewer binding. Run `osac can-i get computeinstances --as-tenant tenant-b` and check for `no` with exit status 1. Try Get on vm-b in B, then switch back to A and verify vm-a is still visible.
**Expected:** The CLI identifies B and reports that Get is not permitted there. The direct B read also denies access, without falling back to SA-A or P’s ordinary permissions.

## Gaps

### Requirement Coverage Gaps

Review the API/CLI instructions in `fulfillment-service/docs/AUTH.md` against the [design](design.md). No separate documentation task is assigned. All five in-scope requirements have planned checks.

### Interface Change Coverage Gaps

The deployed workflow uses the CLI and REST for reads and gRPC for writes. The execution matrix identifies unverified cases. The tests check API results, not the full workload lifecycle.

### Provider UI follow-up (out of scope)

The [PRD](prd.md#out-of-scope) defers IC-3. Reserve TC-FR5-01 (discard stale results and edits)
and TC-FR5-02 (refresh permissions on switch) for a separate UI plan. Neither is an acceptance
check here. The future Browser profile is deployed E2E owned by [QE]. [OSAC-7130] covers
UI design only; no implementation or QE task is assigned.

## Summary

| Metric | Count |
|---|---|
| Test case IDs | 28 |
| Total scenarios | 30 |
| Critical | 26 |
| High | 4 |
| Medium | 0 |
| Low | 0 |
| Automated (planned) | 30 |
| Manual | 0 |
| Behavioral requirements | 5 / 5 |
| Interface changes | 4 / 5 |
