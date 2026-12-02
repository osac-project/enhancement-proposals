# Test plan — Managed DNS names for ExternalIP allocations

## Overview

- **Feature** — [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). Design task [OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159).
- **Total test cases** — 23 executions across 19 scenario IDs. Each domain-move variant, allocation mode and BIND9 handoff timing counts separately.
- **Planned coverage** — 6 of 6 [PRD decisions](clarifications.md) and 7 of 7 design interfaces (IC-1–IC-7). The PRD uses D1–D6 as its identifiers.
- **Execution status** — Proposed coverage. The initial deployment qualifies **Infoblox as the record store**, using the latest supported GA Red Hat Operator selected for the release. Record both image digests. No release lab run is claimed here.

### Authoritative publication check

Routine CI and Infoblox qualification both require an independent publication check. From a runner with access to the intended view, poll the authoritative server once the name and expected allocation address are available. Pass publication only when the A record set contains exactly that IPv4 and the ownership TXT matches the expected publisher and allocation-specific Service. Derive those expectations from the allocation and selected source. Run this check even when the customer interfaces continue to show Publication requested.

QE leads Infoblox qualification as a manual release exercise and also queries the permitted outside client's normal resolver. QE may script the checks and attach their output to the qualification report. If the lab or view is unavailable, mark the run blocked. If a reachable authority still has missing, extra, wrong or foreign data at the deadline, fail publication and save the last observed values. A timeout, SERVFAIL or answer from the wrong view cannot establish successful cleanup.

Poll for final outcomes within the suite's configured test deadline. Capture last observations on timeout. A test deadline bounds the run and sets no product SLA. Record the actual identity of the replacement and a separate unrelated control. An identical IPv4 alone cannot distinguish them.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-D1-01 | Enable publication for one tenant | IC-1, IC-2, IC-3, IC-6, IC-7 | high |
| TC-D1-02 | Reconcile existing and new eligible allocations | IC-2, IC-3, IC-4 | critical |
| TC-D2-01 | Assign stable names across projects and tenants | IC-3, IC-4 | high |
| TC-D2-02 | Arbitrate simultaneous claims and retry the loser | IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D3-01 | Publish independently and preserve other records under the same suffix | IC-3, IC-4 | critical |
| TC-D3-02 | Deny unauthorized publication sources | IC-4 | critical |
| TC-D4-01 | Keep a reservation's DNS across detachment and moves | IC-3, IC-4 | critical |
| TC-D4-02 | Converge after outage, re-enable and same-name/IP reuse | IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-03 | Move between accessible publication domains | IC-1, IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-04 | Retain old-zone cleanup and reject stranding configuration | IC-1, IC-2, IC-5, IC-6, IC-7 | critical |
| TC-D4-05 | Replay stale work after controller restart | IC-4, IC-5 | critical |
| TC-D4-06 | Upgrade with existing reservations and drain before rollback | IC-2, IC-3, IC-4, IC-5 | high |
| TC-D5-01 | Enforce tenant and provider reads and writes | IC-2, IC-3, IC-5, IC-6, IC-7 | critical |
| TC-D5-02 | Distinguish submission from publisher health and confirmation | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-03 | Preserve foreign ownership and show the submitted request | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-04 | Find failed or outstanding work after release | IC-3, IC-5, IC-6, IC-7 | high |
| TC-D6-01 | Qualify private Infoblox publication and release | IC-1, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D6-02 | Prove the provider writes and cleans up in the intended view | IC-1, IC-4 | critical |
| TC-D6-03 | Verify publication, handoff and cleanup against authoritative BIND9 in routine CI | IC-4 | high |

## Execution matrix

Each case names its execution rows below. DEV owns unit, Envtest, component integration and contract tests. QE owns deployed E2E journeys. Automated means scriptable with the specified environment. Manual entries require a controlled operator action, lab change or release decision. All case additions below are proposed.

| Row and owner | Tier and boundary | Suite and execution from the indicated directory | Real dependencies, doubles and omissions |
|---|---|---|---|
| DB · Fulfillment DEV | Component integration. Atomic claims, snapshots, restart and handoff (D2, D4, IC-3–5). | Extend `internal/servers` in `fulfillment-service/`. Run `ginkgo run --timeout 10m internal/servers` with a container runtime. | In-process servers and real PostgreSQL testcontainer. Controlled identities and clients. No deployed publisher. |
| API · Fulfillment/proto/CLI DEV | Component integration. Tenant isolation, domain lifecycle, diagnostics and status across authenticated APIs and CLI (D1, D4, D5, IC-1–3, 5, 6). | Extend `fulfillment-service/it/it_external_ip_test.go`. From repo root run `make -C proto generate lint` for schema changes, then `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` after dev infra setup. | Generated public bindings, deployed Fulfillment, PostgreSQL, identity, hub and CLI. Explicitly seed trusted observation fixtures for status tests. Provider networking disabled in this suite. |
| HUB · OSAC operator DEV | Envtest. Work CRD, Service admission, revision ordering, UID preconditions and field ownership (D1–D5, IC-3–5). | Extend `osac-operator/internal/controller/suite_test.go` with DNS work cases. From `osac-operator/` run `make test`. | Real API server/etcd. Controllers driven in-process. Stub Fulfillment feedback and publisher conditions. No provider apply or runtime Service-account authorization proof. |
| KIND · OSAC operator DEV | Component integration. Installed watches, namespace restrictions and source authorization (D3, D4, IC-4). | Extend `osac-operator/test/integration/networking_rbac_test.go` and cleanup coverage. From `osac-operator/` deploy current image, CRDs, roles and chosen admission control to dedicated Kind, then `make integration-tests`. | Real controllers, API server, scoped identities and authorization rules. Use the release's publisher RBAC for access checks. Provider and real publisher omitted. |
| VITEST · console DEV | Unit, IC-7. Render tenant settings and Disabled (TC-D1-01), proposed names and conflict reasons (TC-D2-02), role-specific controls (TC-D5-01), submission and health labels (TC-D5-02), and cleanup details (TC-D5-04). | From `osac-ui/` run `pnpm --filter @osac/app-frontend run test` after installing workspace dependencies. Extend `libs/ui-components/src/components/ExternalIp/ExternalIpListPage.test.tsx`; add proposed cases alongside the tenant settings and diagnostics components. | Real React components and field mapping with a mock Connect transport. Supply role and resource fixtures for rendering. |
| BROWSER · console QE | E2E, IC-7. Check settings before allocation (TC-D1-01), conflict and lifecycle displays (TC-D2-02, TC-D4-01, TC-D4-04), role-scoped access, status and filtering (TC-D5-01–04), and each qualification status (TC-D6-01). | From `osac-ui/` run `pnpm --filter @osac/playwright exec playwright test --project=external-ip`. Extend the existing create, list and isolation specs under `apps/e2e-tests/src/networking/`. Set `OSAC_UI_BASE_URL`, install the browser and supply the case's test identities and pool. | Live browser, SPA, proxy, Keycloak and Fulfillment. Use actual roles and server responses for authorization. For allocation journeys use a networking-enabled deployment; the VM suite owns numeric-IP connectivity and the DNS runner owns authoritative checks. |
| BIND · networking DEV | Contract. Source → publisher → authoritative DNS, including replacement ownership (D4, D6, IC-4). | Proposed isolated harness `tests/contract/externalip-dns/`. Proposed repo-root target `make -C tests/contract/externalip-dns test-bind`. Use the [authoritative publication check](#authoritative-publication-check). Requires BIND9, DNS tools, TSIG and allowed AXFR in the test zone. | Real BIND and reconciliation/registry code from the matching operand revision. In-memory Kubernetes source and RFC 2136 provider. No WAPI, shipped Operator deployment, or outside-client network. |
| VM · networking QE | E2E. Manual reservations, VM reservations, tenant policy, recovery and moves. Covers D1–D6 through the real interfaces in each case. | Extend the complete ordered `tests/e2e/networking/vmaas/test_vmaas_networking.py` suite. From repo root run `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py`. | Deployed OSAC, Kubernetes, auth, database, VM, real networking manager/AAP and usable IPv4 pool. Use the GA Operator, zone and permitted external client for the [authoritative publication check](#authoritative-publication-check) and outside resolution. No provider mocks. |
| BM · networking QE | E2E. Standalone bare-metal automatic ExternalIP and release (TC-D1-02, TC-D6-01, IC-3, IC-4). | Extend `tests/e2e/networking/bmaas/test_external_ip_ownership.py`. Its existing test reserves an IP directly. Add a standalone instance with automatic external access and observe the allocation through instance creation and deletion. From repo root run `uv run pytest -n 0 tests/e2e/networking/bmaas/test_external_ip_ownership.py`. | BMaaS/Netris profile, private API and hub access, a free IPv4 /30, and an available bare-metal host. Run real provisioning, AAP, Fulfillment and the configured publisher. For qualification use the [authoritative publication check](#authoritative-publication-check) in the Infoblox lab. |
| DNS · infrastructure / QE | E2E qualification and independent oracle. Private view, authoritative ownership, outside resolution and release (D3–D6, IC-1, 3–5). | Run the VM/BM commands and lab procedures in the case. For the [authoritative publication check](#authoritative-publication-check), run `dig @<authority> <fqdn> A +norecurse` and query the publisher's prefixed TXT name similarly. From the permitted outside client run `dig <fqdn> A`. | Real Infoblox, private-zone DNS, scoped publisher and authorized test access. Keep negative responses, ownership, view controls and client network in the qualification record. No runtime OSAC DNS query. |
| UPGRADE · deployment QE | E2E. Existing data, client/server skew and rollback (TC-D4-06, IC-2–5). | Follow the manual release-pair procedure in TC-D4-06 on a disposable installation. Run the two CLI binaries against the indicated API endpoint from the QE host, from any directory. | Real persisted allocations, migrations, hub controllers, publisher and DNS. QE records the baseline and candidate versions and digests before the run. Release artifacts and the lab are outstanding prerequisites. |

The [OSAC testing policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md) defines these tiers. The Infoblox lab, BIND contract target and DNS-specific test selectors are not established CI coverage. Infrastructure/QE own the lab prerequisite under the [design handoff](https://redhat.atlassian.net/browse/OSAC-6159). At decomposition, assign the BIND9 harness to networking development and private Infoblox lab provisioning to infrastructure/QE. Both dedicated tickets are currently unassigned.

## Test Cases

### D1 — Tenant enablement and eligible allocations

#### TC-D1-01: Enable publication for one tenant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-6, IC-7 | high | automated |

**Execution:** API, VITEST, BROWSER, VM. **Preconditions:** Two tenants share an offering. Both start without allocations. Use an authorized infrastructure admin and two permitted test suffixes, one for tenant A and one that will stay unused. For the VM and browser steps, enable provider networking and prepare a routable pool and a tenant B guest with SSH access. Tenant B's DNS naming stays disabled.

##### Steps

1. Through the authenticated domain API, Create a domain for each suffix. Get each by its returned ID and List both. Delete the unused domain, then Get its ID and List again.
2. Read both tenant settings, assign the remaining domain to A, then enable A. Read settings through each authorized interface.
3. Attempt to enable B with an unknown domain ID. Attempt to register a suffix whose ownership TXT name would exceed DNS limits.
4. On the VM deployment reserve an IPv4 for B, attach it to the test guest and run the suite's external SSH check against that numeric address. Read that reservation in the deployed console. In Vitest render the same Disabled response from a fixture.

##### Expected Results

- Before deletion, Get and List return both IDs with the registered zone, suffix, authority/view and publisher reference. After deletion, Get on the unused ID returns `NotFound` and List contains only the surviving ID of the two.
- A shows enabled and its assigned domain. B remains disabled. An absent domain reference prevents enablement. The malformed domain returns InvalidArgument.
- The guest answers at the reserved IPv4 with the expected SSH host key. The deployed console shows Disabled on that allocation. The unit fixture renders the same label.

#### TC-D1-02: Reconcile existing and new eligible allocations

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4 | critical | automated |

**Execution:** API, VM, BM. **Preconditions:** Seed a detached reservation, VM and standalone bare-metal automatic allocations, a cluster endpoint and a system default NAT allocation. Use trusted workload metadata.

##### Steps

1. Enable naming, then add another independent reservation. Include privately routed and internet-routable addresses in the test pool configuration.
2. Read the returned names and inspect the selected hub Services. Compare their targets to the addresses on each eligible allocation.

##### Expected Results

- Both address classes use the chosen suffix. Eligible allocations from before and after enablement receive their own names. Automatic names start with the workload name.
- The cluster endpoint and system NAT allocation receive no ExternalIP publication Service. Compare cluster endpoint names and addresses with their original values.

### D2 — Stable names and first claim

#### TC-D2-01: Assign stable names across projects and tenants

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | high | automated |

**Execution:** DB, HUB. **Preconditions:** Use the same readable name in two tenants and in sibling projects named engineering/dev and finance/dev. Create two differently named reservations concurrently in one previously unused tenant/project pair. Create a reservation named `payments-ledger-eu-west-build-000001-abcdefghijklmnopqrstuvwxyz` (63 characters, with a hyphen at position 37).

##### Steps

1. Read the assigned FQDNs, repeat reconciliation, and compare a restarted controller's assignments for those same allocations.
2. Compare the middle label on the two concurrent reservations. In the DB suite, force one token candidate for a new scope to collide with an existing token and repeat assignment with a fresh candidate. Check the 63-character resource name, shortened first label and full ownership TXT wire name.

##### Expected Results

- The two reservations in one tenant/project share a single persisted token and middle label. Different tenants and full project paths receive distinct tokens, including after the forced token collision and restart. The discriminator omits literal tenant/project names. The readable part of a short name is unchanged.
- For the original 63-character `name`, `hashlib.sha256(name.encode("utf-8")).hexdigest()[:10]` returns `8e77a94eaf`. This suffix shortens the readable label. The tenant/project scope token is stored separately. The first label is exactly `payments-ledger-eu-west-build-000001-8e77a94eaf` before and after restart. The complete TXT name fits the DNS wire limit. The stored resource name still equals the original 63-character input.

#### TC-D2-02: Arbitrate simultaneous claims and retry the loser

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** DB, HUB, VM, VITEST, BROWSER, DNS. **Preconditions:** Create a VM and an independent reservation with the same readable name in one project and suffix. Arrange concurrent assignment.

##### Steps

1. Read both proposed FQDNs. Inspect the Services selected by the publisher. Restart reconciliation and repeat the reads.
2. Release the winner, allow retirement and handoff, then check the waiting allocation through the API, CLI and UI.
3. In the DB suite, submit concurrent claim requests with the same normalized FQDN, different allocation owners and two registrations for the same suffix in different views. Move the winning owner’s publication to the other view, then replay its old withdrawal.

##### Expected Results

- Both show the same proposed FQDN. One claimant keeps the name and the other reports Failed with a name conflict. Only the winner supplies a target.
- The waiting allocation retains its usable IP and requests its original FQDN. Final DNS contains its address alone and its ownership TXT identifies its source.
- PostgreSQL admits one active owner across the two views. The same owner retains its claim through the view move. The saved withdrawal still names the former view and work ID, and replay preserves the destination work and claim.

### D3 — Coexistence and ownership

#### TC-D3-01: Publish independently and preserve other records under the same suffix

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | critical | automated |

**Execution:** VM, DNS. **Preconditions:** Enable only ExternalIP naming. Seed a separately owned A/TXT pair with the same readable first label under another subdomain of the test suffix. Include existing CaaS API and wildcard application records as controls.

##### Steps

1. Create and release a named VM allocation. Read the original control records before, during and after the lifecycle.
2. Compare the ExternalIP name layout with the reserved external scope label in the design.

##### Expected Results

- The permitted client resolves the allocation to its reserved IP while it exists. The CaaS controls retain their original values and owners.
- The allocation’s name uses `ext-<scope>`. Publication and withdrawal leave the same-readable-name control’s A/TXT intact.

#### TC-D3-02: Deny unauthorized publication sources

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Execution:** HUB, KIND. **Preconditions:** Use the deployment's configured security controls and an unprivileged identity with permission to create an ordinary Service in another watched namespace.

##### Steps

1. Try to create a matching publication Service and to add the reserved selector label to an existing Service. Attempt to modify an OSAC-owned source.
2. Create a normal unselected Service. Reconcile a real OSAC source using the controller identity.

##### Expected Results

- Unauthorized writes that would select or modify a publication source are denied. The ordinary Service is admitted and stays unselected.
- The OSAC controller can create its labeled source. The Red Hat publisher can read it. The tenant cannot read provider credentials.

### D4 — Allocation lifetime, cleanup and recovery

#### TC-D4-01: Keep a reservation's DNS across detachment and moves

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | critical | automated |

**Execution:** VM, DNS, API, BROWSER. **Preconditions:** Use a named reservation and two VMs. Record the allocation ID, FQDN, address and source identity before first attachment.

##### Steps

1. Attach to VM A, detach, then attach to VM B. Read allocation status after each operation and query from the permitted client.
2. Release the reservation after removing its last attachment. Query the authority for its A and ownership TXT.

##### Expected Results

- The allocation's name, IP and ownership remain constant through the move. The UI and CLI still show the detached reservation.
- Release eventually removes its records from the intended authority. A cached client answer can persist for its remaining TTL.

#### TC-D4-02: Converge after outage, re-enable and same-name/IP reuse

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** VM, DNS. **Preconditions:** Use an isolated zone, one reusable address and controlled provider access. Record the old Service identity, a surviving allocation's FQDN and a foreign sentinel.

##### Steps

1. Interrupt publisher access. Disable naming, release the old reservation, and reserve its name and exact address for a new allocation. Create another eligible allocation while disabled.
2. Re-enable the same suffix and restart the OSAC controller with old cleanup outstanding. Restore access. Allow the old work and current sources to reconcile.
3. Record the replacement's distinct Service name. Query the authoritative A and TXT in the selected Infoblox view until they match the replacement or the test deadline expires.

##### Expected Results

- The A set contains exactly the reused IPv4 and the TXT identifies the expected publisher and replacement Service. A TXT still naming the retired Service at the deadline fails the handoff even if the address resolves. Obsolete names are gone. The survivor regains its original name, and the newly eligible allocation resolves.
- The foreign sentinel and other tenants' records retain their values. The test judges the replacement at convergence. Record an observed transient loss for D4 review. Impose no atomic-delete protocol.

#### TC-D4-03: Move between accessible publication domains

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | high | automated |

**Execution:** VM, DNS. **Preconditions:** Both domains are reachable. Use an attached allocation and controls in the old and new domains.

##### Steps

1. Change the domain under the same tenant settings. Retain the old publisher's access. Wait for reconciliation and authoritative cleanup.
2. Compare allocation and attachment IDs, query the old and new names at authority, and query the new name from the permitted outside client.

##### Expected Results

- The new FQDN resolves to the original IP. Old owned A/TXT records disappear. Control records and attachment IDs remain unchanged.

| Variation | Additional action or expected outcome |
|---|---|
| Move within one zone | New suffix in the same zone serves the new name. |
| Move between zones | The new zone serves the new name. The former zone drops the old name. |

#### TC-D4-04: Retain old-zone cleanup and reject stranding configuration

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** API, VM, BROWSER, DNS. **Preconditions:** Keep the destination accessible. Block access to the former authority. Save the former binding, FQDN and work ID.

##### Steps

1. Move the tenant to the destination and release an affected allocation. List old-domain work through authorized CLI, API and console credentials.
2. Attempt to remove the old domain registration. Restore access. Record the authoritative outcomes and the runtime evidence available to close each operation.

##### Expected Results

- The work remains discoverable after release. The guarded removal returns FailedPrecondition and identifies affected names. There is no requirement to publish in the destination during the outage.
- After recovery the intended names converge and obsolete owned records disappear. Without a GA completion signal, the admin still sees unconfirmed cleanup. Record the resulting retirement limitation.

#### TC-D4-05: Replay stale work after controller restart

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Execution:** DB, HUB, KIND. **Preconditions:** Use two successive publication revisions, distinct Service identities and the same FQDN. Delay the old worker's delete and feedback.

##### Steps

1. Restart the controller after Service creation but before its feedback persists. Reconcile the work twice. Hand the claim to the successor and replay old feedback and deletion.
2. Read the current allocation and inspect the successor Service and the retired operation. In Envtest, compare the submitted DNSPublication owner reference to the expected ExternalIP kind and immutable ID. Attempt to change that owner on the existing work.

##### Expected Results

- The owner reference matches the trusted allocation. The hub rejects an owner change on existing work. Exactly one current selected source remains with the successor's target. Stale deletion cannot remove it. Old feedback cannot change its state, attachment, or address.
- Work remains associated with the former generation. This Kubernetes check leaves provider convergence to TC-D4-02.

#### TC-D4-06: Upgrade with existing reservations and drain before rollback

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-5 | high | manual |

**Execution:** UPGRADE. **Preconditions:** On a disposable deployment, select the supported pre-feature OSAC release as the baseline and the 0.6 build under test as the candidate. Record the package versions, CLI versions and image digests. Keep a database backup. With the baseline CLI and server, record the IDs and addresses of a detached reservation and an attached reservation, its attachment ID and target VM. Use these same records for every read.

##### Steps

1. Against the baseline server, describe both reservations with the candidate CLI. Check the existing fields and the unavailable DNS information.
2. Install the candidate schema, API, CRD and RBAC with naming disabled. Read both reservations with the baseline CLI against the candidate server. Finish the controller rollout. Read again with the candidate CLI, assign a registered test domain to the tenant, enable naming and verify both existing reservations receive an FQDN.
3. After the lab confirms publication, interrupt the publisher's provider access and disable naming. Read pending cleanup through the candidate API and try to delete the referenced domain. Restore publisher access and let cleanup reconcile.
4. Check the recorded work for both reservations. If the integration cannot confirm cleanup, retain the candidate deployment, work and domain. Record the downgrade as blocked. If the integration confirms drainage and the lab verifies authoritative removal, downgrade the disposable deployment to the recorded baseline packages using the existing database.
5. After a completed downgrade, read both allocations and the attachment with the baseline CLI against the baseline server. Compare the IDs, addresses and target VM to the saved values. Check that the detached reservation still has no attachment.

##### Expected Results

- The candidate CLI can read existing allocation fields on the baseline server and indicates DNS information is unavailable. The baseline CLI can read those fields on the candidate server. The candidate CLI shows Disabled before enablement and shows both assigned FQDNs after backfill.
- Domain deletion during pending cleanup returns FailedPrecondition. Record the blocked downgrade separately from the successful retention check. A completed downgrade passes only when both reservations and their original attachment state match the baseline snapshot.

### D5 — Role-scoped visibility and publication evidence

#### TC-D5-01: Enforce tenant and provider reads and writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** API, VITEST, BROWSER. **Preconditions:** Use distinct Tenant User, Tenant Admin, Cloud Provider Admin and Cloud Infrastructure Admin credentials. Create controls in a second tenant and project.

##### Steps

1. Exercise settings reads before first allocation and while disabled. Request another tenant's settings and allocation using known IDs and list filters.
2. In the API suite, try to update DNS settings as Tenant Admin, submit output-only DNS status, and list provider diagnostics as Tenant User. Repeat the authorized reads and writes through the CLI.
3. In Vitest, check which controls render for each role fixture. In Playwright, sign in as each real role. Open the settings and diagnostics views directly and apply the tenant filters. Verify the permitted reads and updates and check that denied access exposes no other tenant's data.

##### Expected Results

- Tenant Admin can read the owned tenant's assigned domain while disabled. Provider-authorized writes succeed. Unauthorized writes return PermissionDenied. Clients cannot set observed DNS status.
- Tenant-facing lists and views disclose no foreign allocations, settings, backend errors or cleanup. Provider actions and filters match the granted scope.

#### TC-D5-02: Distinguish submission from publisher health and confirmation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** HUB, API, VITEST, BROWSER, VM, DNS. **Preconditions:** Use a networking-enabled VM deployment and a dedicated test publisher. Prepare an SSH-reachable VM with an attached ExternalIP, a distinct name for a detached reservation, and an authorized authoritative DNS test client. Capture the publisher build, health conditions, attached address, attachment ID and guest host key.

##### Steps

1. With the publisher healthy, use the ordered VM suite's `_assert_external_ip_ssh` check from its permitted external path against the attached allocation's numeric IPv4. Verify the expected guest host key.
2. Block only the test publisher's connection to its DNS provider. Keep the VM ingress path and authoritative test client reachable. Create the detached reservation and wait for its selected Service. During the outage, repeat the numeric-IP SSH check against the same attached guest. Read both allocations through the API, CLI and deployed console.
3. Restore provider access. With the same detached allocation ID and Service, poll the authority for exactly its reserved IPv4 and its own ownership TXT. Compare the attached allocation and attachment IDs to the baseline.
4. Separately use the lab's fault control to hold the dedicated publisher's Pods unready. Capture the Operator's resulting health condition and compare the diagnostics with an OSAC claim conflict. Restore the Pods and check recovery. Use the observed condition as the fixture for HUB/API and Vitest. Record a missing condition as an unobserved shared failure.

##### Expected Results

- The detached Service establishes Publication requested. On a build without per-record feedback, an unreported provider failure leaves that status in place. The UI, CLI and API identify a reported publisher failure separately from an OSAC claim conflict.
- Both SSH probes reach the same guest and verify its host key. The attached IPv4 and attachment ID stay the same. After recovery, the authoritative A and TXT identify the original detached allocation. [VM ingress check](https://github.com/osac-project/osac/blob/cb8e5da9d/tests/e2e/networking/vmaas/test_vmaas_networking.py#L1653-L1679)

#### TC-D5-03: Preserve foreign ownership and show the submitted request

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** VM, DNS, BROWSER. **Preconditions:** Use the 0.6 Service publisher with a healthy reported condition, an isolated FQDN, and a DNS test identity that can seed and remove fixture records in the selected view.

##### Steps

1. Seed an A record containing the expected IPv4 and a TXT with a different publisher owner. Request the same name. After source submission and a publisher pass, read the allocation through the UI, CLI and API and query the authoritative A and TXT.
2. Remove the foreign A/TXT through its owner. With the same request in place, wait for the allocation’s own A/TXT. Delete that pair through the test identity, let the publisher restore it, then repeat the DNS and runtime checks.

##### Expected Results

- While the foreign records exist, the authoritative A and TXT retain their original values. After the fixture owner releases them and after the later deletion, the authoritative A and TXT converge to the allocation’s exact IPv4, publisher and Service.
- After successful submission, all three interfaces show `Publication requested` during the foreign conflict and after both recoveries. A matching IPv4, publisher health or a successful lab lookup cannot promote the runtime state to `Published`. TC-D2-02 separately verifies an OSAC-detected competing claim.

#### TC-D5-04: Find failed or outstanding work after release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-5, IC-6, IC-7 | high | automated |

**Execution:** API, VITEST, BROWSER. **Preconditions:** Seed work for two tenants and two zones, including a former zone, a source failure and a released allocation.

##### Steps

1. Filter the diagnostics by tenant, zone and FQDN after deleting the allocation. Inspect work details with provider credentials.
2. Compare returned IDs, reasons and former-domain data across CLI, public API and the provider console.

##### Expected Results

- The matching old work identifies its former tenant, zone and FQDN. Release does not remove the diagnostic. Source failure and cleanup awaiting confirmation have distinct reasons.
- All three interfaces return the same matching work. Tenant credentials cannot enumerate that provider inventory.

### D6 — Release qualification in a private zone

#### TC-D6-01: Qualify private Infoblox publication and release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-4, IC-6, IC-7 | critical | manual |

**Execution:** VM, BM, DNS, BROWSER. QE initiates the lab run, reviews the evidence for each allocation mode and records the result. **Preconditions:** Provision the GA Red Hat Operator, a private Infoblox zone and a permitted outside test client. Enable only ExternalIP naming. Seed an unrelated control.

##### Steps

1. Inspect the installed `ExternalDNS` resource. Verify that `spec.source.service.serviceType` includes `ClusterIP`, the selector matches OSAC's label, and the publisher allows hostname annotations.
2. Create each allocation through its normal OSAC workflow below. Read its name and reserved IPv4. Poll Infoblox DNS directly for the A and ownership TXT using the publication check above.
3. Resolve the FQDN through the outside client's normal resolver. Capture the customer-visible status independently. Exercise the specified release and poll the authority for removal. Check the unrelated control.

##### Expected Results

- Each FQDN resolves externally to its own IPv4 address. Authority shows the expected owner/source, then removes its A/TXT on release and preserves the control.
- Record four results per row. The UI, CLI and API must show `Publication requested` after submission. The authoritative A/TXT, outside-client resolution, and authoritative cleanup must each pass independently.

| Variation | Additional action or expected outcome |
|---|---|
| Independent reservation | Resolve before first attachment and again with an attached VM lacking guest DNS access. Detach and release. |
| Automatic VM | Name starts with the VM resource name. Delete the VM and verify its automatic allocation and records are released. |
| Automatic standalone bare metal | Name starts with the bare-metal instance name. Delete the instance and verify its automatic allocation and records are released. |

#### TC-D6-02: Prove the provider writes and cleans up in the intended view

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | critical | manual |

**Execution:** DNS, VM. **Preconditions:** The DNS admin identifies the grid's default view and intended private zone. Set independent sentinels in another view serving the same zone name.

##### Steps

1. Capture the configured zone reference and publisher identity. Create, update the desired source through normal allocation lifecycle, then withdraw it.
2. Query both views from verified vantage points through creation and cleanup. Record the default view's actual name and the result for each control.

##### Expected Results

- All owned changes occur in the intended view. Other-view sentinels keep their values and ownership. An ambiguous view or a changed sentinel fails qualification.
- If the deployment requires a named view unavailable in the chosen GA build, record the configuration as unqualified.

#### TC-D6-03: Verify publication, handoff and cleanup against authoritative BIND9 in routine CI

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Execution:** BIND. **Preconditions:** Provision a disposable BIND9 zone supporting TSIG-signed RFC 2136 and zone transfers. Configure the pinned publisher's Service source to select `ClusterIP` and OSAC's label and to accept hostname annotations. Use distinct Service names for the original and replacement allocations.

##### Steps

1. For each timing below, start with a fresh FQDN absent at BIND and an unrelated control that resolves. Publish the original headless Service with an explicit IPv4. Query BIND for the exact A set, publisher and original Service in the TXT.
2. Delete the original Service. Create the replacement with the same hostname, IPv4 and publisher according to the timing below. Hold all other DNS inputs constant.
3. Run reconciliation and poll BIND until the exact IPv4 and replacement TXT match or the test deadline expires. Save the last A and TXT for each timing.
4. Withdraw the replacement, reconcile, and check authoritative absence of the A and TXT. Query the unrelated control again.

| Variation | Publisher timing |
|---|---|
| Publisher sees the withdrawal | Reconcile with neither Service present. Verify authoritative absence of both records before creating the replacement. |
| Publisher sees only the replacement at its next pass | Delete and create between publisher passes. Resume reconciliation with only the replacement present. |

##### Expected Results

- Both timings require exactly the reserved IPv4 and a TXT identifying the publisher and the replacement Service. A retired Service identity at the deadline fails the handoff.
- After final withdrawal, BIND returns authoritative negative answers for the A and TXT. The unrelated control retains its original address.

## Gaps

### Requirement Coverage Gaps

All six decisions have planned test cases. TC-D5-02/03 check the approved 0.6 submission status against both successful DNS publication and provider-side failures. TC-D6-01 requires independent DNS evidence for each allocation mode. Per-record publisher results and runtime drift reporting remain future coverage once a supported release exposes them.

D4's manual Infoblox case measures final ownership after delayed cleanup. In the local BIND9 experiment, the pinned publisher transferred ownership when it reconciled the withdrawal first. With only the replacement visible at its next pass, three reconciliations retained the retired Service in the TXT and the correct IPv4 in the A record. That timing did not meet the handoff criterion. The deployed Infoblox result is still outstanding. [Publisher update decision](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

### Interface Change Coverage Gaps

All seven proposed interfaces have planned cases. Source selection has local BIND evidence. Existing Infoblox tests used a mock WAPI connector. Neither establishes the full direct-write lifecycle on the deployment. Record the GA build, domain/view, outside-client location, fixture ownership, results and blocked assertions before claiming qualification.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 23 |
| Critical | 15 |
| High | 8 |
| Medium | 0 |
| Low | 0 |
| Automated | 15 |
| Manual | 8 |
| Requirements with planned test cases | 6 / 6 |
| Interface changes with planned test cases | 7 / 7 |
