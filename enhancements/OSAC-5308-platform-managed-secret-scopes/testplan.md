# Testplan — OSAC-5308

## Overview

Platform-managed Secrets use a hidden `system` project in each regular tenant. The plan has 15 scenarios and 21 cases, including seven Secret type cases. All five behavioral requirements and seven interface changes have planned checks. [PRD](prd.md), [Design](design.md), [Clarification log](clarifications.md)

## Test Case Index

| ID | Scenario | IC | Priority |
| --- | --- | --- | --- |
| TC-R1Q1-01 | Manage each supported Secret type | IC-1 | critical |
| TC-R1Q1-02 | Provision and reserve the hidden project | IC-1 | high |
| TC-R1Q1-03 | Preserve the three existing scopes | IC-1 | high |
| TC-R1Q2-01 | Limit controller management to explicitly authorized identities | IC-1, IC-2 | critical |
| TC-R1Q2-02 | Resolve a protected storage Secret by name | IC-2 | critical |
| TC-R1Q3-01 | Hide the project and its contents | IC-1 | critical |
| TC-R1Q3-02 | Suppress hidden-project watch events | IC-3 | high |
| TC-R1Q3-03 | Redact references and preserve them on update | IC-3 | critical |
| TC-R1Q3-04 | Prove platform-only access to the tenant Vault mount | IC-7 | critical |
| TC-R1Q4-01 | Delete the tenant's hidden project and Vault data | IC-4, IC-7 | critical |
| TC-R1Q4-02 | Keep offboarding pending after cleanup fails | IC-4, IC-7 | critical |
| TC-R1Q4-03 | Prevent a protected write from surviving tenant deletion | IC-4 | high |
| TC-R1Q5-01 | Manage protected Secrets through the private REST API | IC-1 | high |
| TC-R1Q5-02 | Manage protected Secrets through the CLI | IC-5 | high |
| TC-R1Q5-03 | Manage protected Secrets through the web console | IC-6 | critical |

## Test Cases

### R1.Q1 — Four scopes and existing type policy

#### TC-R1Q1-01 — Manage each supported Secret type

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

##### Steps

1. As a provider admin, create each Vault-backed type in `acme/system` through private Secrets Create and read it by ID.
2. Update the data with an explicit field mask, read it again, then delete it.

##### Expected Results

Create returns tenant `acme` and project `system`. Get returns the fixture value. Get after Delete returns `NotFound`.

| Type | Data fixture | Update result |
| --- | --- | --- |
| Opaque | `fixture=first` | Get returns `fixture=second`. |
| Pull secret | `.dockerconfigjson` with synthetic registry credential JSON | Get returns the replacement bytes. |
| Kubeconfig | `kubeconfig` with a synthetic kubeconfig | Get returns the replacement bytes. |
| User data | `userdata` with a cloud-init fixture | Update returns `InvalidArgument`. Get returns the original bytes. |
| Value | `value=first` | Get returns `value=second`. |
| SSH public key | `public_key` with a generated test public key | Get returns the replacement public key. |
| Service-account credential | `client_secret` with a synthetic value | Get returns the replacement bytes. |

#### TC-R1Q1-02 — Provision and reserve the hidden project

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Steps.** Run provisioning twice for a new tenant and an existing tenant. Repeat with a pre-existing ordinary `system` project. Try to set or clear `admin.osac.openshift.io/platform-owned` through public Project requests and through the private API as a caller other than the provisioner. As a tenant admin, try to claim the reserved name, modify the provisioned project, or grant membership to it. Try to change a protected Secret's tenant or project and to create a duplicate name in the same project.

**Expected.** The platform provisions one annotated hidden project per eligible tenant. An existing project with that name blocks activation for its tenant and keeps its existing visibility. Attempts to forge or clear the annotation are rejected. Tenant claims and mutations are rejected and grant no access. Moving the Secret is rejected, a duplicate returns `AlreadyExists`, and the same name can be used in an ordinary project.

#### TC-R1Q1-03 — Preserve the three existing scopes

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Steps.** With a pre-feature client, read ordinary tenant Secrets, shared metadata, and a global `system` Secret as a provider admin. Use an existing shared template with a shared pull Secret.

**Expected.** Ordinary Secrets keep their tenant/project access. Tenant callers can list allowed shared metadata, with shared values restricted to platform callers. Provider-admin public reads of the global Secret still work. The existing shared template resolves its pull Secret.

### R1.Q2 — Controller access and tenant-bound resolution

#### TC-R1Q2-01 — Limit controller management to explicitly authorized identities

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1, IC-2 | critical | automated |

**Steps.** Give the configured Fulfillment controller permission to create, list, read, update, and delete a synthetic Secret in `acme/system` through private RPCs. Repeat with an identity lacking the grant. Attempt to use the Secret for a consuming resource owned by another tenant.

**Expected.** The granted controller completes the workflow. The ungranted caller receives `PermissionDenied`. A cross-tenant use is rejected before Secret data is fetched.

#### TC-R1Q2-02 — Resolve a protected storage Secret by name

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | automated |

**Steps.** In tenants A and B, create `system/vast-east` with distinct synthetic values. In A's ordinary `storage` project create another Secret of the same name. Resolve a full reference to project `system` and name `vast-east` for a resource in A, then repeat for B. Try A's lookup with an explicit B tenant selector, a missing name, and A's ordinary local reference.

**Expected.** Each full lookup finds exactly one Secret for the consuming resource's tenant and reads its value by the returned ID. Cross-tenant and missing targets fail without a value. The ordinary local reference still resolves within `storage`.

### R1.Q3 — Protected metadata, values, and references

#### TC-R1Q3-01 — Hide the project and its contents

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

**Steps.** As the owning Tenant Admin, a Tenant User, a managed service account, and a second tenant user, try Project and Secret List (including `limit=0`, positive pages, and name/project filters), Get, Update, and Delete against a hidden project and its Secret. Use a service-account credential in the hidden project and an ordinary credential as a control. Try private RPCs with the tenant identities.

**Expected.** Tenant lists and totals omit the project and its Secrets. Direct accesses by ID match an absent object where the caller has the verb. Private RPCs deny tenant identities. The owning Tenant Admin can still read the ordinary service-account credential.

#### TC-R1Q3-02 — Suppress hidden-project watch events

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3 | high | automated |

**Steps.** Start an authenticated tenant Watch. Create a hidden project in a provisionable test tenant and create, update, and delete a protected Secret. Send ordinary project and Secret controls in the watched partition. Include a built-in `system` tenant control.

**Expected.** Within 30 seconds of the final visible operation, Watch delivers the ordinary controls in broker order. It emits no hidden-project or protected Secret payload or identifier.

#### TC-R1Q3-03 — Redact references and preserve them on update

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | automated |

**Steps.** Seed a tenant-readable resource with a protected full reference. Compare public Get, List, an exact reference-ID filter, and public event projection for references to the hidden project and the built-in `system` tenant. Round-trip the empty reference in a public label update. Try public attachment by protected name and ID. Through the private path, try a same-owner authorized change, a cross-tenant change, a wrong type or lifecycle state, and an ungranted destination change. Fail the target lookup during projection when identifiers are insufficient.

**Expected.** The public reference remains present with empty identifying fields. The exact-ID filter returns zero results and a zero total. Label updates keep the stored canonical reference. Public attachment fails like an unknown target. Only an eligible authorized private update changes the reference or its destination. A failed lookup withholds the affected response or event.

#### TC-R1Q3-04 — Prove platform-only access to the tenant Vault mount

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-7 | critical | automated |

**Steps.** Create a Vault-backed Secret in A's hidden project. Verify the existing `system/<name>` key path and data through Fulfillment's Vault role. Try direct Vault authentication and key listing with a tenant identity and test the permitted platform roles.

**Expected.** The Fulfillment role can fetch the fixture and list its key. Tenant identities gain neither a usable mount credential nor key names or values. The enabled deployment grants ordinary mount access only to authorized platform identities.

### R1.Q4 — Offboarding removes protected values before completion

#### TC-R1Q4-01 — Delete the tenant's hidden project and Vault data

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-4, IC-7 | critical | automated |

**Steps.** Create protected Secrets with the same name in tenants A and B. Seed a synthetic orphan and a historical version in A's Vault namespace. Delete A. Poll every second for up to five minutes, then check the project, Secret inventory, and namespace.

**Expected.** A's project and Secret records disappear before A completes deletion. Its Vault namespace is absent, including the orphan and old version. B and a global control Secret return their original values.

#### TC-R1Q4-02 — Keep offboarding pending after cleanup fails

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-4, IC-7 | critical | automated |

**Steps.** In the isolated OpenBao fixture, deny namespace removal. Delete A, observe the actual denial, and poll A every second for 15 seconds. Restore the grant and let reconciliation retry.

**Expected.** Tenant deletion stays pending during the denial. Within five minutes of restoring the grant, tenant Get returns `NotFound` and A's Vault namespace is absent. Restore the test policy in teardown on every exit.

#### TC-R1Q4-03 — Prevent a protected write from surviving tenant deletion

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-4 | high | automated |

**Steps.** Use concurrent clients and a server barrier to order protected Create or Update against tenant Delete. Once the Vault settlement behavior is confirmed, delay an accepted write past the caller's timeout in the deployed fixture.

**Expected.** A write begun after deletion starts returns `FailedPrecondition`. An earlier write can leave no protected data once deletion completes. Completion waits for project cleanup and verified namespace removal.

### R1.Q5 — Provider-admin workflows

#### TC-R1Q5-01 — Manage protected Secrets through the private REST API

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Steps.** POST synthetic Secrets to `/api/private/v1/secrets` under `acme/system` and a second tenant's `system`. List with `this.metadata.tenant` and `this.metadata.project` filters. PATCH Acme's value with an explicit mask, GET it, and DELETE it.

**Expected.** List returns the selected owner's Secret metadata without its value. Get returns the replacement bytes. Deleting Acme's Secret leaves the other owner's Secret available.

#### TC-R1Q5-02 — Manage protected Secrets through the CLI

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-5 | high | automated |

**Steps.** In a private admin session, select tenant `acme` and project `system`, create a synthetic Secret, then list by tenant/project and describe, get, edit, and delete it. As a tenant user, Get another protected Secret by ID.

**Expected.** The admin sees the owner and project and reads the value only through an authorized detail operation. Edit changes the value and Delete removes the Secret. Tenant Get returns `NotFound` without identifying details.

#### TC-R1Q5-03 — Manage protected Secrets through the web console

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-6 | critical | automated |

**Steps.** As provider admin, select tenant A and its `system` project. Create, filter, open, edit, and delete a synthetic Secret. Before deleting it, sign in as A's Tenant Admin and try its list and captured detail link. In a UI unit case, render an empty reference.

**Expected.** The admin sees the selected owner and project and can manage the Secret. The tenant list omits the Secret and the captured link shows the usual unavailable state. The unit case shows **Configured** without a link or identifier.

## Execution and Boundaries

These are planned checks. Commands run from the `osac` checkout or the stated component directory. [Integration test policy](https://github.com/osac-project/osac/blob/6c883aa9f/docs/INTEGRATION-TESTING.md)

| Owner | Cases | Tier and execution |
| --- | --- | --- |
| Fulfillment [DEV] | TC-R1Q1-02, TC-R1Q2-02, TC-R1Q3-03, TC-R1Q4-03 | Component integration with real PostgreSQL and controlled Vault/identity inputs. From `fulfillment-service/`, run `ginkgo run --timeout 10m internal/servers`. Extend Project, Secret, generic mapper, and event tests. Use a proposed protected-reference fixture. Projection passes a synthetic event to the public event handler. |
| Fulfillment [DEV] | TC-R1Q1-01–03, TC-R1Q2-01–02, TC-R1Q3-01–02, TC-R1Q5-01–02 | Deployed component integration. Run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` after `make -C osac-installer install-infra PLATFORM=kind PROFILE=dev NS=osac`. Use real Fulfillment, PostgreSQL, Keycloak, OpenBao, and the CLI binary where applicable. Extend `it_public_secrets_test.go` and the CLI harness. Use real Kafka and a proposed Watch fixture. |
| Fulfillment [DEV] | TC-R1Q3-04, TC-R1Q4-01–03 | The same deployed suite with the tenant lifecycle tests and proposed policy/failure fixture. Use real OpenBao, PostgreSQL, and reconcilers. A temporary fixture policy change injects the namespace deletion failure. The late-write probe depends on the settlement check. |
| Web console [UI] | TC-R1Q5-03 display subcase | Unit. Run `pnpm --filter @osac/app-frontend run test` from `osac-ui/`. Extend the shared detail tests with a mocked Connect transport. |
| Web console [QE] | TC-R1Q5-03 browser subcase | E2E against a real browser, console, proxy, Keycloak, Fulfillment, PostgreSQL, and OpenBao. Add the proposed spec at `apps/e2e-tests/src/generic/secret-scopes.spec.ts`, register the project, then run `pnpm --filter @osac/playwright exec playwright test --project=secret-scopes --workers=1` from `osac-ui/`. Use real provider and tenant identities and remove test-owned Secrets in teardown. |

## Gaps

- Core owns the proposed protected-reference, Watch, and Vault policy fixtures and the timed-out-write check. The named CaaS consumer is follow-up work. The server and UI separately check reference redaction and **Configured** until a deployed resource fixture is available.
- The console team owns the proposed browser project. The four-scope permission matrix and admin workflow are tracked as documentation.

## Summary

| Metric | Count |
| --- | --- |
| Total test cases | 21 |
| Critical | 15 |
| High | 6 |
| Medium or low | 0 |
| Automated | 21 |
| Manual | 0 |
| Requirements with test cases | 5 / 5 |
| Interface changes with test cases | 7 / 7 |
