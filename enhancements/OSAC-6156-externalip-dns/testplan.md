# Test plan — Managed DNS names for ExternalIP allocations

## Overview

- **Feature** — [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). Design task [OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159).
- **Total test cases** — 24 executions across 20 scenario IDs. Each domain-move variant, allocation mode and BIND9 handoff timing counts separately.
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
| TC-D1-03 | Disable one tenant while another publishes in a separate zone | IC-1, IC-2, IC-3, IC-4 | critical |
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
| DNS · infrastructure / QE | E2E qualification and independent oracle. Two-tenant isolation, private view, authoritative ownership, outside resolution and release (D1, D3–D6, IC-1–5). | Run the VM/BM commands and lab procedures in the case. For the [authoritative publication check](#authoritative-publication-check), run `dig @<authority> <fqdn> A +norecurse` and query the publisher's prefixed TXT name similarly. From the permitted outside client run `dig <fqdn> A`. | Real Infoblox, private-zone DNS, scoped publisher and authorized test access. TC-D1-03 needs two zones and two publishers. Keep negative responses, ownership, view controls and client network in the qualification record. No runtime OSAC DNS query. |
| UPGRADE · deployment QE | E2E. Existing data, client/server skew and rollback (TC-D4-06, IC-2–5). | Follow the manual release-pair procedure in TC-D4-06 on a disposable installation. Run the two CLI binaries against the indicated API endpoint from the QE host, from any directory. | Real persisted allocations, migrations, hub controllers, publisher and DNS. QE records the baseline and candidate versions and digests before the run. Release artifacts and the lab are outstanding prerequisites. |

The [OSAC testing policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md) defines these tiers. The Infoblox lab, BIND contract target and DNS-specific test selectors are not established CI coverage. Infrastructure/QE own the lab prerequisite under the [design handoff](https://redhat.atlassian.net/browse/OSAC-6159). At decomposition, assign the BIND9 harness to networking development and private Infoblox lab provisioning to infrastructure/QE. Both dedicated tickets are currently unassigned.

## Test fixtures and API reads

Use two test tenants, A and B, and save their assigned IDs. Use project path `engineering/dev` in both tenants and `finance/dev` as A's sibling project. Use `build-07` for the same-name cases. In an isolated fixture use zone `dns.example.test`, suffixes `a.dns.example.test` and `b.dns.example.test`, authority/view ID `fixture-default` and publisher `dns-ci`. In a deployed lab substitute the delegated zone, registered view ID, configured publisher and pool address. Capture fresh IDs in each run. For cases that seed DNS before requesting a name, read the persisted scope label from a differently named reservation in the same tenant and project.

The API examples use the public gRPC package `osac.public.v1` and proto field names. The domain, settings, operation and allocation DNS fields are proposed. The state assertions use customer-visible meanings. [API design](design.md)

| Read | Input and assertion |
|---|---|
| Allocation | Call `ExternalIPs/Get` with `{"id":"<allocation-id>"}`. Match `object.id` and save `object.status.address` (for example, `192.0.2.43` in an isolated fixture). Within `object.status.dns`, check `fqdn`, `state` and `reason` against the case. For tenant lists, call `ExternalIPs/List` with that identity and compare IDs in `items` across all pages. |
| Tenant setting | Call `TenantDNSSettings/Get` with the tenant ID. In the returned object, compare `spec.external_ip.enabled` and `spec.external_ip.domain_id` with the provider's assignment. Expect `status.external_ip.assigned_suffix` to equal that domain's registered `spec.suffix`. With no assigned domain, the suffix is absent. |
| Provider operation | Call `ExternalIPDNSOperations/Get` with the saved work ID. Match the returned operation's `id`, `allocation_id`, `domain_id`, `zone`, `fqdn` and `revision` to the saved publication. Compare `desired_presence` and `outcome` at the step specified. |

For authoritative cleanup, query the A name and the publisher's ownership TXT name separately with recursion disabled. Each must return an authoritative NXDOMAIN or authoritative NOERROR with no record of the requested type. Capture the server and the last answers. If a required lab vantage point is unavailable, report that assertion as blocked. Incorrect data from a reachable, verified view at the test deadline fails the assertion.

## Test Cases

### D1 — Tenant enablement and eligible allocations

#### TC-D1-01: Enable publication for one tenant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-6, IC-7 | high | automated |

**Execution:** API, VITEST, BROWSER, VM. **Preconditions:** Two tenants share an offering. Both start without allocations. Use an authorized infrastructure admin and two permitted test suffixes, one for tenant A and one that will stay unused. For the VM and browser steps, enable provider networking and prepare a routable pool and a tenant B guest with SSH access. Tenant B's DNS naming stays disabled.

##### Steps

1. As infrastructure admin call `DNSPublicationDomains/Create` with `{"object":{"spec":{"authority_view_id":"fixture-default","zone":"dns.example.test","suffix":"a.dns.example.test","publisher_ref":"dns-ci"}}}`. Repeat with suffix `b.dns.example.test`. Save both returned IDs. Call `DNSPublicationDomains/Get` with each ID and `DNSPublicationDomains/List` with `{}`. Call `DNSPublicationDomains/Delete` on the unused ID and repeat its Get and the List.
2. Before either tenant has an allocation or assigned domain, read A's settings as its Tenant Admin through the API, CLI and console. As Cloud Provider Admin, set A's `spec.external_ip.domain_id` to the surviving ID with `spec.external_ip.enabled=false`. Repeat all three reads as A's Tenant Admin. Enable A with a gRPC update masked to `spec.external_ip.enabled` only. Include the deleted domain ID in the submitted object, outside the mask. Repeat all three reads and read B with B's credentials.
   In the API suite, send a maskless gRPC update containing only an explicit false for `spec.external_ip.enabled`. Read A again.
3. Try the same enablement for B with a well-formed domain ID absent from the inventory. In the API fixture, call domain Create with a suffix of 55 `a` characters, 55 `b` characters and 50 `c` characters in three labels followed by `.dns.example.test`. Repeat with one more `c`. Use a 48-character readable label and the nine-character project label when checking the maximum ownership TXT name.
4. On the VM deployment reserve an IPv4 for B, attach it to the test guest and run the suite's external SSH check against the numeric `object.status.address` from `ExternalIPs/Get`. Read that reservation in the deployed console. In Vitest render the same Disabled response from a fixture.

##### Expected Results

- Each domain Get returns its own `object.id` and submitted `object.spec`. List includes both in `items`. After deletion, Get for the unused ID returns `NotFound` and only the surviving ID of the pair appears in List.
- Initially Get omits `status.external_ip.assigned_suffix` and the CLI and console show “No domain assigned” for A. Once assigned, Get returns the surviving domain ID and its suffix (`a.dns.example.test` in the fixture). The CLI and console label the fields “External IP DNS naming” and “External IP DNS suffix”. The masked update enables A despite the stale ID in its input. The maskless update disables A. After each update the saved domain ID and suffix still match the surviving registration.
- B's update fails. A fresh Get still shows B disabled with no assigned suffix. Domain Create accepts the 50-`c` suffix (255 bytes on the wire for the ownership TXT name) and returns `InvalidArgument` for the 51-`c` suffix (256 bytes). The A name fits in both cases.
- The guest answers at the reserved IPv4 with the expected SSH host key. The deployed console shows Disabled on that allocation. The unit fixture renders the same label.

#### TC-D1-02: Reconcile existing and new eligible allocations

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4 | critical | automated |

**Execution:** API, VM, BM. **Preconditions:** Seed a detached reservation, VM and standalone bare-metal automatic allocations, automatic cluster API and ingress allocations, and a system default NAT allocation. Use trusted workload metadata.

##### Steps

1. Enable naming, then add another independent reservation. Include privately routed and internet-routable addresses in the test pool configuration.
2. Call `ExternalIPs/Get` for each eligible ID. Compare the selected Service's hostname and target annotations with `object.status.dns.fqdn` and `object.status.address`. Inspect the hub for any ExternalIP publication Service belonging to either cluster endpoint or the system NAT allocation.

##### Expected Results

- Both address classes use the chosen suffix. Eligible allocations from before and after enablement receive their own names. Automatic names start with the workload name.
- Neither cluster endpoint nor the system NAT allocation receives an ExternalIP publication Service. Both cluster endpoint names and addresses retain their original values.

#### TC-D1-03: Disable one tenant while another publishes in a separate zone

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4 | critical | automated |

**Execution:** VM, DNS. **Preconditions:** Use two test tenants on the same deployment and two distinct authoritative zones in the supported view. Register one domain per zone with a different GA publisher, Service selector and TXT owner ID. Scope each publisher's credentials to its own zone. Give the QE runner authoritative query access to both zones. Start both tenants disabled and create one detached reservation named `build-07` in each.

##### Steps

1. As Cloud Provider Admin, call `TenantDNSSettings/Update` for each tenant with its own registered `spec.external_ip.domain_id` and `spec.external_ip.enabled=true`. Keep both enabled. Save each reservation's FQDN and IPv4 from `ExternalIPs/Get`. On the hub, record the namespace/name of the Service selected by its assigned publisher.
2. Query each name in its assigned zone until its authoritative A and ownership TXT match that tenant's IPv4, publisher and Service. Save both answers for B before proceeding.
3. Set `spec.external_ip.enabled=false` for A alone, masking only that leaf. Poll A's authoritative A and TXT for cleanup. Query B's A and TXT alongside each poll and after B's next publisher reconciliation following A's cleanup. Read both tenants' settings and allocations again.

##### Expected Results

- With both tenants enabled, each FQDN ends in its assigned suffix and each authoritative A contains exactly its reservation's IPv4. Each TXT identifies that zone's publisher and that allocation's Service.
- A's A and TXT pass the authoritative cleanup check by the deadline. A's settings still return its assigned suffix, and its reservation retains its ID and IPv4.
- B remains enabled with its original suffix, FQDN and IPv4. At every sample, B's A set and ownership TXT match the saved answers. A missing record, changed IPv4 or changed ownership in B fails isolation.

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

- The middle label matches `^ext-[a-z2-7]{5}$` and omits literal tenant and project names. The two reservations in one tenant/project share the same persisted token before and after restart. A forced collision leaves the existing scope’s token intact and assigns a different token to the new scope. Different tenants and full project paths receive distinct tokens. The readable part of a short name is unchanged.
- For the original 63-character `name`, `hashlib.sha256(name.encode("utf-8")).hexdigest()[:10]` returns `8e77a94eaf`. This suffix shortens the readable label. The tenant/project scope token is stored separately. The first label is exactly `payments-ledger-eu-west-build-000001-8e77a94eaf` before and after restart. The complete TXT name fits the DNS wire limit. The stored resource name still equals the original 63-character input.

#### TC-D2-02: Arbitrate simultaneous claims and retry the loser

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** DB, HUB, VM, VITEST, BROWSER, DNS. **Preconditions:** Create a VM and an independent reservation with the same readable name in one project and suffix. Arrange concurrent assignment.

##### Steps

1. Call `ExternalIPs/Get` for the VM allocation and reservation IDs. Compare their DNS `fqdn`, `state` and `reason` with the selected Services. Restart reconciliation and repeat both reads.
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

**Execution:** VM, DNS. **Preconditions:** Enable only ExternalIP naming for the test tenant. Use a disposable shared authoritative zone and view, with disjoint reservation and CaaS subdomains. Seed a separately owned A/TXT pair with the same readable first label under another subdomain of the test suffix. Use existing or seeded CaaS records for `api.demo.clusters`, `api-int.demo.clusters` and `*.apps.demo.clusters` relative to the shared zone. Record their authoritative A values and any ownership records. Choose an application name under the wildcard that has no explicit record. Seeded controls exercise DNS coexistence. TC-D1-02 separately tests eligibility using cluster allocation metadata.

##### Steps

1. Create a named VM allocation and verify its authoritative IPv4 and ownership TXT. Release it and verify authoritative cleanup. Before creation, while published and after cleanup, read the same control records in the same view, including the literal wildcard owner. Resolve the fresh application label from the permitted client at each stage.
2. Compare the ExternalIP name layout with the reserved external scope label in the design.

##### Expected Results

- The permitted client resolves the allocation to its reserved IP while it exists. Both cluster API names retain the API IPv4. The literal wildcard retains the ingress IPv4, the application lookup returns that IPv4, and any existing control ownership records retain their original values.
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

**Execution:** VM, DNS, API, BROWSER. **Preconditions:** Use a named reservation and two VMs. Before the first attachment, save the allocation ID, FQDN and IPv4. Query the intended authority and verify the A and TXT against the allocation, configured publisher and selected Service. Save the TXT publisher ID and Service namespace/name as the ownership baseline.

##### Steps

1. Attach to VM A, detach, then attach to VM B. At each checkpoint call `ExternalIPs/Get` with the original reservation ID and resolve the FQDN from the permitted client. Query the authoritative A and ownership TXT before starting the next operation.
2. Release the reservation after removing its last attachment. Query the authority for its A and ownership TXT.

##### Expected Results

- At each checkpoint the API returns the original FQDN and IPv4, the client resolves that IPv4, and the authoritative A set contains exactly that address. The TXT matches both the baseline publisher ID and Service namespace/name. The UI and CLI still show the detached reservation.
- Release eventually removes its records from the intended authority. A cached client answer can persist for its remaining TTL.

#### TC-D4-02: Converge after outage, re-enable and same-name/IP reuse

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** VM, DNS. **Preconditions:** Use an isolated zone, one reusable address and controlled publisher access. Save the old allocation and Service identities, a surviving allocation's FQDN and address, and an unrelated tenant's and a foreign owner's control records. Include a second published reservation with a distinct name to release without replacement.

##### Steps

1. Interrupt publisher access. Disable naming, release both reservations marked for release, and reserve the first one's name and exact address for a new allocation. Create another eligible allocation with a different name while disabled.
2. Re-enable the same suffix and restart the OSAC controller with old cleanup outstanding. Restore access. Allow the old work and current sources to reconcile.
3. Save the replacement Service's namespace and name. Poll A and ownership TXT in the selected Infoblox view for the replacement, survivor, new allocation and retired distinct name. Sample the control records alongside them. Timestamp any temporary loss of the reused name for D4 review.

##### Expected Results

- By the deadline, the replacement has exactly the reused IPv4 and its TXT identifies the expected publisher and replacement Service. A TXT naming the retired Service fails the handoff even when the A answer is correct.
- At convergence the survivor has its original FQDN and address, and the allocation created while disabled has its own FQDN and address. Each TXT identifies its current Service. The distinct name released without replacement passes the authoritative cleanup check. Both controls match their saved values at every sample.

#### TC-D4-03: Move between accessible publication domains

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | high | automated |

**Execution:** VM, DNS. **Preconditions:** Both domains are reachable. Use an attached allocation and controls in the old and new domains.

##### Steps

1. Update only `spec.external_ip.domain_id` on the same tenant. As its Tenant Admin, call `TenantDNSSettings/Get` and compare `status.external_ip.assigned_suffix` with the destination registration. Retain the old publisher's access. Wait for reconciliation and authoritative cleanup.
2. Compare allocation and attachment IDs, query the old and new names at authority, and query the new name from the permitted outside client.

##### Expected Results

- The settings return the destination suffix. The new FQDN resolves to the original IP. Old owned A/TXT records disappear. Control records and attachment IDs remain unchanged.

| Variation | Additional action or expected outcome |
|---|---|
| Move within one zone | New suffix in the same zone serves the new name. |
| Move between zones | The new zone serves the new name. The former zone drops the old name. |

#### TC-D4-04: Retain old-zone cleanup and reject stranding configuration

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** API, VM, BROWSER, DNS. **Preconditions:** Publish two allocations in the former zone, one to retain and one to release. Save their allocation IDs, IPv4s, FQDNs, work IDs and domain ID. Derive each destination name from its existing readable and scope labels and the destination suffix. Block the publisher's access to the former authority and keep the destination accessible.

##### Steps

1. Move the tenant to the destination. Call `ExternalIPs/Delete` for the allocation marked for release. As a provider admin, filter `ExternalIPDNSOperations/List` by former zone and tenant, then Get each saved work ID. Compare with the CLI and provider console.
2. As infrastructure admin call `DNSPublicationDomains/Delete` with the former domain ID, then Get that ID. Restore the publisher's access. Query both old A/TXT pairs, the survivor's destination pair and the released allocation's destination name. Re-read both old operations after Service withdrawal.

##### Expected Results

- After release, the provider API, CLI and console still identify both old work IDs, former zone and FQDNs. Delete returns `FailedPrecondition` identifying the affected names. Get returns the original registration.
- By the recovery deadline, both former names and the released allocation's destination name pass the authoritative cleanup check. In the destination the survivor's A set contains exactly its saved IPv4 and its TXT identifies the destination publisher and Service.
- With the 0.6 Service publisher, both former operations retain `desired_presence=Absent` and `outcome=CleanupAwaitingConfirmation` after withdrawal, including after QE observes DNS removal. An operation disappearing or reporting `CleanupConfirmed` solely on Service withdrawal fails.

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
3. As a provider admin, call `ExternalIPDNSOperations/List` for each FQDN in the tenant. Select the current publication whose `allocation_id` matches that reservation and whose `domain_id` matches the assigned domain. Save its `id` as the work ID beside the reservation ID.
4. After the lab confirms publication, interrupt the publisher's provider access and disable naming. Call `ExternalIPDNSOperations/Get` with each saved work ID. Verify that the result names the corresponding allocation and requests withdrawal (`desired_presence=Absent`). Try `DNSPublicationDomains/Delete` for the referenced domain. Restore publisher access and let cleanup reconcile.
5. Check the recorded work for both reservations. If the integration cannot confirm cleanup, retain the candidate deployment, work and domain. Record the downgrade as blocked. If the integration confirms drainage and the lab verifies authoritative removal, downgrade the disposable deployment to the recorded baseline packages using the existing database.
6. After a completed downgrade, read both allocations and the attachment with the baseline CLI against the baseline server. Compare the IDs, addresses and target VM to the saved values. Check that the detached reservation still has no attachment.

##### Expected Results

- The candidate CLI can read existing allocation fields on the baseline server and indicates DNS information is unavailable. The baseline CLI can read those fields on the candidate server. The candidate CLI shows Disabled before enablement and shows both assigned FQDNs after backfill.
- Domain deletion during pending cleanup returns FailedPrecondition. While runtime cleanup is unconfirmed, the original registration and both operations remain readable on the candidate deployment and the downgrade is blocked. A completed downgrade passes only when both reservations and their original attachment state match the baseline snapshot.

### D5 — Role-scoped visibility and publication evidence

#### TC-D5-01: Enforce tenant and provider reads and writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** API, VITEST, BROWSER. **Preconditions:** Use distinct Tenant User, Tenant Admin, Cloud Provider Admin and Cloud Infrastructure Admin credentials. Create controls in a second tenant and project.

##### Steps

1. Use A's Tenant Admin credentials with tenant settings and allocation read access and no provider domain inventory grant. Before A's first allocation, read its assigned suffix through the API, CLI and console while disabled. Use B's known IDs in `TenantDNSSettings/Get` and `ExternalIPs/Get`. Check for B's allocation across all pages of `ExternalIPs/List` as A.
2. In the API suite, try to update DNS settings as Tenant Admin, submit output-only DNS status, and list provider diagnostics as Tenant User. Repeat the authorized reads and writes through the CLI.
3. As a Cloud Provider Admin authorized to edit A's settings, try an update masked to `status.external_ip.assigned_suffix`. Separately, try to toggle naming with a mask selecting the parent `spec.external_ip`. Read A's settings after each attempt.
4. In Vitest, check which controls render for each role fixture. In Playwright, sign in as each real role. Open the settings and diagnostics views directly and apply the tenant filters. Verify the permitted reads and updates and check that denied access exposes no other tenant's data.

##### Expected Results

- A's Tenant Admin sees its registered suffix even without a domain inventory grant. Reads using B's ID disclose no B settings or assigned suffix. Both invalid mask attempts return `InvalidArgument`. Get still returns A's original enablement, domain ID and suffix. Provider-authorized assignment changes succeed. Unauthorized writes return PermissionDenied. Clients cannot set observed DNS status.
- Tenant-facing lists and views disclose no foreign allocations, settings, backend errors or cleanup. Provider actions and filters match the granted scope.

#### TC-D5-02: Distinguish submission from publisher health and confirmation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** HUB, API, VITEST, BROWSER, VM, DNS. **Preconditions:** Use a networking-enabled VM deployment and a dedicated test publisher. Prepare an SSH-reachable VM with an attached ExternalIP, a distinct name for a detached reservation, and an authorized authoritative DNS test client. Capture the publisher build, health conditions, attached address, attachment ID and guest host key.

##### Steps

1. With the publisher healthy, use the ordered VM suite's `_assert_external_ip_ssh` check from its permitted external path against the attached allocation's numeric IPv4. Verify the expected guest host key.
2. Block only the test publisher's connection to its DNS provider. Keep the VM ingress path and authoritative test client reachable. Create the detached reservation and wait for its selected Service. During the outage, repeat the numeric-IP SSH check against the same attached guest. Call `ExternalIPs/Get` for each ID and compare its address, DNS state and reason with the CLI and deployed console.
3. Restore provider access. With the same detached allocation ID and Service, poll the authority for exactly its reserved IPv4 and its own ownership TXT. Compare the attached allocation and attachment IDs to the baseline.
4. Separately use the lab's fault control to hold the dedicated publisher's Pods unready. Capture the Operator's resulting health condition and compare the diagnostics with an OSAC claim conflict. Restore the Pods and check recovery. Use the observed condition as the fixture for HUB/API and Vitest. Record a missing condition as an unobserved shared failure.

##### Expected Results

- The detached Service establishes Publication requested. On a build without per-record feedback, an unreported provider failure leaves that status in place. The UI, CLI and API identify a reported publisher failure separately from an OSAC claim conflict.
- Both SSH probes reach the same guest and verify its host key. The attached IPv4 and attachment ID stay the same. After recovery, the authoritative A and TXT identify the original detached allocation. [VM ingress check](https://github.com/osac-project/osac/blob/cb8e5da9d/tests/e2e/networking/vmaas/test_vmaas_networking.py#L1653-L1679)

#### TC-D5-03: Preserve foreign ownership and show the submitted request

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** VM, DNS, BROWSER. **Preconditions:** Use the 0.6 Service publisher with a healthy reported condition and a DNS test identity for the selected view. In a dedicated tenant with a known project scope, disable naming and reserve `build-07` and `build-08`. Save both allocation IDs and IPv4s and derive their FQDNs from the scope and assigned suffix.

##### Steps

1. Under a foreign publisher owner, seed an A and ownership TXT at each FQDN. Use the reserved IPv4 for `build-07`. For `build-08` use a lab fixture IPv4 different from its reserved address. Save the complete authoritative A and TXT answers for each name.
2. Enable naming. After both Services have been submitted and the publisher has reconciled them, query both A/TXT pairs in the selected view. Call `ExternalIPs/Get` for each allocation and compare its DNS state with the CLI and console.
3. Leave both foreign records for `build-08` in place. Release that reservation, wait for its Service to be withdrawn and for the publisher to reconcile the withdrawal, then query its A and TXT again.
4. Have the foreign owner remove only the `build-07` pair. With that reservation and Service still present, poll until its OSAC-owned pair appears. Delete the OSAC pair through the lab identity and wait for the publisher to restore it. Repeat the authority, API, CLI and console checks after each recovery.

##### Expected Results

- After submission, both authoritative pairs match their seeded A sets and complete TXT values. After withdrawal of `build-08`, its A still contains exactly the foreign IPv4 and its TXT still matches the saved foreign ownership record. Either record changing or disappearing fails the check.
- For `build-07`, both recoveries return exactly the reserved IPv4 and a TXT naming the expected publisher and Service by the deadline for each recovery.
- At submission for both reservations, and after each recovery for `build-07`, `object.status.dns.fqdn` equals the requested name and the API, CLI and console show `Publication requested`. Reporting `Published` at any of those checkpoints fails the runtime assertion.

#### TC-D5-04: Find failed or outstanding work after release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-5, IC-6, IC-7 | high | automated |

**Execution:** API, VITEST, BROWSER. **Preconditions:** Seed work for two tenants and two zones, including a former zone, a source failure and a released allocation.

##### Steps

1. Call `ExternalIPs/Delete` for the allocation. As a provider admin, call `ExternalIPDNSOperations/List` with the saved tenant, former zone and FQDN filters. Get the returned operation by its work ID.
2. Compare returned IDs, reasons and former-domain data across CLI, public API and the provider console.

##### Expected Results

- The filtered IDs include the released allocation's work and exclude the controls from the other tenant and zone. Get returns its saved `tenant_id`, `allocation_id`, `domain_id`, `zone` and `fqdn`. The seeded source failure has outcome `SourceFailed`. The withdrawn source has `CleanupAwaitingConfirmation`. Each observation carries its corresponding reason and observation time.
- All three interfaces return the same matching work. Tenant credentials cannot enumerate that provider inventory.

### D6 — Release qualification in a private zone

#### TC-D6-01: Qualify private Infoblox publication and release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-4, IC-6, IC-7 | critical | manual |

**Execution:** VM, BM, DNS, BROWSER. QE initiates the lab run, reviews the evidence for each allocation mode and records the result. **Preconditions:** Provision the GA Red Hat Operator, a private Infoblox zone and a permitted outside test client. Enable only ExternalIP naming. Use distinct short resource names for the three modes and seed an unrelated control.

##### Steps

1. Inspect the installed `ExternalDNS` resource. Verify that `spec.source.service.serviceType` includes `ClusterIP`, the selector matches OSAC's label, and the publisher allows hostname annotations.
2. Create each allocation through its normal OSAC workflow below. Call `ExternalIPs/Get` with the assigned ID. Save `object.status.dns.fqdn`, `object.status.address` and the selected publisher and Service. Poll the intended Infoblox authority for the A and TXT.
3. Resolve the FQDN through the outside client's normal resolver. Capture the customer-visible status independently. Exercise the specified release and poll the authority for removal. Check the unrelated control.

##### Expected Results

- Score each row on four independent checks. After submission the API, CLI and console show `Publication requested`. The intended authority serves exactly the saved IPv4 and the expected publisher and Service in TXT. The permitted client's normal resolver returns exactly that IPv4. After release both owned records pass the authoritative cleanup check and the unrelated control matches its baseline.
- A row passes only when all four checks and its lifecycle assertions below pass. A wrong answer at the deadline fails that check. If the outside-client resolver is inaccessible, mark that check blocked and retain the results from the authority.

| Allocation mode | Publication checkpoint | Release checkpoint |
|---|---|---|
| Independent reservation | The readable label equals the short reservation name. Verify authority and outside resolution before first attachment, while attached to a VM without guest DNS access, and after detachment. The FQDN, IPv4 and Service stay the same. | Explicitly release the detached reservation. Get by its saved ID returns `NotFound` and the authoritative A and TXT disappear. |
| Automatic VM | The readable label equals the short VM name. Its FQDN serves the automatic allocation's IPv4. | Delete the VM. Get for its automatic allocation eventually returns `NotFound` and its authoritative A and TXT disappear. |
| Automatic standalone bare metal | The readable label equals the short bare-metal instance name. Its FQDN serves that instance's automatic allocation IPv4. | Delete the instance. Get for its automatic allocation returns `NotFound` and its authoritative A and TXT disappear. |

#### TC-D6-02: Prove the provider writes and cleans up in the intended view

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | critical | manual |

**Execution:** DNS, VM. **Preconditions:** The DNS admin identifies the grid's default view and intended private zone. Use two registered suffixes in that zone with the same publisher. Give each view a distinct marker at the same test name so QE can verify the query path. In the other view seed foreign A/TXT pairs at both planned allocation names and save their values.

##### Steps

1. Save the actual default view name, registered zone and publisher identity. Verify the marker from each query path before creating the allocation. If the required view cannot be targeted by the GA build, record the configuration as unqualified.
2. Create the reservation under the first suffix, move the tenant to the second suffix, then release it. At each checkpoint poll both verified views for both A/TXT pairs and the view markers.

##### Expected Results

| View | After creation | After the suffix move | After release |
|---|---|---|---|
| Intended Infoblox view | First name has exactly the reservation IPv4 and TXT for its publisher and Service. Second name is absent. | First A/TXT pair is absent. Second name has the same IPv4 and TXT for its current Service. | Both A/TXT pairs pass the authoritative cleanup check. |
| Other view serving the same zone | Both seeded A/TXT pairs equal their saved values. | Both still match, including foreign ownership. | Both still match, including foreign ownership. |

Qualification requires both rows from the same run and the correct marker in every sample. A changed sentinel or a marker identifying the wrong view fails qualification. An unavailable query path blocks verification of that view.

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

All six decisions have planned test cases. TC-D1-03 requires two provisioned zones and publishers to verify tenant isolation on disablement. That deployed check is pending. TC-D5-02/03 check the approved 0.6 submission status against both successful DNS publication and provider-side failures. TC-D6-01 requires independent DNS evidence for each allocation mode. Per-record publisher results and runtime drift reporting remain future coverage once a supported release exposes them.

D4's manual Infoblox case measures final ownership after delayed cleanup. In the local BIND9 experiment, the pinned publisher transferred ownership when it reconciled the withdrawal first. With only the replacement visible at its next pass, three reconciliations retained the retired Service in the TXT and the correct IPv4 in the A record. That timing did not meet the handoff criterion. The deployed Infoblox result is still outstanding. [Publisher update decision](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

### Interface Change Coverage Gaps

All seven proposed interfaces have planned cases. Source selection has local BIND evidence. Existing Infoblox tests used a mock WAPI connector. Neither establishes the full direct-write lifecycle on the deployment. Record the GA build, domain/view, outside-client location, fixture ownership, results and blocked assertions before claiming qualification.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 24 |
| Critical | 16 |
| High | 8 |
| Medium | 0 |
| Low | 0 |
| Automated | 16 |
| Manual | 8 |
| Requirements with planned test cases | 6 / 6 |
| Interface changes with planned test cases | 7 / 7 |
