# Test plan — Managed DNS names for ExternalIP allocations

## Overview

- **Feature** — [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). Design task [OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159).
- **Total test cases** — 35 primary execution variants across 27 scenario IDs. Fault injections and recovery checkpoints within a variant are listed in its steps. Count each installer setup, Wizard starting state, tenant-isolation layout, live coexistence lifecycle, domain-move variant, allocation mode and BIND9 handoff timing separately.
- **Planned coverage** — 6 of 6 [PRD decisions](clarifications.md) and 8 of 8 design interfaces (IC-1–IC-8). The PRD uses D1–D6 as its identifiers. During decomposition, map each implementation story’s acceptance criteria to these existing test cases. Record execution results against the candidate build during implementation and release qualification.
- **Execution status** — Proposed coverage. The initial deployment qualifies **Infoblox as the record store**, using the latest supported GA Red Hat Operator selected for the release. Record the actual Operator and operand versions and image digests used for qualification. No release lab run is claimed here.

### Authoritative publication check

Routine CI and Infoblox qualification both require an independent publication check. From a runner with access to the intended view, poll the authoritative server once the name and expected allocation address are available. Pass publication only when the A record set contains exactly the allocated IPv4 and every expected ownership TXT identifies the current publisher and allocation-specific Service, with no unexpected ownership value. Derive the expected TXT names from the qualified registry configuration independently of the implementation helper and DNS answers. For the evaluated 1.3.12 configuration, query both `external-dns-<readable>` and `external-dns-a-<readable>` under the project label and suffix. Throughout the cases below, “A/TXT” includes the A and all expected TXT records. Run this check even when the customer interfaces continue to show Publication requested.

QE leads Infoblox qualification as a manual release exercise and also queries the permitted outside client's normal resolver. QE may script the checks and attach their output to the qualification report. If the lab or view is unavailable, mark the run blocked. If a reachable authority still has missing, extra, wrong or foreign data at the deadline, fail publication and save the last observed values. A timeout, SERVFAIL or answer from the wrong view cannot establish successful cleanup.

Poll for final outcomes within the suite's configured test deadline. Capture last observations on timeout. A test deadline bounds the run and sets no product SLA. Record the actual identity of the replacement and a separate unrelated control. An identical IPv4 alone cannot distinguish them.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-D1-01 | Enable publication for one tenant | IC-1, IC-2, IC-3, IC-4, IC-6, IC-7, IC-8 | high |
| TC-D1-02 | Reconcile existing and new eligible allocations | IC-2, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D1-03 | Disable one tenant while another publishes through a shared or separate registration | IC-1, IC-2, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D1-04 | Save ExternalIP DNS settings through the installed Enclave Wizard | IC-1, IC-8 | high |
| TC-D2-01 | Assign stable names across projects and tenants | IC-3, IC-4 | high |
| TC-D2-02 | Distinguish coexisting names, label errors and actual conflicts | IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D3-01 | Preserve foreign records in a shared authoritative zone | IC-3, IC-4 | critical |
| TC-D3-02 | Deny unauthorized publication sources | IC-4 | critical |
| TC-D3-03 | Verify both independent DNS lifecycles in disjoint Route 53 subtrees | IC-1, IC-3, IC-4, IC-8 | critical |
| TC-D3-04 | Serialize conflicting writer configuration changes | IC-1, IC-8 | critical |
| TC-D3-05 | Validate effective writer scopes before installer rollout | IC-1, IC-8 | critical |
| TC-D4-01 | Keep a reservation's DNS across detachment and moves | IC-3, IC-4 | critical |
| TC-D4-02 | Converge after outage, re-enable and same-name/IP reuse | IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-03 | Move between accessible publication domains | IC-1, IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-04 | Retain old-zone cleanup and reject stranding configuration | IC-1, IC-2, IC-5, IC-6, IC-7 | critical |
| TC-D4-05 | Recover a missing Service and reject stale feedback | IC-4, IC-5 | critical |
| TC-D4-06 | Upgrade with existing reservations and drain before rollback | IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-07 | Retain a claim when the hub disappears before withdrawal | IC-3, IC-4, IC-5 | critical |
| TC-D4-08 | Move overlapping record names between writers in the same view | IC-1, IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-09 | Recover after an unexpected publisher writes a different ownership marker | IC-1, IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D5-01 | Enforce tenant and provider reads and writes | IC-1, IC-2, IC-3, IC-5, IC-6, IC-7, IC-8 | critical |
| TC-D5-02 | Distinguish submission from publisher health and confirmation | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-03 | Preserve foreign ownership and show the submitted request | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-04 | Find failed or outstanding cleanup after allocation and tenant deletion | IC-1, IC-3, IC-5, IC-6, IC-7 | high |
| TC-D6-01 | Qualify private Infoblox publication and release | IC-1, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D6-02 | Prove the provider writes and cleans up in the intended view | IC-1, IC-4 | critical |
| TC-D6-03 | Verify publication, handoff and cleanup against authoritative BIND9 in routine CI | IC-4 | high |

<!-- Retired scenario TC-D4-10 and interface IC-9 remain reserved. -->

## Execution matrix

Each case names its execution rows below. DEV owns unit, Envtest, component integration and contract tests. QE owns deployed E2E journeys. Automated means scriptable with the specified environment. Manual entries require a controlled operator action, lab change or release decision. All case additions below are proposed.

| Row and owner | Tier and boundary | Suite and execution from the indicated directory | Real dependencies, doubles and omissions |
|---|---|---|---|
| GO · Fulfillment DEV | Unit. Exact name, length boundary, scope and eligibility (TC-D1-02, TC-D2-01/02, IC-3). | Proposed table tests named `TestExternalIPDNS*` in `internal/networking`. From `fulfillment-service/` run `go test ./internal/networking -run '^TestExternalIPDNS' -v` with the workspace Go toolchain. | Pure inputs include ExternalIP name, trusted owner kind, endpoint, scope token and suffix. No database, Kubernetes or provider. DB covers token persistence, retries and competing claims. |
| FEEDBACK · operator and Fulfillment DEV | Unit. Current and stale source feedback (TC-D4-05, TC-D5-02, IC-3/4). | In `osac-operator/` run `go test ./internal/controller -run '^TestExternalIPDNS' -v`. In `fulfillment-service/` run `go test ./internal/controllers/externalip -run '^TestExternalIPDNS' -v`. Add named Go tests in these packages and confirm the proposed cases run. | In-memory input and observation structs only. HUB covers actual API-server writes and preconditions. |
| DB · Fulfillment DEV | Component integration. Enablement for existing allocations using their stored ExternalIP names (TC-D1-02), backend reference guards, atomic claims, atomic writer configuration changes and scope admission (TC-D3-04/05), retirement revisions, release history and restart (D2–D4, IC-1–5/8). | Extend `internal/servers` in `fulfillment-service/`. Run `ginkgo run --timeout 10m internal/servers` with a container runtime. | In-process servers and real PostgreSQL testcontainer. Controlled identities and clients. No deployed publisher. |
| API · Fulfillment/proto/CLI DEV | Component integration, service-only phase. Authenticated configuration, configuration authorization (TC-D5-01), tenant reads, diagnostics and CLI rendering (D1, D4, D5, IC-1–3/5/6). | Extend `fulfillment-service/it/it_external_ip_test.go` and reuse `it_tenant_lifecycle_test.go` for TC-D5-04. From the OSAC root after dev infra setup run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. The service-only Ginkgo phase uses `--skip 'Networking with operator\|ComputeInstance storage handoff'`. For schema changes also run `make -C proto generate lint`. | Real Fulfillment, PostgreSQL, authentication, Kubernetes and CLI. Seed trusted observations for status reads and history. This phase proves the API and CLI behavior for those inputs. |
| API operator · Fulfillment / operator DEV | Component integration, networking-operator phase of the same installer command. Check the disabled-provider boundary (TC-D4-05, IC-4/5). | Extend the existing TC-OP-03 in `fulfillment-service/it/it_networking_operator_test.go`, under `Describe("Networking with operator")` and `--label-filter 'networking-operator'`. | Real OSAC operator reports pool readiness to Fulfillment. Provider networking is disabled. Verify the public ExternalIP create is refused and produces no allocation DNS Service. FEEDBACK-INSTALL and VM cover successful ExternalIP DNS feedback. [Installer phases](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1297-L1305) · [Disabled-provider control](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/it/it_networking_operator_test.go#L326-L362) |
| HUB · OSAC operator DEV | Envtest. Backend reconciliation with a stub credential reader, hub ExternalIP DNS conditions, Service reconciliation, generation ordering, UID preconditions, withdrawal acknowledgements and field ownership (D1–D5, IC-3–5). | Extend `osac-operator/internal/controller/suite_test.go` with ExternalIP DNS cases. From `osac-operator/` run `make test`. | Real API server/etcd. Controllers driven in-process. Stub Fulfillment feedback and publisher conditions. No provider apply or runtime Service-account authorization proof. |
| KIND · OSAC operator DEV | Component integration. Installed watches, namespace restrictions, garbage collection of owned Services, and source authorization (D3, D4, IC-4). | Extend `osac-operator/test/integration/networking_rbac_test.go` and cleanup coverage. From `osac-operator/` deploy current image, CRDs, roles and chosen admission control to dedicated Kind, then `make integration-tests`. | Real controllers, API server, scoped identities and authorization rules. Use the release's publisher RBAC for access checks. Provider and real publisher omitted. |
| VITEST · console DEV | Unit, IC-7. Render the invalid stored name reason (TC-D1-02), tenant settings and Disabled (TC-D1-01), proposed names and conflict reasons (TC-D2-02), role-specific controls (TC-D5-01), submission and health labels (TC-D5-02), and cleanup details (TC-D5-04). | From `osac-ui/` run `pnpm --filter @osac/app-frontend run test` after installing workspace dependencies. Extend `libs/ui-components/src/components/ExternalIp/ExternalIpListPage.test.tsx`; add proposed cases alongside the tenant settings and diagnostics components. | Real React components and field mapping with a mock Connect transport. Supply role and resource fixtures for rendering. |
| BROWSER · console QE | E2E, IC-7. Check settings before allocation (TC-D1-01), the pre-save disablement guidance, Cancel and subsequent withdrawal (TC-D1-03), conflict and lifecycle displays (TC-D2-02, TC-D4-01, TC-D4-04), role-scoped access, status and filtering (TC-D5-01–04), and each qualification status (TC-D6-01). | From `osac-ui/` run `pnpm --filter @osac/playwright exec playwright test --project=external-ip`. Extend the existing create, list and isolation specs under `apps/e2e-tests/src/networking/`. Set `OSAC_UI_BASE_URL`, install the browser and supply the case's test identities and pool. | Live browser, SPA, proxy, Keycloak and Fulfillment. Use actual roles and server responses for authorization. For allocation journeys use a networking-enabled deployment; the VM suite owns numeric-IP connectivity and the DNS runner owns authoritative checks. |
| BIND · networking DEV | Contract. Source → publisher → authoritative DNS, including replacement ownership (D4, D6, IC-4). | Proposed isolated harness `tests/contract/externalip-dns/`. Proposed repo-root target `make -C tests/contract/externalip-dns test-bind`. Use the [authoritative publication check](#authoritative-publication-check) and the polling rule in TC-D6-03. Requires BIND9, DNS tools, TSIG and allowed AXFR in the test zone. | Real BIND and reconciliation/registry code from the matching operand revision. In-memory Kubernetes source and RFC 2136 provider. No WAPI, shipped Operator deployment, or outside-client network. |
| VM · networking QE | E2E. Manual reservations, VM reservations, tenant policy, recovery and moves. Covers D1–D6 through the real interfaces in each case. | Extend the complete ordered `tests/e2e/networking/vmaas/test_vmaas_networking.py` suite. From repo root run `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py`. | Deployed OSAC, Kubernetes, auth, database, VM, real networking manager/AAP and usable IPv4 pool. Use the GA Operator, zone and permitted external client for the [authoritative publication check](#authoritative-publication-check) and outside resolution. No provider mocks. |
| BM · networking QE | E2E. Standalone bare-metal automatic ExternalIP and release (TC-D1-02, TC-D2-02, TC-D6-01, IC-3, IC-4). | Extend `tests/e2e/networking/bmaas/test_external_ip_ownership.py`. Its existing test reserves an IP directly. Add a standalone instance with automatic external access and observe the allocation through instance creation and deletion. From repo root run `uv run pytest -n 0 tests/e2e/networking/bmaas/test_external_ip_ownership.py`. | BMaaS/Netris profile, private API and hub access, a free IPv4 /30, and an available bare-metal host. Run real provisioning, AAP, Fulfillment and the configured publisher. For qualification use the [authoritative publication check](#authoritative-publication-check) in the Infoblox lab. |
| CAAS · networking QE | E2E. Verify scoped IAM permissions and independent publication and cleanup in the same Route 53 zone (TC-D3-03). | Follow both TC-D3-03 lifecycle procedures with the deployment’s standard cluster template. The first variation enables ExternalIP naming after the cluster is serving. | Real ClusterOrder/AAP and Red Hat publisher, separate IAM identities, actual authoritative DNS and an authorized outside client. An isolated AWS account or delegated test zone, cluster provisioning capacity and the qualified provider pair are required. |
| FEEDBACK-INSTALL · Fulfillment and operator DEV | Component integration. Prove Service creation and withdrawal reach Fulfillment through the actual networking-enabled controller (TC-D4-05, IC-3/4/5). | Proposed Kind suite `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=externalip-dns-feedback` from the OSAC root. Extend `osac-operator/test/integration/` with a `dns-feedback` selector and wire it to this target. | Real installed Fulfillment, PostgreSQL, Kubernetes and OSAC reconcilers. Seed address and ready-backend prerequisites only. Observe controller-generated feedback. No DNS provider, AAP or physical provisioning. VM covers a real allocation. |
| DNS · infrastructure / QE | E2E qualification and independent oracle. Two-tenant isolation, private view, authoritative ownership, outside resolution and release (D1, D3–D6, IC-1–5). | Run the VM/BM commands and lab procedures in the case. For the [authoritative publication check](#authoritative-publication-check), run `dig @<authority> <fqdn> A +norecurse` and query each expected TXT name similarly. From the permitted outside client run `dig <fqdn> A`. | Real Infoblox, private-zone DNS, scoped publisher and authorized test access. TC-D1-03 runs with a shared registration and also with separate zones and publishers. TC-D4-08 needs distinct writers with overlapping publication names in one view, separate credentials and the request-delay control described in FORMAT. Keep negative responses, ownership, view controls and client network in the qualification record. No runtime OSAC DNS query. |
| UPGRADE · deployment QE | E2E. Existing data, client/server skew and rollback (TC-D4-06, IC-2–5). | Follow the manual release-pair procedure in TC-D4-06 on a disposable installation. Run the two CLI binaries against the indicated API endpoint from the QE host, from any directory. | Real persisted allocations, migrations, hub controllers, publisher and DNS. QE records the baseline and candidate versions and digests before the run. Release artifacts and the lab are outstanding prerequisites. |
| HELM · installer DEV | Contract. Render subscription and bootstrap inputs and check optional shared writer-scope inputs, DNS bounds and verification references (TC-D1-01, TC-D3-05, IC-1/8). | From `osac-installer/` run `make helm-validate`. Extend the existing networking render fixture, `scripts/test-networking-values.py`, reached through `make helm-networking-test`. Extend it to render `charts/osac-deps` for the enabled and shared subscription setups, and `charts/osac` for seed and subtree hook inputs. | Real Helm, candidate chart templates, schema and fixture values. Offline, with no cluster, OLM, hook execution, OSAC API or DNS provider. The DNS assertions are proposed. [Render target](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1567-L1589) |
| INSTALL · installer DEV | Component integration. Verify subscription ownership, bootstrap, scope updates and resolver authorization on a disposable OpenShift hub (TC-D1-01, TC-D3-04/05, TC-D5-01, IC-1/8). | From `osac-installer/` follow the [OpenShift installer lifecycle](#openshift-installer-lifecycle) for each subscription setup. The proposed fixture uses the `vmaas-ci` profile, namespace `osac` and the candidate charts and images. Run the proposed host-side `make bootstrap-externalip-dns` from `osac-installer/` in TC-D1-01 step 6 with an authenticated OSAC client, exercising protected credential files and an existing credential ID as separate inputs. | Real Helm releases, OpenShift/OLM, installed OSAC and Red Hat controllers, OSAC API, credential store and admission. Use the deployed backend identity for resolver checks. TC-D3-04 controls provider outcomes and a sibling authority’s DNS responses in the fixture while exercising the installed admin API, Helm release and running writers. CAAS, ROTATE and DNS verify actual provider writes. Candidate lifecycle runs are pending. |
| WIZARD · Enclave QE with installer DEV | E2E. Installed plugin schema → live Wizard → installer Helm values and bootstrap (TC-D1-04, IC-1/8). | Follow TC-D1-04 from a QE browser on a disposable Enclave installation with the candidate OSAC plugin, Wizard and installer chart. Exercise an empty installation and a staged first bootstrap against prepared stores. The procedure may run from any directory. | Real plugin, UI, Helm release, OSAC API, credential store, hub input Secret and installed publisher rollout. This case verifies delivery and readiness. ROTATE checks authoritative writes. |
| FORMAT · deployment QE with DNS team | E2E recovery drill on a disposable OpenShift hub (TC-D1-01, TC-D4-09, IC-1–5). | Follow TC-D4-09 from an authorized QE host, in any directory. Requires a test-only Infoblox zone/view, independent reader and a lab control that can hold a real outbound DNS update from the test writer after source selection. Capture request progress without recording credentials. The DNS team needs evidence of terminal provider outcomes. | Real OSAC, Service, Infoblox and operand. A one-pass operand Job injects the alternate naming convention. The installed Operator and OSAC keep their production configuration. TC-D1-01 separately exercises a compatible OLM upgrade and recovery from an incomplete rollout. |
| ROTATE · deployment QE | E2E from OSAC credential rotation through the running publisher to authoritative DNS (TC-D1-01, IC-1, IC-4). | From the authorized QE host, use the VM and DNS procedures in TC-D1-01 step 7 on the same disposable OpenShift deployment. The OSAC, OpenShift and DNS client commands can run from any directory. | Real Vault-compatible store, authenticated OSAC API, projected Secrets, Red Hat publisher and scoped and overbroad fixture principals, disjoint disposable DNS scopes and an independent DNS reader. Record the applied revision and the write and withdrawal in the intended view. The same installation supplies evidence for INSTALL and ROTATE. |

The [testing policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md) defines these tiers. At decomposition, link implementation tasks for the proposed installed-feedback and BIND9 suites (Fulfillment/operator and networking DEV), disposable OpenShift lifecycle fixture (installer DEV), live Route 53 fixture (networking QE with CaaS maintainers), and private Infoblox lab (infrastructure/QE). Enclave QE supplies the matching plugin build. Deployment QE owns the alternate-prefix drill. These fixtures, selectors and candidate DNS results remain pending. [Design handoff](https://redhat.atlassian.net/browse/OSAC-6159)

### OpenShift installer lifecycle

Installer DEV runs this proposed fixture on two independent disposable OpenShift hubs. Use a fresh hub for the installer-owned subscription and a hub with an existing platform-owned subscription for the shared case. Point `KUBECONFIG` at the hub under test. Use `PLATFORM=openshift PROFILE=vmaas-ci NS=osac` for the two publisher setups. For the CaaS-only control in TC-D3-05, use `PROFILE=caas-ci` with the CaaS fixture values and prerequisites for both install and upgrade. Prepare the profile’s AAP license, accessible candidate images, the two-version OLM test catalog, a working OSAC credential store and the identities required by the case. Keep the unrelated publisher and its Secret in their normal locations outside the OSAC release namespace. [Installer prerequisites and inputs](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/README.md#L151-L195)

1. **Install.** From `osac-installer/`, set `DNS_INFRA_VALUES` and `DNS_INSTANCE_VALUES` to the absolute paths of the fixture’s infrastructure and platform values files. The first selects the subscription setup and channel. The second supplies the OSAC DNS settings, candidate images and any seed references from TC-D1-01. Use references for credentials. Run the two commands below in order. On the fresh hub, a second admin session observes and approves the manual InstallPlan at the checkpoint in TC-D1-01. On the shared hub, record the existing subscription UID and approval policy, OperatorGroup UID, publisher UID and Secret UID before installation.

   ```sh
   make install-infra PLATFORM=openshift PROFILE=vmaas-ci NS=osac INFRA_VALUES_EXTRA="-f $DNS_INFRA_VALUES"
   make install-osac PLATFORM=openshift PROFILE=vmaas-ci NS=osac INSTANCE_VALUES_EXTRA="-f $DNS_INSTANCE_VALUES"
   ```

2. **Upgrade.** Record the Helm revisions, backend IDs and UIDs of the projected publisher and Secret. Save the subscription, OperatorGroup and unrelated control UIDs for the fresh setup too. Retain the platform values used for install. Apply the API edit and seed retry in TC-D1-01, then rerun the platform command against the same release with the original seed values. For TC-D3-05, repeat with the specified subtree changes. Read the effective settings through Fulfillment after each attempt. Check that a permitted change takes effect, a conflicting expansion preserves the previous bounds, and the retired seed stays absent. For subscription changes, rerun the infrastructure command with that variant’s values and exercise manual or platform-owned upgrade approval as specified in TC-D1-01. [Helm upgrade targets](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L634-L639) · [Platform release](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L974-L989)
3. **Uninstall.** Drain and retire OSAC’s test domains and backends through the API. Keep the unrelated publisher as a live control. Run `make uninstall-osac PLATFORM=openshift PROFILE=vmaas-ci NS=osac`, then exercise the dependency removal with `make uninstall-infra PLATFORM=openshift PROFILE=vmaas-ci NS=osac` on the disposable hub. Verify that the OSAC publisher and projected Secret are gone. While the unrelated publisher depends on the Operator, its subscription, OperatorGroup, publisher and Secret must survive with their saved UIDs, and its control record must still reconcile. Record any guarded refusal. On the fresh hub, release the test consumer and retry removal of installer-owned dependencies. On the shared hub, also verify the original approval policy. Capture release revisions, object UIDs and outcomes for each variant. [Infrastructure uninstall](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L695-L713)

## Test fixtures and API reads

Use two test tenants, A and B, and save their assigned IDs. Use project path `engineering.dev` in both tenants and `finance.dev` as A's sibling project. Use `build-07` for the same-name cases. In an isolated fixture use zone `dns.example.test`, suffixes `a.dns.example.test` and `b.dns.example.test`, authority/view ID `fixture-default` and an OSAC backend named `dns-ci`. Save its ID and derived publisher name. In a deployed lab substitute the delegated zone, registered view ID, configured publisher and pool address. Capture fresh IDs in each run. For cases that seed DNS before requesting a name, read the persisted scope label from a differently named reservation in the same tenant and project. For cases that require an assignable domain, explicitly open the isolated test registration as Cloud Infrastructure Admin. A new registration with `closed` omitted starts closed.

Examples use public `osac.public.v1` names. Read tenant DNS fields through the authorized own-tenant read. Where a Tenant Admin lacks `Tenants/Get`, verify the scoped `Tenants/List` projection including default and empty-tenant cases. The backend, domain, Tenant DNS fields, ExternalIP DNS fields and privileged history filters are proposed. [API design](design.md)

| Read | Input and assertion |
|---|---|
| Allocation | Call `ExternalIPs/Get` with `{"id":"<allocation-id>"}`. Match `object.id` and save `object.status.address` (for example, `192.0.2.43` in an isolated fixture). Check `object.status.fqdn` and the status/reason of `DNS_REQUESTED` in `object.status.conditions`. Check the allocation lifecycle independently. For tenant lists, call `ExternalIPs/List` with that identity and compare IDs in `items` across all pages. |
| Tenant setting | As a Cloud Provider Admin with the required read permission, use `Tenants/Get` by ID. As Tenant Admin use the scoped own-tenant read. Compare `spec.dns.external_ip.enabled`, `spec.dns.external_ip.dns_publication_domain_id` and optional `status.dns.external_ip.assigned_suffix` to the assigned domain. For a caller with scoped settings-read and edit access, compare `status.dns.external_ip.cleanup_state` with that tenant’s local withdrawals and outstanding verification. Check omission for a tenant reader without edit access. |
| Infrastructure diagnostics | Call `ExternalIPs/List` with `include_archived=true` and `dns_history_filter` containing backend ID, tenant, zone and FQDN. Read the matching allocation and history entry, including its source identity, publisher, outcome and timestamp. For retirement, filter by the exact domain ID across all pages and reread its cleanup revision. Test `ExternalIPs/Get` by saved ID with archive access. Ordinary tenant requests must never enumerate archives or receive these fields. |

For authoritative cleanup, query the saved A name and each saved ownership TXT name separately with recursion disabled. Each must return an authoritative NXDOMAIN or authoritative NOERROR with no record of the requested type. Capture the server and the last answers. If a required lab vantage point is unavailable, report that assertion as blocked. Incorrect data from a reachable, verified view at the test deadline fails the assertion. For a name legitimately reused by a successor, check the successor’s exact values and absence of retired ownership at that name. Every former record without a successor must pass the negative check.

## Test Cases

### D1 — Tenant enablement and eligible allocations

#### TC-D1-01: Enable publication for one tenant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-6, IC-7, IC-8 | high | automated |

**Execution:** HELM, INSTALL, FORMAT, HUB, API, VITEST, BROWSER, VM, ROTATE, DNS. **Preconditions:** Two tenants share an offering. Both start without allocations. Use separate Cloud Infrastructure Admin and Cloud Provider Admin sessions and two permitted test suffixes, one for tenant A and one that will stay unused. For the VM and browser steps, enable provider networking and prepare a routable pool and a tenant B guest with SSH access. Tenant B's DNS naming stays disabled. Use a disposable OpenShift hub and a test catalog with an initial bundle and an available upgrade for approval, upgrade and uninstall checks. Record the minimum and release line under test, actual Operator and operand versions and digests, and subscription owner. In the separate shared-subscription fixture use Automatic approval and a disposable catalog with a compatible update that rolls out a new operand image. Prepare a controlled delay that leaves the old writer’s effective configuration unverified while the new writer becomes ready. This catalog exercises upgrade behavior. Only a supported candidate passing the release suite provides production evidence.

##### Steps

1. As Cloud Infrastructure Admin create a system-scoped `DNS_PUBLISHER_CREDENTIAL`. Create DNSBackend `dns-ci` with that reference, provider configuration, hosted fixture zone, explicit provider zone ID and authority/view ID. Confirm the verified credential ID and data revision for that backend, then record its ID, observed revision and dedicated publisher name. Read its system identity, spec and status from the generated API. After the test backend becomes available, on the hub compare the projected backend ID/UID with the identifiers on the dedicated publisher and Secret. Check that none carries a tenant owner.
   - **Zone validation (API).** Try an empty list, a blank ID, a duplicate entry, ten unrelated hosted zones and eleven. Try creating an Infoblox backend with both `example.test` and delegated `apps.example.test`. Try adding each to a backend that already has the other. Use separate parent and child backends with distinct publisher labels as a positive control.
   - **Stage the suffix.** After the backend is available call `DNSPublicationDomains/Create` with `{"object":{"metadata":{"name":"domain-a"},"spec":{"backend_id":"<saved-backend-id>","zone":"dns.example.test","suffix":"a.dns.example.test"}}}`. Create `domain-b` for `b.dns.example.test` in the same zone with explicit `closed=true`. Get and List both IDs as infrastructure admin and check their effective `spec.closed`. Change a metadata label by maskless gRPC Update with `closed` omitted. Retry with an explicit mask selecting `spec.closed` and no value. Before qualification try picking the staged suffix and assigning its known ID as provider admin. Leave it closed on a failed or blocked check. Keep it closed after a successful site write and withdrawal while the candidate’s required view or handoff evidence is pending. After the site and applicable candidate checks pass, set `spec.closed=false` by masked Update for both test registrations. Apply a metadata-only Update to each and read both back. In a separate isolated fixture, check Create with explicit `closed=false`. Use controlled evidence in the API fixture and the live Infoblox procedure in TC-D6-02.
   - **Discover the choices.** In a fresh provider-admin session with no supplied IDs or infrastructure inventory grant, list assignable domains for unassigned tenant A. Exercise the create-tenant picker separately with an identity authorized to create the tenant. Page the choices in the API and check the CLI and console. Save the unused choice. As infrastructure admin close that registration. Try assigning its cached ID in the provider-admin session, then delete it as infrastructure admin and repeat Get and List.
2. Before either tenant has an allocation or assigned domain, read A's settings as its Tenant Admin through the API, CLI and console. As Cloud Provider Admin, select `a.dns.example.test` from A’s refreshed choices and set `spec.dns.external_ip.dns_publication_domain_id` to the ID returned by that session with `spec.dns.external_ip.enabled=false`. Repeat all three reads as A's Tenant Admin. Enable A with a gRPC update masked to `spec.dns.external_ip.enabled` only. Include the deleted domain ID in the submitted object, outside the mask. Repeat all three reads and read B with B's credentials.
   In the API suite, send a maskless gRPC update containing only an explicit false for `spec.dns.external_ip.enabled`. Read A again. Once any required current hub withdrawals are acknowledged, clear the assignment with only the domain ID in the mask and its value unset. Read A, refresh the provider-admin picker, then reassign the surviving domain. In an isolated fixture with all registrations closed, open the unassigned tenant’s picker. In a separate fixture offer two open registrations with the same suffix and verify the admin can distinguish and select each by ID.
3. Try the same enablement for B with a well-formed domain ID absent from inventory. In the API fixture create a suffix with 55 `a` characters, 55 `b` characters and 54 `c` characters in three labels followed by `.dns.example.test`. Repeat with one more `c`. Use a 48-character ExternalIP name and five-character project token when validating the maximum ownership TXT wire name.
4. On the VM deployment reserve an IPv4 for B, attach it to the test guest and run the suite's external SSH check against the numeric `object.status.address` from `ExternalIPs/Get`. Read that reservation in the deployed console. In Vitest render the same Disabled response from a fixture.
5. In API, exercise Tenant create and enable with missing, stale, unavailable and current backend feedback, plus an overlapping publisher. Compare identity, generation and approved credential revision at admission. In HUB, exercise the concrete Red Hat objects. Advance the ExternalDNS generation while `DeploymentAvailable=True` and the old selector is running. Repeat with stale Deployment status, zero replicas, an old Pod still running, a publisher UID change during the read and a missing Operator. Check the resulting backend feedback. On disposable OpenShift, expand a test backend’s zones through OSAC, delay readiness of replacement Pods and attempt enablement during and after rollout. Interrupt the publisher and recover without toggling the tenant. In HUB change only the Operator build, then only the bundled operand build, using compatible fixture metadata and new digests. With each rollout complete, request a source. Then exercise a below-minimum CSV, a newer CSV with a substituted or known-incompatible operand, an unserved API version, a missing required field, unrecognized TXT settings, and a mixed rollout with the old selector on one replica. During each hold, try a fresh submission, repair of a missing source and retargeting an existing source. Restart reconciliation, retry, then restore compatible inputs and check all three operations. Step 8 exercises an unverifiable credential rollout. When qualifying a supported Operator signal for seamless upgrades, use the installed test below. During an actual rollout with old and new writers able to publish, verify the signal covers both for the current configuration, then submit a fresh reservation and observe its Service before rollout completion. In HUB, replay the signal with a stale generation or a writer whose configuration it does not cover.
6. Installer DEV exercises both subscription setups below on disposable OpenShift. For the clean installation leave both DNS seed lists empty. Verify installation completes with no backends or domains. Run the post-install target from a deployment runner with Cloud Infrastructure Admin authorization and OSAC API access only.
   - **Runner with credential files.** Supply the disposable provider credential files and backend/domain settings. Interrupt after credential creation, resume with the saved ID, then interrupt after backend creation and resume again. Record the resulting IDs, system Secret type and revision. Exercise the first-approval check below before testing rotation. Rotate through the API, rerun with the saved IDs and verify the API edit and revision survive. Try a colliding name whose ownership is unknown after a lost reply and verify the runner reports the ambiguity without adopting or updating the object. Check Helm values and logs for fixture-secret leakage without printing values. Repeat with a tenant-only identity and verify it cannot create system objects.
   - **Runner with an existing credential.** Independently create a system-scoped `DNS_PUBLISHER_CREDENTIAL` through the API. Record its ID, data revision and the set of fixture credential IDs. Start a fresh runner invocation with that ID, fresh backend and domain names, no saved run state and no credential files. Read back the backend binding and compare the credential IDs and revision with the values recorded before the run. Exercise the same first-approval check.
   - **Helm seed.** On a separate staged first install, supply an existing protected reference in the target Fulfillment store. Try an unknown reference first, then retry with the correct reference and omit `closed`. Interrupt the seed after backend creation and retry. Let installation finish before running the first-approval check. Then edit the backend, retire an unused seeded domain through OSAC and upgrade with the original seed. TC-D1-04 exercises both starting states in the real Wizard.
   - **First approval for each setup.** Verify the backend is bound to the expected credential ID, its exact data revision is pending and the domain is closed. Before approval, call the resolver as the assigned controller and verify it returns no keys. Check the hub publisher input Secret is absent and the backend is unavailable. As Cloud Infrastructure Admin, confirm that backend, credential ID and exact revision against the fixture’s DNS-scope evidence. Verify the confirmed revision reaches the intended publisher and the publisher becomes ready. Read the domain again and verify it is still closed.
7. Deployment QE adds a zone to the first backend and a second independently credentialed backend through OSAC. Use a separate test tenant for each backend and publish a control on each. Keep the first zone and suffix fixed. Exercise both an in-place OSAC Secrets update and a backend credential-reference change. For each path stage an overbroad fixture identity. Have the DNS team check its effective rights on disposable records and withhold confirmation. Restart reconciliation and attempt confirmation with stale evidence. Inspect the resolver result, input and operand Secret revisions and active Pods without printing credential values. Then stage an appropriately restricted replacement. Confirm its exact data revision as Cloud Infrastructure Admin using the DNS team’s allowed-write and sibling-denial evidence. Include a password-only rotation for the same principal and policy. Try enablement during rollout. Once Available, publish and withdraw a fresh reservation and verify the expected A and all TXT in the intended view. Exercise the second backend throughout.
   - On this disposable hub, record the UID of the OSAC-projected input Secret for the first backend and its approved revision R1. Delete that Secret using the authorized QE fixture while R1 is still current in the store. Let the installed controllers reconcile. Verify a new Secret UID, the same applied R1, and publisher readiness without admin confirmation.
   - Through the OSAC Secrets API, update the same credential ID in place to a properly scoped R2 and leave R2 pending. Withhold confirmation, remove the restored input Secret again and reconcile. Check the assigned resolver returns no keys, the input Secret stays absent and the backend reports unavailable even if the old operand Pod is healthy. Request a new publication and verify the IPv4 remains usable and no Service is created for it. Verify the existing control Service survives, then disable its tenant and observe local withdrawal. After the DNS team verifies R2, confirm that exact revision through the backend API. Verify delivery and readiness, re-enable the tenant and repeat the intended-view A/TXT and withdrawal checks. Use UIDs, revision and rollout status as evidence throughout.
8. In HUB, restart reconciliation between projection and feedback. Fail retrieval, then simulate a delayed operand Secret copy after a changed input Secret is projected. Leave the prior healthy Pod and completed Deployment at their old credential marker. Advance the Deployment template before replacing the Pod. On the same image versions, omit the expected marker or supply an unrecognized value. Check readiness and the reported applied revision before restoring each stage in order. Repeat with identical effective credential data and with a second rotation while feedback for the first is pending.

| Variation | Operator subscription and ownership check |
|---|---|
| Fresh hub | Enable the Operator subscription and choose its channel. Verify manual InstallPlan approval. Leave the initial plan pending, then approve and check that admission, CRD and webhook precede publisher activation. Present a subsequent candidate plan after the initial setup, withhold approval and verify the running image digests remain at their pre-upgrade values. After bootstrap create an unrelated application publisher. Exercise the guarded uninstall on disposable OpenShift. |
| Existing compatible Operator | Leave installation disabled. Record the subscription’s approval policy and the existing subscription, OperatorGroup, unrelated publisher and Secret UIDs. Before promotion, save a submitted Service UID, target and authoritative A/TXT for an enabled tenant. Publish two additional reservations to exercise release and disablement, one in a separate enabled tenant. Let OLM install the compatible update. While effective settings remain unverified for the old writer, attempt a fresh enablement, reserve an IP in the first tenant and restart OSAC reconciliation. Read settings, allocations, Service UIDs and infrastructure diagnostics. Release the extra allocation and explicitly disable the separate tenant during the hold. Restore verifiable settings and complete the rollout on the new images. Without editing the backend or first tenant, verify the waiting reservation’s authoritative A and every expected ownership TXT, then retry the fresh enablement. For a planned change to TXT naming, use the isolated FORMAT fixture defined in TC-D4-09. Before starting the alternate writer, close the registration, disable all assigned tenants and create a reservation during the drain. Withhold promotion until hub withdrawals are confirmed, the DNS team accounts for old writes under guard rail 5, and final authoritative cleanup of the original markers is verified. Resume service with the original qualified configuration. When qualifying a real format-changing replacement, repeat with its supported OSAC/publisher combination and verify the new attempt records exactly the new TXT names. TC-D4-09 exercises the separate case in which the alternate writer has already published. Test a generated publisher-name collision and a projected Secret-name collision in separately isolated backend fixtures. Upgrade, retire OSAC’s resources through the API and uninstall the OSAC release. |


##### Expected Results

- With tenant-settings permission alone the picker returns only open choices as ID and suffix, including before first assignment. No backend, zone references, credentials or cleanup details appear. Two registrations with the same suffix remain distinguishable by ID. A closed choice disappears on refresh. Submitting its cached ID fails with `FailedPrecondition` and preserves the previous selection. Omission and explicit true both produce a stored `closed=true`, including on a retried seed. The staged suffix stays out of the picker and direct assignment returns `FailedPrecondition`. An explicit false on Create or Update makes the qualified test registration assignable. An Update that omits the field preserves the saved value. A mask selecting it without a value returns `InvalidArgument` and preserves the state. The empty picker identifies the registration contact. Ten unrelated zones and multiple suffixes in one hosted zone are accepted. Empty, blank, duplicate, eleven-zone and nested hosted-zone inputs return `InvalidArgument`. A rejected Update preserves the running publisher and original configuration. Separate parent and child backends select only their own labeled sources.
- The backend Get returns its ID and metadata, the typed provider and zone settings, a credential reference, and output-only observed state. The publisher and Secret identify the same hub backend. Each domain Get returns its own `object.id` and effective `object.spec`, including the stored `closed` value. List includes both in `items`. After deletion, Get for the unused ID returns `NotFound` and only the surviving ID of the pair appears in List.
- Initially the Tenant Admin’s own-tenant List and a separately authorized provider-admin Get omit `status.dns.external_ip.assigned_suffix` and the CLI and console show “No domain assigned” for A. Once assigned, both reads return the surviving domain ID and its suffix (`a.dns.example.test` in the fixture). The CLI and console label the fields “External IP DNS naming” and “External IP DNS suffix”. The masked update enables A despite the stale ID in its input. The maskless update disables A. The explicit false preserves the saved domain ID and suffix. Clearing the assignment removes both, and reassigning the surviving registration restores both.
- B's update fails. A fresh Get still shows B disabled with no assigned suffix. Domain Create accepts the 54-`c` suffix (255 bytes on the wire for the ownership TXT name) and returns `InvalidArgument` for the 55-`c` suffix (256 bytes). The A name fits in both cases.
- The guest answers at the reserved IPv4 with the expected SSH host key. The deployed console shows Disabled on that allocation. The unit fixture renders the same label.
- Each premature enable returns `FailedPrecondition` and preserves the saved tenant state. A rejected Tenant create leaves no enabled tenant. With the expected source and zone settings running on all desired replicas and no old Pod running, both subscription cases admit enablement. A later outage preserves intent, local cleanup and IP use. The independent write and withdrawal check succeeds after credential rotation.
- Compatible updates in HUB admit new sources with different Operator or operand digests. Each incompatible or unverifiable fixture reports the failed prerequisite or capability and holds creates, repairs and retargets across restart. In the installed OLM case, the first tenant keeps its enabled setting, existing Service UID and target, and submitted status. Its new reservation gets an IPv4 and BackendUnavailable with no Service while any writer’s effective settings remain unverified. Explicit release and disable deliver withdrawal acknowledgements and retain outstanding cleanup. When the new rollout passes, the waiting source appears on its own, its authoritative address and ownership match, and fresh enablement succeeds. Infrastructure diagnostics identify the observed builds and the hold reason. For the seamless-upgrade check, the backend stays Available and the fresh Service is submitted during the rollout. Verify its A and all expected ownership TXT at the authority. A stale or incomplete signal holds new submissions. If the candidate exposes no qualified signal with that coverage, use the completed-rollout check exercised above.
- In the naming-change rehearsal the candidate writes no records before promotion. After withdrawal the affected tenants have zero active sources and claims, including for the reservation created during the drain. After re-enable, each eligible allocation has one FQDN claim, its attempt lists the active qualified configuration’s expected TXT names, and authoritative answers match its IPv4 and current ownership. Obsolete markers are absent and the unrelated publisher retains its records. The fixture exercises the drain procedure. Production promotion requires a supported and qualified candidate.
- The empty installation succeeds with no DNS objects. With credential files, the runner creates one typed credential. With an existing credential ID and no files, it binds the backend to that exact ID and creates neither a credential nor a revision. Each run yields one backend and one closed domain. Retries preserve their identities and the latest credential revision. No bootstrap Secret is created in Kubernetes. In the Helm fixture an unknown reference fails before resource creation, and retrying a partial seed yields one backend and one closed domain. In all three setups the resolver withholds the keys, the publisher input Secret is absent and the backend is unavailable until first approval. The installed publisher becomes ready after the exact approved revision reaches it. The domain stays closed throughout. Upgrade preserves the API edit and leaves the retired seed absent. The API creates one dedicated writer per backend. The original zone’s A and ownership TXT survive expansion and addition of the second writer. Unapproved, stale or overbroad candidates never reach the production-path resolver, projected Secrets or Pods. Refusal is visible through the backend’s pending revision. OSAC relies on the admin’s evidence for effective rights. The control backend continues publishing and withdrawing during both input Secret losses. Only the approved credential revision reaches the intended publisher. The applied revision advances when its use by every writer is established. Store failure retains the last working Secret and marks rotation pending. The applied revision stays at the prior value while the copy or Pod is stale, and enablement returns `FailedPrecondition`. For the evaluated credential-marker procedure, the current binding, matching markers and completed rollout are required for Available. Identical effective data can satisfy the check with the existing Pod. Stale feedback from the earlier rotation cannot acknowledge the later one. Collision attempts leave pre-existing objects intact and report an actionable reason. The shared subscription retains its approval policy through OSAC installation and removal, and its namespace, Secrets and unrelated writer retain identity and function after uninstall.

#### TC-D1-02: Reconcile existing and new eligible allocations

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** GO, DB, API, HUB, VITEST, VM, BM, DNS. **Preconditions:** Seed a detached reservation, VM and standalone bare-metal automatic allocations, automatic cluster API and ingress allocations, and a system default NAT allocation. Use trusted workload metadata. In GO, run the same trusted owner and endpoint combinations through allocation eligibility and compare the result with the expected included and excluded classes below.

##### Steps

1. Enable naming, then add another independent reservation. Include privately routed and internet-routable addresses in the test pool configuration.
2. Call `ExternalIPs/Get` for each eligible ID. Compare the selected Service's hostname and target annotations with `object.status.fqdn` and `object.status.address`. Inspect the hub for any ExternalIP publication Service belonging to either cluster endpoint or the system NAT allocation.

3. In the disposable DB fixture, inject the unexpected stored ExternalIP name `build_07` and create a distinct valid `build-07` in the same project. Change only the workload display name for a valid automatic allocation to `build_07` in a separate fixture. Exercise enablement, restart and disable/re-enable. Check allocation IDs, addresses and attachments, claims, intents, Services and the UI/CLI reasons. In the networking-enabled VM fixture, create a NAT gateway on a ready non-default VirtualNetwork with no existing gateway, using an allocated independent reservation with no consumer. Compare its saved FQDN, IPv4 and Service UID before and after. Remove the NAT gateway while retaining the allocation, then release the ExternalIP. At each transition sample the allocation, Service and authoritative A and both TXT records. Keep the system-created default NAT allocation as an excluded control.

##### Expected Results

- With naming enabled, the invalid allocation keeps its original resource identity, IPv4 and attachments. Get/List omit its FQDN and report `DNS_REQUESTED=False/InvalidDNSLabel`. The CLI and console explain the unusable stored name. Only the valid allocation claims and submits `build-07`. The invalid input creates no new attempt or Service on retry and completed disablement reports `Disabled`.
- Both address classes use the chosen suffix. Existing and new automatic allocations use the exact `auto-eip-<full-workload-uuid>` resource name even with unexpected workload display data. The independent reservation used by the NAT gateway retains its name, IPv4 and source. NAT creation and removal preserve the Service UID and authoritative address and ownership. Final reservation release withdraws those records. The system NAT allocation has no managed DNS Service.
- Neither cluster endpoint nor the system NAT allocation receives an ExternalIP publication Service. Both cluster endpoint names and addresses retain their original values.

#### TC-D1-03: Disable one tenant while another publishes through a shared or separate registration

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** VM, DNS, BROWSER. **Preconditions:** Run once with one registration, publisher and authoritative zone shared by two tenants and once with an independent registration, credentialed publisher and zone for each tenant. Grant the runner authoritative read access in both setups. Start both tenants disabled and reserve `payments` in each tenant’s project.

| Variation | Tenant assignments |
|---|---|
| Shared registration | A and B receive the same registration ID, suffix and publisher. |
| Separate registrations | Each receives its own registration, zone and publisher. |

##### Steps

1. As Cloud Provider Admin, call `Tenants/Update` for each tenant with its assigned `spec.dns.external_ip.dns_publication_domain_id` and `spec.dns.external_ip.enabled=true`. Keep both enabled. Save each reservation's FQDN and IPv4 from `ExternalIPs/Get`. On the hub, record the UID and namespace/name of the Service selected by its assigned publisher.
2. Query each name in its assigned zone until its authoritative A and ownership TXT match that tenant's IPv4, publisher and Service. Save the full A and ownership TXT RRsets for B before proceeding.
3. In the shared-registration browser run, turn naming off for A, read the inline guidance before Save, and cancel. Verify A remains enabled and its Service UID and A/TXT are unchanged. Repeat and save. In the separate-registration run, set `spec.dns.external_ip.enabled=false` for A alone, masking only that leaf. After Fulfillment records local withdrawal, read the allocation by ID and in the tenant list. Refresh its CLI and console views and the tenant settings. Check these fields independently of authoritative cleanup. Poll A’s authoritative A and TXT for cleanup. Query B’s A and TXT alongside each poll and after B’s next publisher reconciliation. Read both tenants’ settings and allocations again.

##### Expected Results

- With both tenants enabled, each FQDN ends in its assigned suffix and each authoritative A contains exactly its reservation's IPv4. Each TXT identifies that zone's publisher and that allocation's Service.
- Before Save the console identifies the tenant, explains that clients relying on its names may lose access as DNS records and cached answers disappear, and states that IPs and attachments stay in place. Cancel sends no settings update. After saving and local withdrawal, A’s `ExternalIPs/Get` and `List` responses omit `status.fqdn` and carry `DNS_REQUESTED=False` with reason `Disabled`. Its CLI and console show `Disabled` and no DNS name. The allocation keeps its ID and IPv4, and tenant settings still show the assigned suffix. A’s authoritative A and TXT pass the cleanup check by the deadline.
- B remains enabled with its original suffix, FQDN and IPv4. At every sample, B's A set and ownership TXT match the saved answers. A missing record, changed IPv4 or changed ownership in B fails isolation. The shared-registration run also requires distinct project tokens and the original B Service UID, publisher and both ownership TXT markers at each checkpoint. A’s completed withdrawal leaves the shared publisher serving B.

#### TC-D1-04: Save ExternalIP DNS settings through the installed Enclave Wizard

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | high | manual |

**Execution:** WIZARD. **Preconditions:** Enclave QE records the installed Wizard and OSAC plugin build IDs and installer chart version. The Enclave plugin owner confirms that this build consumes the candidate chart schema containing `externalDNS.enabled`, `externalDNS.channel`, `networking.dns.backends`, `networking.dns.domains`, `networking.dns.caasWriteScopes`. An older schema or a missing compatible build blocks this run. Use two disposable installations, an offered channel and a test zone. Start the first with empty stores. For the second, use a prepared test Fulfillment database and its matching secret store. Create the typed credential through the target OSAC Secrets API in preparation, save its returned ID, and retain both stores for the first Helm release being tested. That release must have no completed seed. Protect all credential material throughout.

##### Steps

1. Open the OSAC configuration in the installed Wizard as infrastructure admin. Check the default subscription setting. Enable it and choose the test channel. Run each starting state below and save the resulting settings. For a seeded registration, first omit the required zone and attempt submission.
2. Apply the valid settings through the Wizard. Compare its saved choices with the user-supplied Helm release values. Check the installed Subscription channel. Read the backend and domain lists as infrastructure admin before and after the action specified for that row.

| Variation | Installer inputs and action |
|---|---|
| Empty installation | Omit both optional seed lists. After the Wizard finishes, verify both resource lists are empty. From the authorized deployment runner use the post-install API bootstrap from TC-D1-01 step 6. Check the returned OSAC credential ID, backend and closed registration. The Wizard receives no provider keys. |
| Staged first install | Use the pre-existing OSAC credential ID in a backend seed. Supply the verified CaaS scope row with authority/view ID, evidence reference and subtree `clusters.<test-zone>` for the staged hub. Correct the missing zone, supply the suffix and omit `closed`. Let the Wizard finish the first bootstrap against the prepared stores. Read the seeded backend and domain and check the hub for its input Secret. With the registration still closed, use the infrastructure-admin DNSBackend update to confirm the verified credential ID and exact current data revision. Read the backend and check the input Secret and publisher rollout again. |

##### Expected Results

- The Wizard starts with the subscription disabled, exposes the two subscription inputs, both seed lists and the optional shared writer-scope list and, when a seed is entered, rejects the incomplete registration with a message identifying the missing zone. The invalid submission produces no installer change.
- Both installations use the selected channel. The empty installation becomes ready without a DNS credential or any seeded DNS objects. Its later API-created backend uses the returned credential ID. The fresh installation leaves CaaS coordination unset. The staged installation preserves the backend reference, zone, suffix and complete verified CaaS scope row through Helm. It returns exactly one seeded backend bound to that ID. Before first confirmation, the seeded backend shows its pending revision, has no applied revision, is unavailable for publication and has no hub input Secret. After confirmation, that revision reaches the publisher and the backend becomes available once rollout is verified. Both domain registrations still default to `closed=true`. Saved Wizard values, Helm release values and captured evidence contain no DNS credential data.

### D2 — Stable names and eligibility

#### TC-D2-01: Assign stable names across projects and tenants

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | high | automated |

**Execution:** GO, DB, HUB. **Preconditions:** Assign one open domain registration by ID to two tenants. Reserve `payments` in the same project path in both tenants and in two distinct nested projects with the same leaf in one tenant. Include a root Project and two concurrent reservations in one previously unused project. Attempt a public create and update setting the system token. In the DB/HUB fixtures use distinct valid ExternalIP names of 48, 49 and 63 characters.

##### Steps
In GO, compose exact FQDNs from known Project tokens. Test ExternalIP names of 48, 49 and 63 characters. Also inject an invalid 63-character stored name containing an underscore beyond position 48 to exercise syntax validation before length.
1. Read the assigned FQDNs, repeat reconciliation, and compare a restarted controller's assignments for those same allocations.
2. Compare the middle label on both concurrent reservations. In DB force the first token draw for another Project to collide with the existing token, then supply a fresh candidate. Read the stored ExternalIP names, outcomes and intents for each length. Inspect the selected Services. Delete the other Project after withdrawal, prune eligible allocation history in the fixture, then restart. Force its retired token to be the first candidate for a new Project while a concurrent caller requests that Project’s first allocation.

##### Expected Results

- The middle label matches `^[a-z2-7]{5}$` and omits literal tenant and project names. The two reservations in one tenant/project share the same persisted token before and after restart. A forced collision leaves the existing scope’s token intact and assigns a different token to the new scope. Different tenants and full project paths receive distinct tokens. The readable part of a short name is unchanged. The persisted value belongs to the Project, including root, and user input cannot select or modify it. The retired token stays unavailable after history pruning. Both callers in the new Project receive the same fresh token. Previously issued live tokens do not change.
- The exact 48-character name publishes, and the typed ownership TXT first label is 63 octets. The valid 49- and 63-character names report `False/DNSLabelTooLong`, preserve their original resource names and IPv4s, and produce no FQDN, claim, attempt or Service. The malformed input reports `InvalidDNSLabel`. Both tenants reference the same registration ID, while different Project tokens yield distinct FQDNs for `payments`.

#### TC-D2-02: Distinguish coexisting names, label errors and actual conflicts

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** GO, DB, HUB, VM, BM, VITEST, BROWSER, DNS. **Preconditions:** Use the same enabled domain for independently named and automatic addresses. For the known-conflict case, prepare the protected former-writer fixture from TC-D4-08. Record the expected Project token and each allocation ID, address and generated Service identity.

##### Steps

1. With DNS off, reserve `payments` and create a same-named VM with automatic access in the same project. Wait for both IPv4s. Enable naming and repeat in a fresh project with DNS already enabled. Repeat for standalone bare metal. Use the complete VM or bare-metal UUID from the API to build the expected automatic label independently.
2. Read both ExternalIPs via API, CLI and console. Compare their names, DNS reasons and selected Services. After convergence query the A and every expected TXT for both FQDNs. Release one allocation and verify the other’s address and ownership survive. Recreate a same-named workload and compare the old and new automatic FQDNs.
3. In DB/HUB disable naming with two published sources and delay their matching withdrawals. Replay stale feedback, attempt re-enable, acknowledge just one and retry, then acknowledge the other. Restart and create an allocation while disabled. Re-enable under the same suffix and recheck all eligible names. Repeat with one source whose first submission feedback was lost.

4. In DB/HUB, release a manual `payments` reservation and keep its archived writer unretired as in TC-D4-08. Reserve `payments` again in the same project under the replacement writer. Read the proposed FQDN, status, attempts and selected Services through restart. In one run release the blocked reservation. In another retire the old writer with verified evidence and allow the waiting allocation to retry.

5. In DB, move a single allocation between two views with the same suffix after matching withdrawal. Replay the former view’s withdrawal after reacquisition. At the claim-storage boundary, attempt a concurrent insert for the same final FQDN in the former view. Inspect the live claim and the history for both destinations.
6. Exercise manual `a-web`, `aaaa-web`, `cname-web`, `ns-web` and `external-dns-web` before and after enablement, with `web` already published. Include `api-web` and `team-a-web` as eligible controls and a valid 49-character name beginning with `a-` to confirm reason precedence. Disable, re-enable and restart. On deployed VM/BM paths create workloads named `cname-web` and `ns-web` with automatic access.
7. In BROWSER and VITEST check the actual reason-specific message, FQDN visibility and IPv4 copy action for an overlong reservation, a reserved prefix and a known protected-name conflict. Before creating a manual reservation in the console, check that the name field explains the 48-character DNS limit and all five reserved prefixes with naming both off and on. Check reservation-create CLI help for the same guidance. Submit a valid 49-character reservation, verify creation succeeds, and read its status through the public API. Check the full automatic FQDN can be copied from allocation and attached workload details. Check the automatic-access details explain workload replacement and recommend a separate reservation for a name that must survive it.

##### Expected Results

- Each same-named pair provisions normally. Its two Services publish `payments.<token>.<suffix>` and `auto-eip-<full-workload-uuid>.<token>.<suffix>`, each with its own IPv4 and ownership markers. Recreating the workload changes its automatic label. A VM or bare-metal display name beginning with a reserved prefix does not affect its valid automatic ExternalIP.
- Each re-enable with an outstanding matching withdrawal returns `FailedPrecondition`. An unacknowledged intent retains its claim even when its first feedback is missing. Completed disablement leaves zero claims and Services through restart. Each eligible allocation present on re-enable, including the new one, publishes its own exact resource name. History, Project token, addresses and attachments survive.
- While the former writer blocks reuse, the replacement reports `NameConflict` with its proposed FQDN and a usable IPv4. It emits no publication attempt or Service. Releasing it creates no withdrawal. In the retry run, verified retirement permits publication and the authoritative A/TXT identify the replacement. The contested-name UI shows **DNS name conflict** and **Copy IP address**.
- The final FQDN is unique deployment-wide across the view move. Late feedback cannot delete the new claim or its history. Manual names with reserved prefixes report `ReservedDNSPrefix`; a valid 49-character label reports `DNSLabelTooLong` even if it also begins with a reserved prefix.
- For either label rejection, Get/List omit the FQDN, the UI and CLI identify the reason, and the console keeps **Copy IP address** available. No claim, attempt or Service is created on enable, retry or restart. **DNS name too long** states the 48-character limit.
- The original resource names, IPv4s and provisioning and attachment behavior are preserved in all allocation modes. The eligible controls receive their ordinary FQDNs. The A and both TXT records for `web` identify only the eligible `web` allocation throughout the deployed check.
- The cross-view move frees the former claim during disablement and reacquires the FQDN for the destination view on enablement. The competing transaction cannot claim the same A in another view. Delayed feedback preserves the winner’s claim, the new Service intent and the former cleanup entry.

### D3 — Coexistence and ownership

#### TC-D3-01: Preserve foreign records in a shared authoritative zone

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | critical | automated |

**Execution:** VM, DNS. **Preconditions:** Enable ExternalIP DNS with internal VM DNS disabled. In the disposable authoritative zone, seed separately owned controls in a sibling subtree, including API, internal API, wildcard ingress and an unrelated A/TXT pair. Save the authoritative RRsets and TTLs.

##### Steps

1. Create an eligible detached reservation in `access.<test-zone>`. Wait for the DNS source and authoritative A and both TXT records.
2. Release it, wait for authoritative removal and repeat the saved queries, including a new hostname covered by the wildcard.

##### Expected Results

- Only the reservation’s records appear and disappear. The seeded RRsets, ownership and fresh wildcard answer remain correct. This fixture proves record preservation. TC-D3-03 runs actual CaaS publication and deletion.

#### TC-D3-02: Deny unauthorized publication sources

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

**Execution:** HUB, KIND. **Preconditions:** Use the deployment's configured security controls and an unprivileged identity with permission to create an ordinary Service in another watched namespace.

##### Steps

1. From another watched namespace create, modify and delete a selected Service, including adding, removing and exchanging the reserved label. Test forged publisher annotations in tenant input. Before activating or expanding a publisher, seed an unexplained existing match and a broad second ClusterIP publisher. Try to enable naming. On Kind, verify the owner reference matches the same-namespace hub ExternalIP’s API version, kind, name and UID. Disable DNS while the parent stays live and check explicit child deletion. In a separate garbage-collection fixture create an owned child, attempt to delete it as a tenant, then remove the parent with production admission active and only Kubernetes garbage collection performing child cleanup.
2. Reconcile the real OSAC source using the controller identity. Add `{key: osac.openshift.io/dns-publisher, operator: DoesNotExist}` to the second writer’s existing Service label requirements. Check a source from each of two OSAC publisher IDs, an ordinary annotated Service matching the existing selector and an ordinary Service outside that selector. TC-D3-01 owns the deployed check of unrelated DNS records.

##### Expected Results

- Admission rejects unauthorized selected-Service mutations and admits ordinary Services. The controller derives its label, FQDN and target from trusted allocation intent. OSAC flags preexisting unexplained matches and known selector overlaps. After correction the dedicated selector matches only its assigned Services. The second selector excludes both OSAC publisher IDs and continues to select only ordinary Services matching its original requirements. In the deployed TC-D3-01 run verify the unrelated records survive publication and withdrawal.
- The OSAC controller can create its labeled source. The Red Hat publisher can read it. The tenant cannot read provider credentials. Both explicit withdrawal and garbage collection of the owned child succeed. The tenant delete is denied, and the control Service survives.

#### TC-D3-03: Verify both independent DNS lifecycles in disjoint Route 53 subtrees

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-4, IC-8 | critical | manual |

**Execution:** CAAS. **Preconditions:** Use one disposable hosted zone and two IAM identities, scoped to `clusters.<test-zone>` and `access.<test-zone>`. Use the standard CaaS template, allowed cluster base, real `DNS_CLASS=dns.route53.dns`/`DNS_ZONE`, Red Hat AWS publisher, two endpoint allocations and a test tenant whose ExternalIP naming can be enabled after a Cluster is already serving. Configure `DNS_ZONE` for the actual hosted zone and the CaaS base domain within `clusters.<test-zone>`. Verify both identities map to the same hosted-zone ID. Use an authorized client for the fresh ingress lookup. Record effective settings, build IDs, HostedCluster name, authority and identity policy.

##### Steps

| Variation | Lifecycle to exercise |
|---|---|
| Cluster survives ExternalIP release | Run steps 1 and 2. |
| ExternalIP survives Cluster deletion | Run steps 1 and 3. |

1. In the disposable zone exercise create, update/upsert and delete with each identity. Use owned scratch records for allowed mutations and pre-created sibling controls for denied ones. Cover A, both TXT formats and literal wildcard ingress as applicable. Attempt a mixed allowed/denied change batch. Require authorization denials and unchanged sibling controls.
2. **ExternalIP introduction and release with live cluster.** Start with CaaS alone. Provision a Cluster through its usual path and save its authoritative API, internal API and literal `*.apps` RRsets plus a fresh ingress lookup. Try opening the first ExternalIP registration with incomplete boundary evidence. After recording the verified bounds, open it and enable ExternalIP naming for the tenant. Create and release a reservation, checking its A, both ownership TXT, IPv4 and Service identity. Repeat the CaaS checks through the refused open, onboarding, publication and withdrawal. Keep the existing cluster, its DNS settings and credentials in use.
3. **Cluster deletion with live ExternalIP.** Start with naming enabled and the reservation published. Create and delete a disposable cluster using its normal API and AAP lifecycle. Wait for deletion and authoritative cluster cleanup. Check the reservation’s Service UID and owned RRsets before, during and after. Release the fixture reservation at the end.

##### Expected Results

- Each identity can mutate its own records and the provider denies cross-scope writes. Both deletion orders remove only the departing consumer’s records. Capture AAP outcomes and authoritative answers from both subtrees. An unavailable provider pair blocks this qualification. Route 53 evidence applies only to the tested configuration.

#### TC-D3-04: Serialize conflicting writer configuration changes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | critical | automated |

**Execution:** DB, INSTALL. **Preconditions:** Use real PostgreSQL with two authenticated admin sessions and the disposable OpenShift install fixture. Configure two verified sibling scopes in one authority/view, an unrelated authority, a live allocation and an archived attempt.

##### Steps

1. Race a registration open through the API against an installer update that widens the CaaS scope into it. Exercise both commit orders, including an alias for the same physical authority. Check identical, ancestor and descendant suffixes, a sibling sharing only a text ending, and a wildcard within a registered subtree.
2. In INSTALL, stage a supported scope change using the [installed lifecycle](#openshift-installer-lifecycle) on a fixture with no in-use CaaS settings frozen by a live Cluster. Interrupt first after staging but before writer mutation, then in a separate run after the actual writer switches but before confirmation. Restart Fulfillment. As Cloud Infrastructure Admin, read applied and pending bounds, age, blocker and revision through `DNSWriteScopes/Get`. Inspect the running writer and credential revision. At each interruption try competing registrations in both protected scopes, stale and premature confirmation, and a valid update and ongoing DNS control on an unrelated authority.
3. At each interruption exercise both outcomes through the [installed recovery path](design.md#changes-to-shared-dns-configuration). Reapply the staged or previous values using the same installer release, then submit the evidence and expected revision through `DNSWriteScopes/Update`. For a pre-switch cancellation, prove the candidate never gained access. For post-switch rollback, include a record the candidate wrote in the disposable scope. Keep a departing write unsettled, fence further writes, then settle it and verify cleanup before releasing the outgoing bounds. Drop a successful confirmation response and reread before retrying. Use controlled provider outcomes in INSTALL to exercise the real admission and rollout operations. TC-D3-03 checks live provider permissions and DNS.

##### Expected Results

- At most one incompatible change can commit. An unsafe request returns `FailedPrecondition` before changing the running writer. Stale revisions return `Aborted`. Conflicts against either scope and confirmation with missing evidence fail while pending. Both bounds survive restart and partial rollback. Only the verified outgoing scope is released. Rereading after a lost response returns the applied revision and a retry cannot apply it twice. Related allocations keep their IPs and unrelated configurations proceed. No Cluster lifecycle call depends on the configuration operation. The unrelated authority accepts its own update and continues serving its control.

#### TC-D3-05: Validate effective writer scopes before installer rollout

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | critical | automated |

**Execution:** HELM, INSTALL, DB. **Preconditions:** Use the OpenShift installation procedure and real scope admission. Include ClusterOrder settings and effective direct-writing template values for NICo or CI. Use verified sibling subtrees, one incomplete scope and a fresh ExternalIP-only control. Include an identity entitled to the entire zone whose template declares only a narrower base.

##### Steps

1. Render missing and populated scope data. On the installed system create or update a closed registration with known equal or nested bounds and expect refusal. With missing evidence or unbounded template overrides, stage a closed registration and try to open it. Set verified disjoint bounds in Wizard or Helm, upgrade after seeding completed and open the registration.
   - **Separate OSAC deployment.** Use DNS-team-verified bounds for an ExternalIP publisher managed by a different Fulfillment service in the same authority/view. Exercise the installed local admission API with controlled evidence of the remote writer’s effective permissions. Try Create with a closed registration inside its subtree. For Update, begin with a previously valid closed registration and supply fixture evidence that the remote writer’s permissions now overlap its suffix. Submit an otherwise valid metadata-only Update at the current version. Compare registration and scope state before and after each call.
2. Through the installer attempt to widen effective base domains or replace credentials without matching verified scope. Repeat a shrink while an outgoing write is pending. Compare deployed template settings and registration state before and after each refusal. Retry a qualified change; simulate a failed rollout and verify the old bounds remain protected.
3. Install and upgrade a CaaS-only OpenShift fixture using `PROFILE=caas-ci NS=osac` and the installed Helm lifecycle, with no ExternalIP Operator, backend, domain, credential, or scope registration. Verify no ExternalIP prerequisite runs. Separately, qualify and open an exclusive ExternalIP destination without CaaS. On an established shared configuration omit a scope value during upgrade and verify the persisted bounds still protect it. On the participating shared installation with a live Cluster, attempt changes to the driver, zone and both base domains and removal of an in-use allowed base. Verify refusal before rollout and successful cleanup with the original settings.

##### Expected Results

- Rendering preserves declared bounds and evidence references. Unsafe managed changes stop before the writer is modified. A zone-wide identity cannot qualify on the strength of its narrower template setting. A fresh exclusive ExternalIP deployment has no CaaS dependency. For the separate-deployment fixture, both calls return `FailedPrecondition`. The rejected Create adds no registration, and the rejected Update preserves the existing metadata, version and closed state. Neither call changes the applied or pending scope revisions or the running publisher configuration. Separate zones or provider-enforced sibling subtrees can be admitted. Unknown scope, credentials or effective rights cannot authorize sharing.

### D4 — Allocation lifetime, cleanup and recovery

#### Two-writer retirement fixture

TC-D4-04 and TC-D4-08 require two available OSAC publishers in one authority/view, with separate credentials, distinct TXT owner IDs and disjoint Service selectors. Verify the runner can query the intended authority while each writer’s provider access is controlled independently. The cases specify which writer owns the unrelated control and which request to interrupt.

#### TC-D4-01: Keep a reservation's DNS across detachment and moves

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | critical | automated |

**Execution:** VM, DNS, API, BROWSER. **Preconditions:** Use a named reservation and two VMs. Before the first attachment, save the allocation ID, FQDN and IPv4. Query the intended authority and verify the A and TXT against the allocation, configured publisher and selected Service. Save the TXT publisher ID and Service namespace/name as the ownership baseline. Create both VMs with automatic external allocation off. Wait for Running, Ready and the primary network attachment address before a separate manual attachment.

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

**Execution:** VM, DNS. **Preconditions:** Networking QE uses an isolated Infoblox zone with one reusable IPv4, an independent reader in the intended view and control over only the publisher’s provider connection. Keep the publisher Pods running with access to the Kubernetes API. Capture time-correlated hub and publisher observations for the reconciliation passes. Save the original allocation and Service identities, its authoritative A and all ownership TXT, an uncontested survivor’s FQDN and address, and unrelated tenant and foreign-owner controls. Include a second published reservation with a distinct name to release without replacement.

##### Steps

1. Block the publisher’s access to Infoblox while leaving the QE reader connected. Disable naming and release both reservations marked for release. After the first release completes, reserve its name and exact IPv4 for a new allocation. Create another eligible allocation with a different name while naming is off.
2. After Fulfillment records the matching hub withdrawals, re-enable the same suffix and restart the OSAC controller. Keep provider access blocked. Read the selected Services on the hub. Verify the retired Service is absent and only the replacement requests the reused FQDN. Record the replacement Service’s namespace, name and UID. Verify its hostname and target annotations match the original FQDN and IPv4. Independently query the intended authority. Require the original A and every expected TXT identifying the retired Service at this checkpoint.
3. Wait for any in-flight blocked pass to end before restoring provider access. Keep the selected sources stable. Save the timestamped selected-Service snapshot, the end of the blocked pass, the time access returned and the next pass from the publisher log or lab trace. Establish that the first successful pass for the reused FQDN saw only the annotated replacement and that no withdrawal-only pass succeeded first. If the lab cannot establish the order, record this timing as unverified and repeat before qualification.
4. Poll A and every expected TXT in the intended view for the replacement, survivor, new allocation and retired distinct name. Sample the controls alongside them. Record any temporary loss of the reused name for D4.

##### Expected Results

- After the delayed timing is established, the A must converge to exactly the reused IPv4 and every expected TXT must identify the publisher and replacement Service by the deadline. A missing TXT, an unexpected ownership value, or either TXT naming the retired Service fails the handoff even when the A answer is correct.
- At convergence the survivor has its original FQDN and address, and the allocation created while disabled has its own FQDN and address. Each TXT identifies its current Service. The distinct name released without replacement passes the authoritative cleanup check. Both controls match their saved values at every sample.

#### TC-D4-03: Move between accessible publication domains

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | high | automated |

**Execution:** HUB, API, VM, DNS. **Preconditions:** Both domains are reachable. Use an attached allocation and controls in both domains. For the deterministic race, use the Envtest client to hold a create or repair at the API boundary. Use trusted feedback fixtures in the API suite. Run the actual move and DNS checks on the VM deployment.

##### Steps

1. Try to change the domain while enabled. As Cloud Provider Admin, disable A with a settings-only update. In HUB, hold an old Service create before it reaches the API, then repeat with a patch paused after reading the old UID and resource version. In API, try a domain change, clearing the selection and re-enabling with no acknowledgement while the Service list is empty. Deliver a withdrawal acknowledgement for an earlier revision and one for a replaced hub UID. Retry each operation.
2. Resume the old write on each side of the current withdrawal acknowledgement, including across a controller restart. Read the Service and its annotations directly. In VM, hold old Service deletion, disable naming and retry a switch twice. Release the hold without another tenant call. Wait for feedback on the current hub UID, generation and withdrawal revision. Select the new domain and re-enable. Compare the allocation and attachment IDs and check both authorities and the permitted client. With the destination backend already Available, hold the former backend unavailable and verify its Service can still be withdrawn. Attempt a switch before its matching acknowledgement arrives. As the provider admin, refresh the Tenant read before withdrawal, after current acknowledgement and claim release, and after selecting the disjoint destination while old DNS remains unverified.
3. In the API and HUB portions of each move, exercise disable with the former registration closed for loss of qualification and with the publisher unavailable. Withhold hub feedback. Read A’s saved disabled setting, domain and pending withdrawal. A move, clear and re-enable still wait for the current acknowledgement. Restore hub feedback independently of publisher readiness and confirm local withdrawal. Tenant B on the same registration retains its sources and allocation throughout.

##### Expected Results

- Every premature attempt returns `FailedPrecondition` and preserves the selection. A late create supplies no DNS name and is cleaned up. The stale patch cannot publish or remove a successor. For these disjoint record names, the retry succeeds after all current hub acknowledgements while provider cleanup continues. The tenant summary changes from `WAITING_FOR_WITHDRAWAL` to `AWAITING_DNS_VERIFICATION`. The successful disjoint move and re-enable leave unverified former attempts visible in that summary. TC-D4-08 covers names shared with a different writer. The destination resolves to the original IPv4, old owned A/TXT records eventually disappear, and attachment IDs and control records stay unchanged.

| Variation | Additional action or expected outcome |
|---|---|
| Move within one zone | New suffix in the same zone serves the new name. |
| Move between zones | The new zone serves the new name. The former zone drops the old name. |

#### TC-D4-04: Retain old-zone cleanup and reject stranding configuration

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** DB, API, VM, BROWSER, DNS. **Preconditions:** Publish two allocations in the former zone, one to retain and one to release. Save their allocation IDs, IPv4s, FQDNs, publisher and Service identities and domain ID. Derive each destination name from its existing readable and scope labels and the destination suffix. Use the [two-writer retirement fixture](#two-writer-retirement-fixture). Keep the second publisher active and save the A and TXT for an unrelated name it owns. Once the initial writes finish, deny new connections from the original publisher before they reach the former authority. Use a fixture that can demonstrate this ordering so the outage leaves no ambiguous accepted writes for the routine retirement. Keep the destination reachable and allow the authorized DNS test client to query the former authority.

##### Steps

1. As the Cloud Provider Admin, disable naming, wait for the hub withdrawal acknowledgements, select the destination and re-enable naming. Release one allocation with its tenant credentials. As the Cloud Infrastructure Admin, list live and archived ExternalIPs by former domain ID across all pages. Check that the allocation ID, publication revision, name, zone and publisher identify each outstanding entry in the CLI and console.
2. As the Cloud Infrastructure Admin, set `spec.closed=true`. Query both former names and the second publisher’s control name. With the old TXT owner still present and the local withdrawals acknowledged, leave the retirement evidence unverified and try Delete. Read `metadata.version` and `status.cleanup_revision`. In DB, change an archived entry’s ownership evidence during the authoritative DNS check. Use the latest domain version but submit the earlier cleanup revision and the reference to that DNS check. Separately submit the latest cleanup revision with a stale domain version. Check both before retrying. With the second backend still serving the same authority and view, retry removing the original writer. Its outstanding cleanup must still block removal.
3. Restore publisher access while keeping the retiring registration closed. On a second live registration of the same publisher, submit a fresh, disjoint reservation while the first registration is closed and its verification is outstanding. Capture publication of its exact A and expected ownership TXT in its view and recheck them after retirement. Rehearse the routine drain without per-request Grid audit data. Record the hub withdrawal revisions, how each issuing replica advanced beyond the old sources or was fenced across restart, and any publisher errors during the drain. Verify the injected connection failures occurred before provider acceptance. From the authorized DNS client, check both former A records and every expected ownership TXT in the intended view. TC-D4-08 separately exercises an accepted or in-flight write with an unknown outcome. As the Cloud Infrastructure Admin in OSAC, read the current revisions and attest to that evidence with `spec.retirement_acknowledgement`. Read back the audit evidence after a simulated lost response. Race a material history change against Delete. Verify changed evidence again if the change committed first. Leave the survivor published at its destination.
4. In a separate fixture, use a dedicated backend, credential and registration with one published reservation. Save the allocation ID and authoritative A/TXT. Block only this writer’s DNS access, close its registration, disable tenant naming, wait for the matching hub withdrawal and clear the tenant’s domain assignment. Attempt to remove the authorized zone, delete the registration and backend, and delete the referenced credential. Release the fixture’s only reservation and repeat all four attempts while its old DNS records remain. Find its outstanding history by archived allocation ID. Restore writer access, establish settlement, verify final authoritative cleanup, record the retirement acknowledgement, then retire the fixture’s resources in dependency order.

##### Expected Results

- Delete with outstanding use or unverified entries returns `FailedPrecondition`. Both stale attestations return `Aborted`. Neither verifies any entry. A successful acknowledgement records the authenticated actor, server time, evidence reference and exact checked revision on the matching entries. Archiving unchanged evidence preserves verification. A material change invalidates verification for the affected entry. Concurrent Delete cannot succeed on an obsolete snapshot. The live registration on that same publisher publishes the fresh name during retirement and preserves its A/TXT afterward. The Cloud Infrastructure Admin can attest to the routine drain and authoritative results without individual WAPI transactions. If the team cannot establish a clean drain or account for a potentially late write, withhold acknowledgement, retain cleanup access and escalate. Coordinate maintenance if the scope cannot be isolated. A static answer for a pre-existing record cannot pass the live-update check.
- By the recovery deadline, both former names and the released allocation's destination name pass the authoritative cleanup check. In the destination the survivor's A set contains exactly its saved IPv4 and its TXT identifies the destination publisher and Service.
- While the original TXT owner remains, Delete returns `FailedPrecondition` and the original publisher retains its credentials. The second publisher’s control name retains its saved A and TXT before and after retirement. Each unsafe OSAC edit leaves the old writer, its access and independent control records intact. After retiring all referring domains and satisfying outstanding cleanup, retire this backend. Only its managed publisher and projected Secret disappear. Any source credential referenced by another backend remains.
- In the single-reservation fixture, each premature removal returns `FailedPrecondition` before and after the final IP release. The archived attempt remains visible. OSAC preserves the writer configuration and credential reference so it can finish cleanup when DNS access returns. The survivor in the main fixture continues to resolve at the destination.
- Local withdrawal alone never reports authoritative confirmation. For a reused name accept the replacement’s exact A/TXT after verifying the former allocation no longer owns it. After all dependencies and outstanding checks clear, deregistration succeeds with an auditable acknowledgement.

#### TC-D4-05: Recover a missing Service and reject stale feedback

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Execution:** FEEDBACK, DB, HUB, KIND, API operator, FEEDBACK-INSTALL, VM. **Preconditions:** Save current hub ExternalIP UID/generation, DNS intent and Service UID/resource version. Arrange delayed feedback and deletion. Use a live claimant and a replacement allocation with the same FQDN. Include an allocation whose first publication feedback is held and a reservation blocked by an unretired former writer that never acquired a claim.

##### Steps

1. Remove a live claimant’s Service using the authorized test identity. Restart reconciliation before repair feedback persists. Observe recreation without reallocating the IPv4 or relaunching Fabric provisioning. Repeat after intentional disable or release, including replaying the old watch event.
2. Reject the controller’s Service create and delete in separate test passes. Verify the tenant sees the submission failure while the address stays usable. Verify failed deletion holds release and retains the old destination for the Cloud Infrastructure Admin. Restore permission and observe both retries finish without a tenant edit.
3. Move A→B→A. In the HUB test fixture, inject a replacement hub ExternalIP with a new UID and the same generation as the original. Replay the original object's DNS feedback and a delayed delete using the stale Service UID/resource version. Check that the replacement's Service and the reservation's DNS status survive the replay. The fixture supplies the replacement solely to test stale feedback. In the FEEDBACK unit tables, pass the same old/current identities without API clients and verify the selected condition before exercising the HUB write.
4. In the DB fixture, commit a `web` intent for the evaluated Infoblox configuration with hub projection paused. Read the single FQDN claim and its attempt before any Service write. Expect both `external-dns-web` and `external-dns-a-web` under the same project and suffix on that attempt. Restart and check the saved names. Hold first feedback after the hostname and target reach the Service. Release the reservation immediately, restart the controller, and finish local withdrawal before delivering that first observation. Repeat with a lost response to the annotation patch. Inspect the archived former destination by domain ID. Release the never-winning contender as a control. In the disposable VM deployment, start with a detached reservation, interrupt the feedback path before enabling naming, and release after observing the annotated Service directly. Restore feedback and wait for the archive. Use HUB fixtures for precise replay ordering. Hold DNS feedback while the public allocation is deleting but the hub parent still exists. Restart before the receipt is saved and inspect the order of feedback persistence, hub deletion and Fabric release.
5. In API operator, verify a pool reaches Ready through actual operator feedback. Public ExternalIP creation returns `FailedPrecondition` and creates no DNS Service. In the networking-enabled FEEDBACK-INSTALL fixture, seed the IPv4 and qualified backend prerequisites, then let the real OSAC controllers generate all DNS feedback. Compare the created Service UID and DNS revision to Fulfillment history and read the matching FQDN and `True/Requested` through the public API. Disable naming, wait for Service deletion and the matching hub withdrawal, then verify the public read omits the FQDN and reports `False/Disabled`. The VM run exercises the same path with real address allocation.

##### Expected Results

- Exactly one correct source exists for a live claimant; after intentional withdrawal there is none. Trusted tenant/owner, FQDN and IPv4 match the allocation. Old events cannot delete a replacement Service or change DNS, allocation or attachment status.
- Before the annotation patch the reservation is Pending and the empty Service requests no DNS record. The attempted destination survives release, with allocation ID, publication revision, FQDN, IPv4, domain, publisher, the original expected TXT names and expected Service name. A missing UID stays unknown until correlated evidence identifies it. Delayed submission cannot revive the name, supersede withdrawal or change the successor. No withdrawal exists for the never-winning contender. TC-D4-02 verifies the final authoritative owner. The hub can deliver withdrawal during public deletion without resetting allocation lifecycle. No hub deletion or Fabric release starts before Fulfillment durably saves the current acknowledgement. The hub finalizer checks child absence and attachment/NAT dependencies before Fabric release.

#### TC-D4-06: Upgrade with existing reservations and drain before rollback

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-5 | high | manual |

**Execution:** UPGRADE. **Preconditions:** On a disposable deployment, select the supported pre-feature OSAC release as the baseline and the 0.6 build under test as the candidate. Record the package versions, CLI versions and image digests. Keep a database backup. With the baseline CLI and server, record the IDs and addresses of a detached reservation and an attached reservation, its attachment ID and target VM. Use these same records for every read.

##### Steps

1. Against the baseline server, describe both reservations with the candidate CLI. Check the existing fields and the unavailable DNS information.
2. Install the candidate schema, API, hub DNSBackend CRD, extended hub ExternalIP CRD, admission and RBAC with naming disabled. Read both reservations with the baseline CLI against the candidate server. Finish the controller rollout. Read again with the candidate CLI, assign a registered test domain to the tenant, enable naming and verify both existing reservations receive an FQDN. Assign that domain to a second tenant with naming disabled and zero allocations.
3. As the Cloud Infrastructure Admin, read and save the current allocation history for each FQDN with tenant, domain, original allocation ID, publisher and Service identity.
4. As Cloud Infrastructure Admin, close the used registration with a masked update setting `spec.closed=true` and read back the stored value. Interrupt publisher access. As Cloud Provider Admin, disable naming. The infrastructure admin inspects the saved withdrawal observations and tries retiring the closed domain before clearing its references or verifying former ownership. Restore access, obtain evidence of old-write settlement under guard rail 5, then check authoritative removal independently.
5. After Fulfillment records the matching hub withdrawals, the provider admin clears the first tenant’s assignment with a mask selecting only the domain ID and no value. The infrastructure admin verifies former ownership in the intended view and tries to acknowledge retirement while the empty tenant still has the domain assigned. Clear that last assignment as provider admin and verify both assigned suffixes are absent. As infrastructure admin, reread the current revisions, verify the evidence is current, record the acknowledgement and delete the closed registration. Drain the affected writers, preserve shared infrastructure used by other consumers, and exercise the approved rollback procedure on the disposable installation.
6. After a completed downgrade, read both allocations and the attachment with the baseline CLI against the baseline server. Compare the IDs, addresses and target VM to the saved values. Check that the detached reservation still has no attachment.

##### Expected Results

- The candidate CLI can read existing allocation fields on the baseline server and indicates DNS information is unavailable. The baseline CLI can read those fields on the candidate server. The candidate CLI shows Disabled before enablement and shows both assigned FQDNs after enablement.
- Premature retirement or downgrade is blocked while the only cleanup path is needed. Early deletion returns `FailedPrecondition`. The retirement acknowledgement also returns `FailedPrecondition` when only the empty tenant still references the domain. After references clear and the infrastructure admin attests to current authoritative evidence, retirement succeeds. After downgrade both reservation IDs, IPv4s and attachment state match the baseline snapshot.

#### TC-D4-07: Retain a claim when the hub disappears before withdrawal

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5 | critical | automated |

**Execution:** Fulfillment DEV extends the unit tests in `internal/controllers/externalip` with their fake hub client and reader. From `fulfillment-service/` run `ginkgo run --timeout 10m internal/controllers/externalip`. Use the DB component integration suite for persisted claims, archives and diagnostics with real PostgreSQL. Supply controlled hub feedback in both suites.

##### Steps

1. Request release for two detached allocations. The first holds a claim and has a recorded publication attempt. The second has never received publication intent. Hold the first allocation's withdrawal acknowledgement.
2. Exercise deletion with the hub deregistered, with a registered hub missing its ExternalIP object, and with no saved hub ID when canonical hub lookup fails. For the permanent-loss case, keep the hub reachable and its ExternalIP absent across retries. Reconcile twice. Read the finalizers, live and archived allocations, outstanding withdrawal and claim. At the DB claim-write boundary try acquiring the first FQDN under a different allocation identity. This is a storage-level protection check.
3. In a fresh run, persist the matching withdrawal and pause the simulated Fabric release with the hub ExternalIP still terminating under its finalizer. Keep the hub registered and run a Fulfillment deletion pass. Inspect the hub object and the live and archived allocation. Then simulate successful Fabric release and normal deletion of the hub object. Deregister the hub before Fulfillment’s final deletion pass. Run that pass and retry the contender’s claim.

##### Expected Results

- With withdrawal outstanding, the first allocation stays live with its finalizer, claim and cleanup history. Diagnostics identify the outstanding withdrawal. The contender cannot acquire the name. The controller issues no hub ExternalIP delete request across retries.
- After permanent loss of the hub ExternalIP, the hub object stays absent, the withdrawal stays unacknowledged and Fabric release never starts. The Cloud Infrastructure Admin can retrieve the allocation ID and outstanding withdrawal revision for escalation.
- The allocation without publication intent follows ordinary deletion and needs no DNS acknowledgement. During the planned drain, the first allocation stays live while Fabric release is pending, even with `Withdrawn` persisted. The terminating hub object remains visible and the allocation has no archive entry. After successful release and hub object deletion, Fulfillment archives the allocation with its acknowledgement and the contender can acquire the claim.

#### TC-D4-08: Move overlapping record names between writers in the same view

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** DB, API, VM, DNS. **Preconditions:** Use the [two-writer retirement fixture](#two-writer-retirement-fixture) with both ExternalIP publishers managed by the same Fulfillment service. Open one registration per backend for the same suffix in the same authority and view. Use the evaluated two-TXT configuration. Use the FORMAT lab control to delay the first real provider update for a third reservation in tenant A, `late`. Capture its old writer, source UID and provider request. The control must hold that write after the publisher reads the Service and before it changes DNS. Tenants A and B share the former registration. Publish A’s `build-07` and B’s `web` and save each allocation, address, all record names and source identity. Save the authoritative A/TXT of an unrelated name on a separate registration using the old backend as a control.

##### Steps

1. Before injecting the delay, publish a distinct control name under the same suffix through the replacement registration using a separate test tenant. Once both names have published, use the fixture’s per-writer controls for the two checks below. QE may script them or operate the controls manually.
   - Hold provider writes from every replica of the old writer and let any previously issued writes settle. Verify the baseline for `build-07` by querying the intended authority for its allocated IPv4 and both TXT records identifying the old writer and Service. With that hold in place, observe a complete replacement-writer reconciliation after the baseline and wait for its provider changes to settle. Immediately read the same three RRsets from the authority and compare them with the baseline before releasing the old writer.
   - Reverse the roles and repeat for the replacement’s control name. Hold the replacement writer through the baseline, the old writer’s pass and the authoritative comparison. Save the hold, pass and query evidence for both directions. Restore both writers and keep the control published through retirement.

   Then create `late` and hold its first update. Confirm its A and both expected TXT records are still absent. Block the old writer’s other provider writes and close its registration. Disable A, wait for the matching withdrawal, then attempt to select the new registration. Clear A’s old assignment and retry selection. Read A’s settings, the hub Services and authoritative records after each attempt. Have the infrastructure admin attempt retirement while B is still assigned.
2. Disable B, obtain the hub withdrawal, clear the assignment and release `web`. With B’s project now empty, select the new registration and enable naming. Create a new `web` reservation in the same project and record its new allocation ID. Its FQDN is free of live claims, but the archived attempt identifies the other writer for those names in this view. Restart reconciliation. In a separate DB/API fixture, race two writers’ first attempts for the same free name in one view. Commit one, then resume the other. Verify only the winning intent persists and only its writer can submit a source.
3. Restore the old writer’s access while keeping the captured first update paused. After withdrawal, record the current cleanup revision and the still-empty authoritative answers for `late`. Withhold attestation, try deleting the registration, and retry overlapping destination selection. Release the delayed write and observe its terminal outcome and the former writer’s A/TXT for `late` before allowing its cleanup pass. Let the old writer reconcile the withdrawn sources. Account for the affected replicas and the held write before verifying final authoritative removal of each former A and TXT. Submit the checked cleanup revision and the evidence covering settlement and final answers. Before deleting the old registration, retry A’s selection and verify B still has no Service publishing the disputed name. Delete the drained registration, leaving the old backend and its unrelated registration running. Select the new registration for A and re-enable. Allow B to reconcile without a tenant edit.

##### Expected Results

- Before retirement, A’s overlapping selections return `FailedPrecondition` with `InfrastructureActionRequired` to its authorized editor. The response identifies no other tenant, backend, record or writer. Each failed update preserves its preceding assignment, including the explicitly cleared state. Premature retirement returns `FailedPrecondition` for outstanding references or unverified cleanup. No destination Service submits either disputed name. B’s reservation keeps its IP and shows `NameConflict` even after restart. Infrastructure diagnostics identify the former registration, including B’s archived attempt.
- Empty answers for `late` and a current revision leave retirement unverified while its first write is pending. Delete and overlapping selection return `FailedPrecondition`. Capture the late write and subsequent cleanup before attesting. Mark the test blocked if the lab cannot establish that timing. After retirement, A’s original allocation ID and IPv4 remain intact. A’s name and B’s replacement `web` each resolve to their reserved IPv4, and every expected TXT names the new writer and current Service. Each control’s A and both TXT RRsets must match the saved baseline while its owner is still held. A missing or changed RRset fails the check. If the evidence cannot establish the ordering or settlement in either direction, record the case as blocked and leave migration unqualified for that configuration. The replacement’s control and the old backend’s unrelated control keep their saved answers through retirement. Missing ownership, a changed owner or a deleted control fails migration qualification for the tested configuration. During the delayed cleanup a correct IPv4 by itself never permits the switch.

#### TC-D4-09: Recover after an unexpected publisher writes a different ownership marker

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** FORMAT, DNS. **Preconditions:** Use a disposable test registration, an enabled tenant and a dedicated Infoblox writer. Record the baseline image digests, effective arguments and a separately owned A/TXT control in the intended view. Deployment QE prepares a one-pass Job from the pinned operand image in the disposable publisher namespace, with its scoped Service-read permissions. Reuse the test publisher’s Service source, selector, stable owner ID, zone restriction and Secret references. Replace the baseline TXT prefix with `drill-%{record_type}-` and set `--once`. For the evaluated baseline the expected markers for `web` begin with `external-dns-web` and `external-dns-a-web`. The Job generates `drill-a-web` under the same project label and suffix. The Job simulates a changed configuration using the real registry and provider. Keep the baseline and alternate writers’ provider access mutually exclusive. The lab must be able to hold and release a real update before delivery to Infoblox, identify it without logging request bodies, and independently observe its final disposition. Give the alternate Jobs distinct identities in the evidence and prevent automatic relaunch. [Operand one-pass mode](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L633)

##### Steps

1. Block only the baseline writer’s provider access. Reserve `web` and wait until OSAC submits its Service. Save the allocation history and verify the intended authority has no A or ownership TXT for it yet. Run the alternate Job against that same Service. Wait for it to exit. Before declaring the incident, read the exact IPv4 and the alternate marker naming this publisher and Service. Confirm the marker is absent from the saved attempt.
2. With the baseline writer still isolated, reserve `late` in the same project. Start a second one-pass Job with the alternate settings. Hold its first provider mutation for `late` after it has read the Service and before Infoblox applies it. While the request is outstanding, close the registration, disable the tenant and confirm both sources are withdrawn. From the independent reader, record absence of the A and all possible TXT for `late`. Attempt enablement by ID while closed. Record that sign-off is withheld.
3. Release the held request and allow that one pass to finish. Capture the late authoritative write after withdrawal. Stop or block the alternate writers from sending further updates, verify they cannot restart with access and account for the known delayed write and any other uncertain operations with the DNS team. Record the writer identities, fence time and evidence of settlement. If the fixture cannot establish this ordering or the provider outcome, mark the drill unverified and keep the domain closed.
4. Keep the alternate writers isolated. Restore the qualified writer with the current source set. If the fixture-owned A for `web` remains, the DNS team verifies ownership before removing it. Capture the four `web` answers in the intended view. Require absence of its A and both baseline TXT names while the alternate TXT still identifies the retired Service. Exercise the support decision with the alternate arguments withheld and then available. Attempt enablement while the extra marker remains.
5. Once both configurations and the full set of names are known, have the DNS team finish ownership-verified cleanup for both allocations in the intended view. Record the final answers and compare the foreign control. Confirm the qualified configuration is running before reopening. Re-enable the tenant and verify each reservation’s exact A and all qualified ownership TXT.

##### Expected Results

- The empty DNS sample for `late` overlaps an outstanding update. Enablement by ID returns `FailedPrecondition`, and the late write demonstrates why the administrator withheld sign-off. A timeout or process exit alone cannot establish the provider outcome.
- OSAC’s saved attempt still lists the baseline markers. The pre-incident authoritative sample proves the other writer emitted the extra marker. Missing this checkpoint leaves the recovery drill unverified.
- The admin withholds sign-off when the alternate convention is unknown or its marker survives rollback. While closed, the domain stays out of the picker and enablement returns `FailedPrecondition`. The allocation retains its IPv4. The admin’s decision uses DNS-team evidence. OSAC enforces the closed flag.
- Before reopening, each retired record is authoritatively absent in the intended view and the foreign A/TXT match their saved values. After re-enable, the A matches the original IPv4, the qualified markers identify the current Service, and the alternate marker remains absent. Save both configurations, the withdrawal and held-request timestamps, writer isolation and provider completion evidence, the answers for both allocations and the reopening decision. This rehearsal does not qualify the alternate prefix for production.

### D5 — Role-scoped visibility and publication evidence

#### TC-D5-01: Enforce tenant and provider reads and writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-5, IC-6, IC-7, IC-8 | critical | automated |

**Execution:** API, INSTALL, VITEST, BROWSER. **Preconditions:** Use distinct Tenant User, Tenant Admin, Cloud Provider Admin and Cloud Infrastructure Admin credentials. Create controls in a second tenant and project. For the resolver test, provision a backend assigned to the calling hub and another assigned to a different hub.

##### Steps

1. Use A's Tenant Admin credentials with tenant settings and allocation read access and no provider domain inventory grant. Before A's first allocation, read its assigned suffix through the API, CLI and console while disabled. Check the console’s intended-network and application-connectivity guidance. As a settings editor scoped only to A, read the summary before any work and after A has moved to a disjoint destination and archived an allocation from the former registration. Its hub withdrawal is acknowledged. Keep B assigned to the former registration while its DNS records for A disappear. As infrastructure admin try to acknowledge retirement before draining B. Read A’s summary again. Close the former registration, drain all remaining references, then submit current guard rail 5 evidence for its entries. Read A’s summary before deleting the registration. Keep separate pending work for B on another registration throughout. Try reading B and writing A’s output-only cleanup state. Exercise missing summary data in the client fixture. Return to A’s Tenant Admin identity. Use B's known IDs in the scoped Tenant read and `ExternalIPs/Get`. Check for B's allocation across all pages of `ExternalIPs/List` as A.
2. In the API suite, try to update DNS settings as Tenant Admin, submit output-only DNS status, and list provider diagnostics as Tenant User. Repeat the authorized reads and writes through the CLI. Use tenant credentials and an identity granted only tenant-settings administration to create or update backends and read the infrastructure credential. As infrastructure admin, try to bind a tenant Secret and a system-scoped Opaque Secret containing otherwise valid provider keys. Try changing the Opaque type in place. With a tenant-settings-only grant try to create or rotate a DNS publisher credential, browse a tenant outside that grant, and list the infrastructure domain inventory. With Tenant Admin credentials try the assignable-domain picker. Check OSAC diagnostics and the hub namespace before and after.
3. As a Cloud Provider Admin authorized to edit A's settings, try an update masked to `status.dns.external_ip.assigned_suffix`. Separately, try to toggle naming with a mask selecting the parent `spec.dns.external_ip`. Read A's settings after each attempt.
4. In Vitest, check which controls render for each role fixture. In Playwright, sign in as each real role. Open the settings and diagnostics views directly and apply the tenant filters. Verify the permitted reads and updates and check that denied access exposes no other tenant's data.
5. On the installed cluster use the dedicated hub credential resolver identity. Resolve a backend bound to this hub, then request a backend assigned to another hub. Attempt ordinary Secrets/Get on the unrelated system Secret and on the DNS credential. Stage a replacement for the authorized binding. Call the resolver before and after infrastructure confirmation using the same backend ID. With a Secret referenced by two backends, confirm the new data revision for only one and read both.
6. As Cloud Infrastructure Admin read the shared writer-scope revision. Try confirmation with an installer identity that has Helm access alone. Try the same configuration read, stage and confirmation operations for both a known and unknown authority as Cloud Provider Admin, Tenant Admin and Tenant User. Read the configuration again as the authorized admin.

##### Expected Results

- Each out-of-scope configuration operation returns `PermissionDenied` before disclosing membership or evidence. Denied writes preserve the saved revision, writer configuration and effective publication state.
- A's Tenant Admin sees its registered suffix even without a domain inventory grant. Reads using B's ID disclose no B settings or assigned suffix. A starts at `NO_OUTSTANDING_WORK`. Its archived attempt remains `AWAITING_DNS_VERIFICATION` in API, CLI and console even after the records disappear. After a successful disjoint move the editor sees the saved assignment and informational history without a retry or escalation prompt. The picker explains that the selected domain also publishes privately routed addresses. Acknowledgement with a live reference returns `FailedPrecondition`. Once the closed, drained registration’s current acknowledgement succeeds, A returns to `NO_OUTSTANDING_WORK` before registration deletion. B’s separate pending work is never included in A’s summary. Out-of-scope reads expose no summary. A tenant reader without settings-edit permission receives no cleanup field. A write mask on the summary returns `InvalidArgument`. Missing data renders as unknown for the authorized editor. Both existing invalid mask attempts return `InvalidArgument`. Get still returns A's original enablement, domain ID and suffix. Assignment changes by the authorized Cloud Provider Admin succeed. Unauthorized writes return PermissionDenied. Clients cannot set observed DNS status.
- Tenant-facing lists and views disclose no foreign allocations, settings, backend errors or cleanup. Provider actions and filters match the granted scope. Backend and credential access requires the infrastructure grant. An unauthorized or ineligible reference cannot produce a publisher or copy a credential. The Opaque type is immutable. Creating or rotating the DNS type requires the infrastructure grant. The scoped hub identity receives only the approved keys and revision for its assigned backend. Confirmation for one backend cannot activate another. Foreign backend resolution and generic Secret reads are denied. Tenant and out-of-scope picker requests are denied. Raw values and credential hashes stay out of OSAC status and diagnostics.

#### TC-D5-02: Distinguish submission from publisher health and confirmation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** FEEDBACK, HUB, API, VITEST, BROWSER, VM, DNS. **Preconditions:** Use a networking-enabled VM deployment and a dedicated test publisher. Prepare an SSH-reachable VM with an attached ExternalIP, a distinct name for a detached reservation, and an authorized authoritative DNS test client. Capture the publisher build, health conditions, attached address, attachment ID and guest host key.

##### Steps

1. With the publisher healthy, use the ordered VM suite's `_assert_external_ip_ssh` check from its permitted external path against the attached allocation's numeric IPv4. Verify the expected guest host key.
2. Block only the test publisher's connection to its DNS provider. Keep the VM ingress path and authoritative test client reachable. Create the detached reservation and wait until its selected Service carries the expected hostname and IPv4. During the outage, repeat the numeric-IP SSH check against the same attached guest. Call `ExternalIPs/Get` for each ID and compare its address, DNS state and reason with the CLI and deployed console.
3. Restore provider access. With the same detached allocation ID and Service, poll the authority for exactly its reserved IPv4 and its own ownership TXT. Compare the attached allocation and attachment IDs to the baseline.
4. Separately use the lab's fault control to hold the dedicated publisher's Pods unready. Capture the Operator's resulting health condition and compare the diagnostics with an OSAC claim conflict. Restore the Pods and check recovery. Use the observed condition as the fixture for HUB/API and Vitest. Record a missing condition as an unobserved shared failure. While the backend is known unavailable, create an additional reservation and read its condition before submission. Compare with the already-submitted reservation. Restore the backend. For FEEDBACK, replay a prior success after a newer withdrawal and a prior failure after a newer successful submission. Vary the hub UID, generation and DNS revision independently. Only observations for the current identity and revision change the condition.

##### Expected Results

- The successful write of the detached reservation’s hostname and target establishes Publication requested. On a build without per-record feedback, an unreported provider failure leaves that status in place. The UI, CLI and API identify a reported publisher failure separately from an OSAC claim conflict. The new request reports False/BackendUnavailable before submission, then True/Requested after recovery and successful Service write. The prior submitted condition remains True/Requested despite subsequent shared health changes.
- Both SSH probes reach the same guest and verify its host key. The attached IPv4 and attachment ID stay the same. After recovery, the authoritative A and TXT identify the original detached allocation. [VM ingress check](https://github.com/osac-project/osac/blob/cb8e5da9d/tests/e2e/networking/vmaas/test_vmaas_networking.py#L1653-L1679)

#### TC-D5-03: Preserve foreign ownership and show the submitted request

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5, IC-6, IC-7 | critical | manual |

**Execution:** VM, DNS, BROWSER. **Preconditions:** Use the 0.6 Service publisher with a healthy reported condition and a DNS test identity for the selected view. In a dedicated tenant with a known project scope, disable naming and reserve `build-07`, `build-08` and `build-09`. Add a fresh reservation per ownership format the candidate emits (`build-10` and `build-11` for the evaluated two-marker registry). Save each ID and IPv4 and derive its FQDN from the project scope and assigned suffix. Use a separate enabled test tenant on the same backend, zone and selector for a clean control. Confirm its fresh A and ownership TXT before enabling the fixture tenant. Identify the exact publisher Pod/container for this zone and a lab trace or log source that can distinguish source collection, completion and provider error for each pass.

##### Steps

1. Under a foreign publisher owner, seed an A and ownership TXT at the first two FQDNs. Use the reserved IPv4 for `build-07`. For `build-08` use a lab fixture IPv4 different from its reserved address. Save the complete authoritative A and TXT answers for each name. For `build-09`, seed only an A with an IPv4 different from the reservation and verify that its ownership TXT is absent. In the evaluated two-marker configuration, seed only a valid foreign legacy TXT for `build-10` and only a valid foreign typed TXT for `build-11`. Use a different writer ID and source from OSAC. From the intended authority capture each TXT RRset and confirm the A and other marker are absent for both names.
2. Enable naming. Capture a timestamped snapshot of the complete annotated fixture Services, their UIDs, hostnames, targets and selector. Hold this set stable through a pass of the identified writer that starts after the snapshot. Correlate its source collection with its completion or provider refusal. Save the authority’s A and every expected TXT RRset for each fixture before and after the pass, including the clean control. Compare each submitted reservation’s API, CLI and console status.
3. Leave all foreign data in place. Release the mismatched, unmarked-A and TXT-only reservations while keeping the control present. Capture a second source snapshot showing the released Services absent. Hold it stable through another evidenced pass by the same writer, then query all saved names in the intended view. Then release the control and verify authoritative cleanup. If a foreign record caused a batch refusal, save the pass outcome and affected fixtures. Isolate the fixture if the trace does not show which source set the writer evaluated. Preserve the seeded foreign data.
4. Have the foreign owner remove only the `build-07` pair. With that reservation and Service still present, poll until its OSAC-owned pair appears. Delete the OSAC pair through the lab identity and wait for the publisher to restore it. Repeat the authority, API, CLI and console checks after each recovery.

##### Expected Results

- After submission, both authoritative pairs match their seeded A sets and complete TXT values. After withdrawal of `build-08`, its A still contains exactly the foreign IPv4 and its TXT still matches the saved foreign ownership record. Either record changing or disappearing fails the check. The third A remains untouched after submission and withdrawal and the publisher never creates an ownership TXT for it.
- For each TXT-only fixture the original foreign RRset retains its exact saved values through submission and withdrawal. Loss, replacement or additional ownership at that name fails preservation. After release, the A and any initially absent marker return to authoritative absence. Record any OSAC-created records seen during submission separately. Pass preservation only with evidence the writer evaluated both source states and the clean control demonstrated publication and cleanup. A recorded refusal can explain unchanged foreign data. If either pass cannot be attributed, mark preservation unverified. An unchanged DNS sample or a global sync timestamp alone is insufficient. Use the source snapshot and pass-order technique from TC-D4-02. [Publisher pass and sync timestamp](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/controller/controller.go#L203-L264)
- For `build-07`, both recoveries return exactly the reserved IPv4 and a TXT naming the expected publisher and Service by the deadline for each recovery.
- Once each request is submitted, and after each recovery for `build-07`, `object.status.fqdn` equals the requested name and the API, CLI and console show `Publication requested`. Reporting `Published` at any of those checkpoints fails the runtime assertion.

#### TC-D5-04: Find failed or outstanding cleanup after allocation and tenant deletion

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-5, IC-6, IC-7 | high | automated |

**Execution:** API, VITEST, BROWSER. **Preconditions:** Seed allocation history for two tenants and zones. Include two moves on one allocation, a source failure, a withdrawn entry, and another allocation with the same historical FQDN. In a separate fixture, give a disposable tenant and its last allocation a dedicated backend and domain. Save the tenant ID, allocation ID, domain ID, backend ID and attempt revision. Use the existing private tenant lifecycle fixture for deletion. Seed withdrawal feedback and outstanding authoritative cleanup explicitly in the API suite.

##### Steps

1. Release the allocation after its latest move. As the Cloud Infrastructure Admin, filter `ExternalIPs/List` with `include_archived=true` by former tenant, zone and FQDN. Read the saved allocation ID and inspect its history. Repeat without archive permission.
2. Compare returned IDs, reasons and former-domain data across CLI, public API and the provider console.

3. Repeat the search using the saved backend ID and zone after the last live allocation leaves inventory. Compare the archived authority/view, writer and source identity for the matching attempt.
4. In the disposable tenant fixture, close its registration and disable tenant naming. Release its last ExternalIP and wait for local withdrawal and archival. Leave authoritative cleanup unverified. Remove other blocking tenant resources and delete the otherwise empty tenant through the authorized private `Tenants/Delete` lifecycle. Wait until private Get returns `NotFound`. As infrastructure admin repeat the public archive search by the saved IDs and try to delete the domain, backend and referenced credential. Repeat the archive search with an unrelated tenant identity.
5. In the diagnostics fixture hold one submission before the Service exists and one withdrawal awaiting the hub. Sample pending counts and oldest ages, then submit the first Service, deliver matching feedback and sample again. In this API test, supply fixture evidence for the DNS team’s verification through the domain’s existing retirement acknowledgement, using the current domain version and cleanup revision. Retire the domain and its backend in dependency order. TC-D4-04 exercises the independent live DNS verification.

##### Expected Results

- Results include the released allocation and only matching destinations for that tenant, zone and name. Each entry includes allocation ID, domain, publisher, Service identity, reason and observed time. Local submission failure and withdrawal awaiting verification remain distinguishable. Hold local submission and withdrawal work and check their counts and oldest age. A Service already submitted as `Publication requested` is excluded from the pending-submission count.
- CLI, API and provider console show the same history. Tenant identities cannot enumerate archives, backend errors or other tenants’ records.
- After tenant deletion the infrastructure admin retrieves the same archived attempt, former tenant, view, source and outstanding cleanup outcome. An unrelated tenant cannot read it. Domain deletion returns `FailedPrecondition` while evidence is outstanding. The backend, its writer configuration and the credential remain referenced. Retirement succeeds only after the checked evidence is acknowledged. The authorized archive still identifies the former allocation.

### D6 — Release qualification in a private zone

#### TC-D6-01: Qualify private Infoblox publication and release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-4, IC-6, IC-7 | critical | manual |

**Execution:** VM, BM, DNS, BROWSER. QE initiates the lab run, reviews the evidence for each allocation mode and records the result. **Preconditions:** Provision the GA Red Hat Operator, a private Infoblox zone and a permitted outside test client. Enable only ExternalIP naming. Use distinct short resource names for the three modes and seed an unrelated control.

##### Steps

1. Inspect the installed `ExternalDNS` resource. Verify that `spec.source.service.serviceType` includes `ClusterIP`, the selector matches OSAC's label, and the publisher allows hostname annotations.
2. Create each allocation through its normal OSAC workflow below. Call `ExternalIPs/Get` with the assigned ID. Save `object.status.fqdn`, `object.status.address` and the selected publisher and Service. Poll the intended Infoblox authority for the A and TXT.
3. Resolve the FQDN through the outside client's normal resolver. Capture the customer-visible status independently. Exercise the specified release and poll the authority for removal. Check the unrelated control.

##### Expected Results

- Score each row on four independent checks. After submission the API, CLI and console show `Publication requested`. The intended authority serves exactly the saved IPv4 and the expected publisher and Service in TXT. The permitted client's normal resolver returns exactly that IPv4. After release all owned records pass the authoritative cleanup check and the unrelated control matches its baseline.
- A row passes only when all four checks and its lifecycle assertions below pass. A wrong answer at the deadline fails that check. If the outside-client resolver is inaccessible, mark that check blocked and retain the results from the authority.

| Allocation mode | Publication checkpoint | Release checkpoint |
|---|---|---|
| Independent reservation | The readable label equals the short reservation name. Verify authority and outside resolution before first attachment, while attached to a VM without guest DNS access, and after detachment. The FQDN, IPv4 and Service stay the same. | Explicitly release the detached reservation. Get by its saved ID returns `NotFound` and the authoritative A and TXT disappear. |
| Automatic VM | The readable label equals the exact `auto-eip-<full-VM-uuid>` ExternalIP name. Its FQDN serves the automatic allocation's IPv4. | Delete the VM. Get for its automatic allocation eventually returns `NotFound` and its authoritative A and TXT disappear. |
| Automatic standalone bare metal | The readable label equals the exact `auto-eip-<full-bare-metal-instance-uuid>` ExternalIP name. Its FQDN serves that instance's automatic allocation IPv4. | Delete the instance. Get for its automatic allocation returns `NotFound` and its authoritative A and TXT disappear. |

#### TC-D6-02: Prove the provider writes and cleans up in the intended view

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | critical | manual |

**Execution:** DNS, VM. **Preconditions:** The Cloud Infrastructure Admin obtains the grid’s default view and intended private zone from the Infoblox team for QE. Obtain the full WAPI zone reference and a syntactically valid nonmatching reference from the DNS team. Use two narrower test suffixes in the hosted zone with the same publisher. Seed a foreign A/TXT pair in a separate control zone in the intended view. Give each view a distinct marker at the same test name so QE can verify the query path. In the other view seed foreign A/TXT pairs at both planned allocation names and save their values.

##### Steps

1. Keep the production registration closed or absent during verification. Use a separate open test registration and dedicated allocation names against the intended authority.
   - Save the grid’s actual default view, hosted zone, publisher identity and distinct view markers. Verify each query path before creating an allocation. If the GA build cannot target the intended view, record the configuration as unqualified.
   - Configure the nonmatching zone reference on an isolated test backend and submit a disposable reservation under the narrower suffix. Check the intended authoritative A and every ownership TXT by the deadline, even if the Deployment is healthy. Release the reservation, verify withdrawal and absence, then retire the disposable registration and backend. Confirm the failed check leaves the production suffix unavailable through the picker and direct assignment.
   - Configure a test backend with the correct reference. Verify its effective zone filter and repeat publication and withdrawal. After this site check passes, confirm the production suffix stays unavailable in the picker and by direct assignment while required qualification evidence is pending.
2. As Tenant User, create the reservation under the first open test suffix and verify the initial DNS answers. As Cloud Provider Admin, disable naming and wait for Fulfillment to record the matching hub withdrawal acknowledgement for every affected publication attempt. Select the second test registration and re-enable naming. The domain change can proceed while authoritative cleanup continues. Poll both verified views for both A/TXT sets and the markers until the move’s expected results hold. Then release the reservation as Tenant User and repeat the DNS checks.
3. Exercise the offering’s configured pool policy with disposable tenants A and B. Enable naming for A on an open test registration. Create a fresh reservation for A in the pool under test and record its allocated IPv4, FQDN, publisher and Service identity. In the verified intended Infoblox view, wait for the authoritative A record to return that exact IPv4 and for both expected TXT records to identify that publisher and Service. Proceed with the applicable branch only after those checks pass within the DNS qualification deadline. Use this reservation for every reference to A below.
   - **Cross-tenant reuse allowed.** Prime a controlled resolver with A’s name and record its remaining TTL. Pause publisher DNS writes, release A after hub withdrawal and arrange for B to receive the exact same IPv4 under a distinct FQDN. Compare A’s old authoritative and recursive answers with B’s assigned IPv4. Restore writes, verify cleanup and sample the resolver again. Record actual answers and times.
   - **Cross-tenant reuse restricted.** After releasing A’s address, exercise the restriction for that exact IPv4. For tenant-exclusive pools, make it the only free address in A’s pool and have B attempt allocation from that pool. For another policy, exercise its equivalent denial of that address. Save the effective policy, allocation outcome and B’s assignment. Verify A’s former records are cleaned up.
4. Keep the production registration closed or absent through these checks. The Cloud Infrastructure Admin opens it only after the site check and all applicable candidate qualification evidence have passed, including the view controls, required BIND9 timings, delayed Infoblox replacement, allocation-mode checks and the applicable pool-policy evidence from step 3. Reuse passing results for the same build and effective configuration where applicable. Confirm a failed, blocked or unrun required check keeps the suffix unavailable.

##### Expected Results

| View | After creation | After the suffix move | After release |
|---|---|---|---|
| Intended Infoblox view | First name has exactly the reservation IPv4 and TXT for its publisher and Service. Second name is absent. | The first A and every expected TXT are absent. Second name has the same IPv4 and TXT for its current Service. | Both names pass the authoritative cleanup check for every saved record. |
| Other view serving the same zone | Both seeded A/TXT pairs equal their saved values. | Both still match, including foreign ownership. | Both still match, including foreign ownership. |

The bad-reference control yields no intended A/TXT and fails onboarding. The corrected reference must pass authoritative creation and withdrawal under the narrower suffix. The separate control zone retains its original A/TXT through both attempts and the reservation lifecycle. Qualification requires both view rows from the same run and the correct marker in every sample. A changed sentinel or a marker identifying the wrong view fails qualification. An unavailable query path blocks verification of that view. Once all required checks pass and the infrastructure admin opens the registration, the provider admin can select the production suffix through the picker or assign it by ID.

- **Reuse allowed.** During the pause, B holds A’s released IPv4 and A’s former authoritative name still returns it. After cleanup, A’s former name passes the authoritative absence check. Record the offering owners’ acceptance of both authoritative and cached stale-answer windows, even if the observed cache expired during cleanup.
- **Reuse restricted.** The policy prevents B from acquiring A’s exact IPv4. Record the enforced denial or exclusion and final ownership. A different address chosen by chance does not demonstrate the restriction. A’s former records pass the authoritative cleanup check. No cross-tenant stale-answer observation is required on this path.

#### TC-D6-03: Verify publication, handoff and cleanup against authoritative BIND9 in routine CI

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Execution:** BIND. **Preconditions:** Provision a disposable BIND9 zone supporting TSIG-signed RFC 2136 and zone transfers. Configure the pinned publisher's Service source to select `ClusterIP` and OSAC's label and to accept hostname annotations. Use distinct Service names for the original and replacement allocations. Configure the registry prefix and TXT options to match the evaluated build. For 1.3.12 the fixture uses `external-dns-` with TXT encryption disabled.

**CI polling rule.** For each publication, handoff or withdrawal checkpoint in either timing, start a 30-second monotonic deadline when the fixture releases that source state to the publisher. Drive a reconciliation immediately. After it completes, query the BIND authority directly for the A and every expected TXT in one sample. While the sample is incomplete, repeat reconciliation and sampling at one-second intervals without overlapping passes. Bound reconciliation and DNS queries by the remaining deadline. Pass only when one complete sample matches the checkpoint before expiry. A timeout or non-authoritative response cannot satisfy an absence check. At expiry fail that timing and save the elapsed time, pass count, last A/TXT answers and query errors. These are harness timings for the isolated BIND9 contract.

For each candidate registry configuration, derive the legacy and typed owner names from its naming functions. Check that distinct eligible first labels cannot share an owner name or claim another allocation’s address name. Exercise `web`, the near match `team-a-web` and a 48-character eligible label against the registry. Verify each emitted marker decodes to its original FQDN and fits the DNS wire limits. Record the effective prefix and TXT options with the candidate digests. A configuration that fails these checks stays closed.

##### Steps

1. For each timing, start with a fresh FQDN absent at BIND and an unrelated control that resolves. Submit only the protected headless Service with no DNS annotations. Reconcile and verify that both A and ownership TXT remain absent. Add the original allocation’s hostname and explicit IPv4. Reconcile and query BIND for the exact A set, publisher and original Service in the TXT.
2. Delete the original Service. Create the replacement with the same hostname, IPv4 and publisher according to the timing below. Hold all other DNS inputs constant.
3. Apply the CI polling rule to the replacement-only source state. Require the exact IPv4 and the replacement Service in every ownership TXT in the same sample.
4. Withdraw the replacement, reconcile, and check authoritative absence of the A and all expected TXT names. Query the unrelated control again.

| Variation | Publisher timing |
|---|---|
| Publisher sees the withdrawal | Reconcile with neither Service present. Verify authoritative absence of the A and every expected TXT before creating the replacement. |
| Publisher sees only the replacement at its next pass | Delete and create between publisher passes. Resume reconciliation with only the replacement present. |

##### Expected Results

- Both timings require exactly the reserved IPv4 and the current publisher and replacement Service in every expected TXT. Missing or stale ownership in either TXT form fails the handoff.
- After final withdrawal, BIND returns authoritative negative answers for each previously published A and TXT name. The unrelated control retains its original address.

## Gaps

### Requirement Coverage Gaps

All six decisions have planned cases. Live checks require a shared tenant registration as well as separate zones (TC-D1-03), two scoped Route 53 writers (TC-D3-03), independent same-view retirement writers and delayed provider writes (TC-D4-04/08/09), a compatible Wizard (TC-D1-04), authoritative samples through the foreign-TXT control (TC-D5-03), and private Infoblox for each allocation mode (TC-D6-01/02). Record blocked prerequisites. A provider-only failure can still display `Publication requested`. Future per-allocation status needs a supported publisher result.

D4's manual Infoblox case measures final ownership after delayed cleanup. In the local BIND9 experiment, the pinned publisher transferred ownership when it reconciled the withdrawal first. With only the replacement visible at its next pass, three reconciliations retained the retired Service in the TXT and the correct IPv4 in the A record. That timing did not meet the handoff criterion. For release sign-off, match both passing BIND9 timings, the TC-D4-02 Infoblox handoff and the TC-D6-02 intended-view results to the candidate digests and site configuration. The earlier local BIND9 results do not establish the complete two-form checks. A stale TXT, missing result or blocked view keeps that production configuration disabled. Record the first supported Red Hat release and supplied operand shown to carry the handoff fix. Record any backport or known exclusion that affects the minimum. If evidence covers only a specific combination, verify the offering uses controlled promotion. If none qualify, verify the 0.6 offering stays disabled. Record any separately approved scope change and its qualification evidence. [Publisher update decision](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

### Interface Change Coverage Gaps

All eight interfaces have planned cases. OLM ownership, actual scope admission across install and upgrade, live controller feedback and credential rotation require the installed fixtures. Local BIND evidence and mock WAPI tests cannot establish live Infoblox behavior. Record candidate builds, Wizard/plugin version, effective writer policy, authority/view, outside-client location and actual outcomes. Reuse evidence only for equivalent qualified configurations.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 35 |
| Critical | 24 |
| High | 11 |
| Medium | 0 |
| Low | 0 |
| Automated | 21 |
| Manual | 14 |
| Requirements with planned test cases | 6 / 6 |
| Interface changes with planned test cases | 8 / 8 |
