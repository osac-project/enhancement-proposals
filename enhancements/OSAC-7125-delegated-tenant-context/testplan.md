# Testplan — OSAC-7125

## Overview

Feature: delegated tenant context for Cloud Provider Admins. The PRD uses named bullets; FR-1 through FR-5 below are local references to the five behavioral bullets in order. The Test bullet is delivered by this plan; Document is reviewed as a deliverable, not counted as runtime behavior.

23 proposed automated cases; 5/5 behavioral requirements and 5/5 interface changes covered. None executed. API/CLI and audit are the first slice; the browser cases cover the deferred UI.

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
| TC-FR4-01 | Attribute both allowed and denied reads | IC-4 | critical |
| TC-FR4-02 | Audit publication failure does not change the API result | IC-4 | critical |
| TC-FR5-01 | Discard an old response on UI switch | IC-3 | critical |
| TC-FR5-02 | Refresh tenant-scoped permission previews | IC-3 | high |
| TC-FR5-03 | Use the CLI target for access reviews | IC-2 | high |

## Test Cases

Common fixture: P signs in with a trusted provider identity, has `impersonate` through a provider binding in `system`, and has no human `User` in A or B. Explicitly set up each tenant’s recorded support account (SA-A, SA-B). A grantor authorized to delegate VM access binds List/Get to each account and grants P its use by account and project ID. P may see vm-a in A and vm-b in B, but not vm-hidden in another project in A. A second authorized user has their own provider binding and use grant. No separate tenant approval is required. Cases below override only the grants or fixtures they name.

Run requests with the original human credential, never an account secret. Use fresh grants and a separate CLI home for each case. The provider capability, account-use bindings, a bindable least-privilege VM role and project enforcement are prerequisites, not capabilities assumed to exist today.

**Where to implement** (existing patterns, not delegation coverage):

- **API and CLI:** Extend Fulfillment’s Ginkgo integration suite. Follow [it_role_binding_authorization_test.go](https://github.com/osac-project/osac/blob/46531b8c4/fulfillment-service/it/it_role_binding_authorization_test.go) for identity setup and token/connection helpers; send assertions through the public endpoint as the test user, not the setup admin. Use `tool.NewCLIHomeDir`, `tool.LoginCLI` and `tool.RunCLI` from [it_cli_auth_test.go](https://github.com/osac-project/osac/blob/46531b8c4/fulfillment-service/it/it_cli_auth_test.go) to check stdout, stderr and exit status separately.
- **Browser:** Follow the Playwright login and `openVmsPage` pattern in [lifecycle.vm.spec.ts](https://github.com/osac-project/osac/blob/46531b8c4/osac-ui/apps/e2e-tests/src/vmaas/lifecycle.vm.spec.ts) with P’s provider credentials. For the switch race, hold A’s List response with Playwright request routing *after* fetching it through the real proxy; release it only after B is displayed.
- **Outages:** Inject failures only in isolated component fixtures (TC-FR3-06 and TC-FR4-02). No shared database or Kafka outage is required.

### Execution matrix

All rows are **planned, not run**. Each profile specifies the tier, owner, working directory, command and dependencies. The suites exist; the delegation scenarios and fault fixtures are proposed.

| Profile | Tier / work owner | Suite, command and prerequisites |
|---|---|---|
| API / CLI | Component integration · Fulfillment DEV | From `fulfillment-service`, [run the deployed suite](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/fulfillment-service/AGENTS.md): `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. Extend the API and CLI suites linked above on an isolated Kind deployment with real Fulfillment, gateway, identity provider and PostgreSQL. Seed VM records; no guest, infrastructure provider or UI required. Audit-view assertions additionally require healthy audit delivery and storage. |
| DB | Component integration · Fulfillment DEV | From `fulfillment-service`: `go test ./internal/servers`. Extend the service-account and RoleBinding server suites with real PostgreSQL/testcontainers and isolated transactions; control provisioning readiness, restart and injected persisted state locally. No deployed Keycloak controller or workload provider. Requires a container runtime. |
| RPC fault | Component integration · Fulfillment DEV | Proposed loopback gRPC/gateway fixture in `fulfillment-service/internal/auth`; from `fulfillment-service`: `go test ./internal/auth`. Use real interceptors, authorization and HTTP status translation with a test identity and deterministic store/publisher doubles. Fail one lookup at a time; no deployed IdP, database or broker. |
| Audit fault | Component integration · Fulfillment DEV | Extend `internal/servers/event_publisher_test.go`; from `fulfillment-service`: `go test ./internal/servers`. Use an in-process RPC server, real nonblocking enqueue and drop counter; pause the consumer, stub broker delivery and keep authorization healthy. No broker outage. |
| Browser | E2E · UI QE (deferred) | From `osac-ui`, use the [Playwright harness](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/osac-ui/apps/e2e-tests/README.md). Proposed command after registering the new spec/project: `pnpm --filter @osac/playwright exec playwright test --project=delegated-tenant`. Requires Chromium, deployed UI, proxy, IdP, Fulfillment and two populated tenants. Delay a real response only for the race case. |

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
| TC-FR3-08 | API | VM List does not expose Get or Secrets. |
| TC-FR4-01 | API | Real provider and tenant audit queries, filters and counts. |
| TC-FR4-02 | Audit fault | Publisher failure preserves allowed and denied RPC outcomes. |
| TC-FR5-01 | Browser | Late result from the old tenant is discarded. |
| TC-FR5-02 | Browser | Switching tenant refreshes permission previews. |
| TC-FR5-03 | CLI / API | CLI preview and direct Get use the selected tenant. |

### FR-1: Choose tenant

#### TC-FR1-01: Native gRPC and REST select A

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Using the delegated endpoint, list compute instances as P in A, first with gRPC metadata and then with the REST header.
**Expected:** Both responses have total 1 and contain only vm-a. Neither the count nor the items include vm-b or vm-hidden.

#### TC-FR1-02: CLI selection is visible and temporary

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** With B saved, list compute instances with the proposed --as-tenant A and machine-readable output; then display the saved tenant.
**Expected:** The invocation identifies A on stderr, stdout parses and contains vm-a only, and the saved tenant remains B.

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

**Steps:** Keep P’s use grants for both accounts. Start with no VM binding on SA-A and a VM-reader binding on SA-B. List A, bind VM-reader to SA-A and list A again, then remove that binding. With the same login, list A and then B.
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
1. Start with no grants in A. In one administrative CLI invocation, request both P’s use of SA-A in Blue (vm-a) and the VM List-only binding for SA-A. Inspect the bindings. Request only a use grant for a second admin in Blue, then inspect the bindings again. As each admin, list VMs in A and try to Get vm-a.
2. Delete P’s use binding by its returned `object.id`. With the same logins, list A as each admin, then list B as P.
3. Recreate P’s use binding for SA-A in Blue. With P’s original login, list A again.

**Expected:** The first invocation creates two bindings; the second adds only the new admin’s use grant, leaving SA-A’s VM binding unchanged. Both admins list only vm-a; neither can Get it. After revocation, P’s A List returns PermissionDenied/403, the other admin still lists vm-a, and P still lists vm-b in B. After restoration, P’s A List returns only vm-a, not vm-hidden.

#### TC-FR2-04: Permission to use an account does not confer grant authority

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:**
1. A tenant grantor grants P use of SA-A (List only) and grants use to a provider user with no grant-management role. As that user on the management API, try to grant use to someone else, widen the project scope, revoke P’s grant or bind VM Get to SA-A.
2. As a binding reader without grant administration, Get the use binding and List filtered by its subject. As a caller with `RoleBindings.Create` but no authority to delegate VM List in Blue, try to grant use there. As a grantor authorized only for Blue, try to extend the grant to another project.
3. An authorized provider grantor deletes P’s use grant without tenant sign-off. Repeat delegated List as P.

**Expected:** Unauthorized writes return PermissionDenied without changing the grants. The reader receives no use-grant details or matching count. Both authorized grantors succeed. P’s next delegated List in A is denied.

#### TC-FR2-05: Validate account-use bindings before storing them

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:** Exercise public Create and private validation with an untrusted issuer, missing subject, inactive account, ordinary automation account, or empty, wildcard, unknown or other-tenant project scope. Try name-only references. On a valid use binding, send a masked Update adding `spec.role` or changing `serviceAccount.id`. Finally replace only `projects` with a reference by ID to another authorized project in A.
**Expected:** Invalid candidates return InvalidArgument and leave no new or altered grant. The valid Update changes only the project list; the next delegated List sees only the new project. No ordinary VM permission or Keycloak role is assigned to P.

#### TC-FR2-06: Combine projects for one account without choosing between accounts

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:** Give P two use bindings for SA-A: Blue, and Blue plus Red. Both projects contain a VM. List, delete the second binding and List again. Give a separate automation account VM Get and try Get as P with only List on SA-A. In an isolated store fixture, inject a conflicting use grant for that automation account (normal writes reject it). Repeat List with both account IDs present and again with only the wrong ID.
**Expected:** P initially sees both projects, then only Blue. The automation role never gives P Get. Both inconsistent store states deny List without returning data; Fulfillment neither selects an arbitrary account nor substitutes the automation account for the recorded support account.

#### TC-FR2-07: Create one support account on explicit setup without granting access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

**Steps:**
1. Start with a new tenant, a VM in Blue and no support account or grants. As P, select the tenant and request VM List. As the grantor, inspect accounts and bindings. In a separate control tenant, create an ordinary account named `provider-support` without the setup flag, then request support-account setup there.
2. In the component fixture, fail the setup transaction after inserting the account but before recording its ID. Check both tables from a new transaction, then clear the fault.
3. In the new tenant, hold the account provisioner and issue two authorized setup requests concurrently. Drop the creator’s response after commit; save the ID from the other request. Restart Fulfillment against the same database and retry setup. Inspect accounts and bindings while pending. Release the provisioner, wait for `READY`, inspect again and retry VM List as P.
4. Explicitly bind VM List to the account and retry List as P. Then grant P use of that account in Blue and retry with the same login.

**Expected:** Selecting the tenant and requesting List create nothing. Control-tenant setup returns `AlreadyExists` without adopting its ordinary account. In the new tenant, the failed transaction leaves no account or mapping. After commit there is one support account and one mapping; the retry after restart returns the saved ID. Neither provisioning nor setup creates a binding. List is denied with no grants and with only the account’s VM role; after P receives the use grant, List returns only Blue’s VM.

### FR-3: Enforce permissions

#### TC-FR3-01: Scope project visibility and object IDs

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Get vm-a in A, then request vm-hidden, vm-b and a nonexistent VM by ID through the same A context.
**Expected:** Only vm-a is returned. Both out-of-scope IDs produce the same status and non-disclosing error as the nonexistent ID, with no resource data.

#### TC-FR3-02: Separate staffing authority from resource authority

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Give P system staffing rights and ordinary VM List/Get, but no permission to use SA-A. Give SA-A VM List only. Try delegated List in A and an unknown tenant. Then create P’s account-use binding for SA-A, with no other approval step. Retry delegated List and Get in A with the same login.
**Expected:** The initial requests return PermissionDenied/403 without tenant details. With the use grant, List returns vm-a immediately; Get is still denied despite P’s ordinary Get permission.

#### TC-FR3-03: Reject ambiguous targets

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** Omit the selector on the delegated REST route and on native VM List at the delegated gRPC port. Also send conflicting REST header and gateway metadata values.
**Expected:** REST returns 400 and gRPC returns InvalidArgument; none returns data or falls back to ordinary VM List.

#### TC-FR3-04: Check provider identity separately from VM permission

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. With SA-A’s VM List role unchanged, try List as a provider user with only a Blue use grant, then as a provider admin with only `impersonate`. Try a tenant-local role or an ordinary RPC wildcard instead of the explicit provider grant. Send P’s name or SA-A’s ID in metadata; neither substitutes for the caller’s identity.
2. Confirm P can List in A and B with both grants. Remove P’s last provider binding granting `impersonate`. Without renewing the login or deleting either use grant, repeat both Lists and the List access review in A. Have the other authorized user list A as a control. Restore P’s provider binding and repeat P’s calls.
3. Try as a Tenant Admin with ordinary VM List but no trusted provider identity. Inspect the audit result with a healthy publisher.

**Expected:** Neither permission alone, a tenant-local binding nor an RPC wildcard authorizes impersonation. With both grants and a VM role, P sees only the permitted VMs. On revocation both Lists immediately return PermissionDenied/403, the review reports false, and the other authorized provider user still succeeds. Restoring the provider binding restores P’s scoped access. The Tenant Admin receives no data and is not attributed to a Cloud Provider Admin.

#### TC-FR3-05: Disabled delegation does not fall back to ordinary access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** On a single-release deployment with delegation disabled, use a credential that can list through the ordinary endpoint. Request a delegated list in A.
**Expected:** The client reports unavailable/unsupported, never returns the ordinary list and never issues a second request to the ordinary endpoint.

#### TC-FR3-06: Grant lookup failure denies access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** List VMs in A as P. In a test-local server, inject a grant store following the `stubStore.err` pattern in [resolver_test.go](https://github.com/osac-project/osac/blob/46531b8c4/fulfillment-service/internal/authz/resolver_test.go). After a successful control List, make the provider permission lookup, the tenant account-use lookup and the account’s VM grant lookup fail one at a time. Keep the credential, VM handler and audit publisher healthy. Repeat List through the delegated RPC and its REST mapping; follow the interceptor construction pattern in [grpc_authz_interceptor_test.go](https://github.com/osac-project/osac/blob/46531b8c4/fulfillment-service/internal/auth/grpc_authz_interceptor_test.go).
**Expected:** The healthy call returns vm-a. Each store failure returns Unavailable (HTTP 503) and no VM data. No request is retried on the ordinary endpoint.

#### TC-FR3-07: Pin the support account and projects by ID

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:**
1. List A as P. Delete SA-A; give a new ordinary account of the same name VM List. Retry during deletion and after recreation without changing P’s grant. Try granting use of the ordinary account, then of SA-B, in A. Remove the same-name fixture, run explicit setup again, and bind VM List to the new support account. Retry before and after granting P use of its new ID.
2. In a fresh fixture, replace Blue (P’s only granted project in A) with a new project of the same name and put a VM in it. Retry List and Get with the old grant, then explicitly update the grant to the new project ID and retry.

**Expected:** The initial read returns vm-a. Neither account replacement nor a cross-tenant account permits access; both attempted grants are rejected. Access resumes only after explicit setup and a grant for the new support account ID. The replacement project is invisible until explicitly granted by its new ID.

#### TC-FR3-08: VM delegation does not expose the Secrets API

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** P can read a fixture Secret through the ordinary API. With a VM List-only role on SA-A, call VM List, VM Get and Secrets/Get directly on the delegated REST and gRPC routes, using P’s human credential throughout.
**Expected:** List returns only vm-a; VM Get is PermissionDenied/403. Neither delegated transport serves Secrets/Get, returns secret data, or forwards the call to an ordinary endpoint. This case does not change the ordinary API’s secret policy.

### FR-4: Keep identity and audit

#### TC-FR4-01: Attribute both allowed and denied reads

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:**
1. With healthy audit delivery, perform an allowed delegated VM List in A and a denied VM Get in B as P. In B, P may use SA-B but SA-B lacks Get. Have a second verified provider admin whose actor tenant is A list A using their own grant for SA-A, then attempt a call with an unverified target selector.
2. Make an ordinary VM List as an automation account with its own VM role and no delegation. Query `AuditRecords.List` as Tenant Admin A, Tenant Admin B and a reader with platform audit permission. Poll by request ID for up to 30 seconds in the healthy fixture; report missing delegated entries on timeout. Inspect API responses, not just UI labels. The timeout is a test bound, not a delivery guarantee.

**Expected:**

| Reader | What the audit API returns |
|---|---|
| Tenant Admin A | Both A reads labeled “Cloud Provider Admin”; neither identifies the individual or exposes the account ID. |
| Tenant Admin B | B’s denied VM Get with the same generic label; no individual identity. |
| Authorized provider auditor | Each completion identifies the human, method and outcome. For verified targets, it also identifies the tenant and resolved account: the two A reads show different humans using SA-A, and the B denial shows P using SA-B. Only these verified-target records share a request ID with a tenant entry. The unverified-target attempt has a provider record only, with no verified target or effective account. |

Neither tenant can read the other’s entry or recover either actor’s identity by request ID, actor filter or result count, even for the admin whose actor tenant is A. No tenant entry is created from the unverified selector, and the ordinary automation request produces no “Cloud Provider Admin” entry.

#### TC-FR4-02: Audit publication failure does not change the API result

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Steps:** With delegation enabled, let P use SA-A and give SA-A List but not Get in A. In a test-local publisher, use a one-slot queue with its drain paused and its slot already filled. Record the drop counter, list A’s VMs, then attempt to Get vm-a with the same login. Keep grant lookup healthy. Use the real non-blocking enqueue and counter; the paused drain is a proposed test fixture, not a deployment setting.
**Expected:** List still returns only authorized VMs, Get still returns PermissionDenied, and the audit drop count increases. Missing audit records during this failure are permitted; neither call is retried on the ordinary endpoint.

### FR-5: Switch correctly

#### TC-FR5-01: Discard an old response on UI switch

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

**Steps:** Delay the response for A and switch to B while it is outstanding. Release the A response after B loads.
**Expected:** The header says B, vm-b is shown and vm-a never appears under B.

#### TC-FR5-02: Refresh tenant-scoped permission previews

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

**Steps:** Grant Get only to SA-A and List to both accounts. Open A, then switch to B and inspect the available VM actions.
**Expected:** The UI does not present A’s Get decision as an allowance in B; B’s access review reports false for Get.

#### TC-FR5-03: Use the CLI target for access reviews

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** With A saved, grant Get only to SA-A. Run can-i for Get with delegated target B, then attempt a delegated Get of vm-b in B.
**Expected:** The CLI identifies B and reports that Get is not permitted there. The direct B read also denies access, without falling back to SA-A or P’s ordinary permissions.

## Gaps

### Requirement Coverage Gaps

The documentation deliverable needs maintainer review of the provider permission, the two tenant grants and API/CLI usage. UI documentation and browser cases follow the UI implementation. The VM List/Get slice does not establish mutation or stream coverage. Setup and read cases depend on the provider capability, support-account mapping, assignment ceilings and project-scoped grants. The audit case checks the tenant-visible result, not the storage representation.

### Interface Change Coverage Gaps

All five proposed interfaces have cases. The two RBAC examples depend on the proposed account-use spec and a bindable VM List-only role. Confirm routing names and OSAC-63 field names with their owners; the tenant-facing identity restriction is independent of those names.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 23 |
| Critical | 18 |
| High | 5 |
| Medium | 0 |
| Low | 0 |
| Automated (planned) | 23 |
| Manual | 0 |
| Behavioral requirements | 5 / 5 |
| Interface changes | 5 / 5 |
