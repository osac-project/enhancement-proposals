# Testplan — OSAC-7125

## Overview

Feature: delegated tenant context for Cloud Provider Admins. The PRD uses named bullets; FR-1 through FR-5 below are local references to the five behavioral bullets in order. The Test bullet is delivered by this plan; Document is reviewed as a deliverable, not counted as runtime behavior.

31 planned scenarios (29 IDs) cover all five behavioral requirements and all five [interfaces](design.md#api-and-access-changes). Counts describe planned coverage, not completed runs. Browser cases cover the deferred UI.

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
| TC-FR4-01 | Show two views of each audited call | IC-4 | critical |
| TC-FR4-02 | Audit publication failure does not change the API result | IC-4 | critical |
| TC-FR4-03 | Require audit capture for writes | IC-4 | critical |
| TC-FR5-01 | Discard an old response on UI switch | IC-3 | critical |
| TC-FR5-02 | Refresh tenant-scoped permission previews | IC-3 | high |
| TC-FR5-03 | Use the CLI target for access reviews | IC-2 | high |

## Test Cases

Common fixture: P signs in with a trusted provider identity, has `impersonate` through a provider binding in `system`, and has no human `User` in A or B. Explicitly set up each tenant’s recorded support account (SA-A, SA-B). A grantor authorized to delegate VM access binds List/Get to each account and grants P its use by account and project ID. P may see vm-a in A and vm-b in B, but not vm-hidden in another project in A. A second authorized user has their own provider binding and use grant. No separate tenant approval is required. Cases below override only the grants or fixtures they name.

A and B are `tenant-a` and `tenant-b`. In A, Blue contains vm-a and Red contains vm-hidden. Only Blue is granted. Use `compute-instance-viewer` for VM List/Get. Run requests with the original human credential, never an account secret. Use fresh grants, a separate CLI home and verified TLS for each case. Run ordinary controls with and without `--tenant`.

### Execution matrix

Use isolated fixtures for failures. Enable the audit producer and consumer unless a case states otherwise.

| Profile | Tier / work owner | Suite, command and prerequisites |
|---|---|---|
| API / CLI | Component integration · Fulfillment DEV | From `fulfillment-service`, run `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` on an isolated deployment. `it/it_delegated_access_test.go` uses real provider authentication, the public gateway, PostgreSQL and audit delivery. |
| DB | Component integration · Fulfillment DEV | From `fulfillment-service`: `go test ./internal/servers ./internal/cmd/service/start/grpcserver` with a container runtime for PostgreSQL. Control readiness, persisted state and injected faults locally. |
| RPC fault | Component integration · Fulfillment DEV | In a local gRPC/gateway fixture, fail one authorization lookup at a time. Keep the identity provider, handler and audit publisher healthy. |
| Audit fault | Component integration · Fulfillment DEV | From `fulfillment-service`: `go test ./internal/servers/audit`. Use an isolated publisher and drop counter, not a broker outage. |
| Browser | E2E · UI QE (deferred) | Use the [Playwright harness](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/osac-ui/apps/e2e-tests/README.md) with the deployed UI, proxy, real sign-in and two populated tenants. |

| Case | Profile | Boundary to verify |
|---|---|---|
| TC-FR1-01 | API | Public gRPC and REST return the same scoped items and total. |
| TC-FR1-02 | CLI | Per-invocation selection, stderr, structured stdout and saved defaults. |
| TC-FR1-03 | API | Ordinary endpoint remains compatible. |
| TC-FR2-01 | API | Last account VM binding revoked; other tenant unaffected. |
| TC-FR2-02 | API | A remaining sufficient role binding still authorizes. |
| TC-FR2-03 | CLI / API | Configure once, add a second human, revoke and restore one human’s grant. |
| TC-FR2-04 | API | Tenant/provider grant administration, assignment ceiling and use-grant visibility. |
| TC-FR2-05 | API / DB | Public admission and private validation after applying update masks. |
| TC-FR2-06 | API / DB | Union for one support account; conflicting injected grants fail closed. |
| TC-FR2-07 | API / DB | Explicit setup and real provisioning; isolated rollback, concurrent create, lost reply and restart. |
| TC-FR3-01 | API | Direct Get does not reveal out-of-scope IDs. |
| TC-FR3-02 | API | Provider staffing and ordinary VM permissions cannot replace scoped use. |
| TC-FR3-03 | API | Missing or conflicting selectors rejected at transport ingress. |
| TC-FR3-04 | API | Provider identity, explicit capability, live revocation and permission previews. |
| TC-FR3-05 | CLI / API | Disabled listener/route never falls back to ordinary access. |
| TC-FR3-06 | RPC fault | Each authorization dependency outage yields 503, not data. |
| TC-FR3-07 | API | Account or project replacement must not inherit a grant by name. |
| TC-FR3-08 | API | VM reads do not expose Secrets, console tickets or streams. |
| TC-FR3-09 | API / DB | Only authorized VM writes persist in the selected project. |
| TC-FR3-10 | API / DB | Reject foreign private dependencies, including template defaults. |
| TC-FR3-11 | DB | Power updates respect grants, state and catalog restrictions. |
| TC-FR3-12 | DB | Check volume, cluster and bare metal roles independently. |
| TC-FR3-13 | CLI | Create, edit and delete use the selected tenant. |
| TC-FR4-01 | API | Real provider and tenant audit queries, filters and counts. |
| TC-FR4-02 | Audit fault | Publisher failure preserves allowed and denied RPC outcomes. |
| TC-FR4-03 | API / DB | Without an audit producer only reads are available. |
| TC-FR5-01 | Browser | Late result from the old tenant is discarded. |
| TC-FR5-02 | Browser | Switching tenant refreshes permission previews. |
| TC-FR5-03 | CLI / API | CLI preview and direct Get use the selected tenant. |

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

**Steps:** Give P two use bindings for SA-A: Blue, and Blue plus Red. List VMs. Remove the second grant and list again. Try assigning the viewer role to an automation account. In an isolated database, inject a use grant for that account alongside, then instead of, SA-A. Retry List each time.
**Expected:** P sees Blue and Red, then only Blue. The automation binding is rejected. Both inconsistent account selections deny access.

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
3. Try as a Tenant Admin with ordinary VM List but no trusted provider identity. Also try a service token, the wrong client and the wrong group.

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

**Steps:** Try creating a VM as a viewer. Add `compute-instance-editor`. Try creating without a project or for another tenant. Create in Blue, read back as the tenant and update labels. Try a project move and a stale version before deleting the VM. Revoke the editor and try deleting vm-a.
**Expected:** Only the valid changes persist. The creator is the support account ID. Ownership never changes. A stale locked update returns Aborted. After revocation the viewer can still read but cannot delete.

#### TC-FR3-10: Reject foreign dependencies

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** As a VM and volume editor, try B’s private disk image in A by ID, by name, marked as shared and through a template default. Retry with an eligible shared image. Try a volume tier backed by a private backend in B, then a shared backend.
**Expected:** Foreign references fail without creating a workload. The permitted shared dependencies succeed without granting access to change them.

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

**Steps:** Try each workload with only the VM editor role, then its own viewer and editor roles in turn. List and get objects, create in Blue and Red, update twice using the original version, then delete.
**Expected:** The VM role grants nothing here. Each viewer can only read in Blue. Each editor can also write in Blue. Red stays hidden and stale updates return Aborted, even for an initial version of zero.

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

**Steps:** Fill the isolated publisher queue and pause draining. As a viewer, list A’s VMs and try to delete vm-a. Keep grant lookup healthy.
**Expected:** The allowed request succeeds, the denied request stays denied and the drop counter increases. Neither request is replayed.

#### TC-FR4-03: Require audit capture for writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** With an editor grant and delegation enabled, start without the audit producer. Try a read, a write and a write preview. Repeat with the producer enabled.
**Expected:** Without the producer, reads work but writes are unavailable and cannot receive a positive preview. With it, authorized writes succeed.

### FR-5: Switch correctly

#### TC-FR5-01: Discard an old response on UI switch

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

**Steps:** Delay the response for A and switch to B while it is outstanding. Release the A response after B loads.
**Expected:** The header says B, vm-b is shown and vm-a never appears under B. Pending changes from A are never submitted in B.

#### TC-FR5-02: Refresh tenant-scoped permission previews

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

**Steps:** Remove SA-B’s viewer binding. Switch from A to B while permission checks are pending. Verify actions stay disabled until they finish.
**Expected:** The UI does not present A’s Get decision as an allowance in B; B’s access review reports false for Get.

#### TC-FR5-03: Use the CLI target for access reviews

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** With A saved, remove SA-B’s viewer binding. Run `osac can-i get computeinstances --as-tenant tenant-b` and check for `no` with exit status 1. Try Get on vm-b in B, then switch back to A and verify vm-a is still visible.
**Expected:** The CLI identifies B and reports that Get is not permitted there. The direct B read also denies access, without falling back to SA-A or P’s ordinary permissions.

## Gaps

### Requirement Coverage Gaps

The documentation deliverable needs maintainer review of the provider permission, the two tenant grants and API/CLI usage. UI documentation and browser cases follow the UI implementation.

### Interface Change Coverage Gaps

All five interfaces have planned checks. The deployed workflow uses the CLI and REST for reads and gRPC for writes. It checks API results, not the full workload lifecycle.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 31 |
| Critical | 26 |
| High | 5 |
| Medium | 0 |
| Low | 0 |
| Automated (planned) | 31 |
| Manual | 0 |
| Behavioral requirements | 5 / 5 |
| Interface changes | 5 / 5 |
