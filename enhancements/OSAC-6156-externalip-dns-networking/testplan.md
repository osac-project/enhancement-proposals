# Test plan — Managed DNS names for ExternalIP allocations

## Overview

- **Feature** — [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). Design task [OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159).
- **Total test cases** — 42 executions across 28 scenario IDs. Each installer setup, Wizard starting state, live CaaS fixture, contested component dispatch variant, stranded Cluster deletion path, domain-move variant, allocation mode and BIND9 handoff timing counts separately.
- **Planned coverage** — 6 of 6 [PRD decisions](clarifications.md) and 9 of 9 design interfaces (IC-1–IC-9). The PRD uses D1–D6 as its identifiers. During decomposition, map each implementation story’s acceptance criteria to these existing test cases. Record execution results against the candidate build during implementation and release qualification.
- **Execution status** — Proposed coverage. The initial deployment qualifies **Infoblox as the record store**, using the latest supported GA Red Hat Operator selected for the release. Record both image digests. No release lab run is claimed here.

### Authoritative publication check

Routine CI and Infoblox qualification both require an independent publication check. From a runner with access to the intended view, poll the authoritative server once the name and expected allocation address are available. Pass publication only when the A record set contains exactly the allocated IPv4 and every expected ownership TXT identifies the current publisher and allocation-specific Service, with no unexpected ownership value. Derive the expected TXT names from the qualified registry configuration independently of the DNS answers. For the evaluated 1.3.12 configuration, query both `external-dns-<readable>` and `external-dns-a-<readable>` under the project label and suffix. Throughout the cases below, “A/TXT” includes the A and all expected TXT records. Run this check even when the customer interfaces continue to show Publication requested.

QE leads Infoblox qualification as a manual release exercise and also queries the permitted outside client's normal resolver. QE may script the checks and attach their output to the qualification report. If the lab or view is unavailable, mark the run blocked. If a reachable authority still has missing, extra, wrong or foreign data at the deadline, fail publication and save the last observed values. A timeout, SERVFAIL or answer from the wrong view cannot establish successful cleanup.

Poll for final outcomes within the suite's configured test deadline. Capture last observations on timeout. A test deadline bounds the run and sets no product SLA. Record the actual identity of the replacement and a separate unrelated control. An identical IPv4 alone cannot distinguish them.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-D1-01 | Enable publication for one tenant | IC-1, IC-2, IC-3, IC-4, IC-6, IC-7, IC-8 | high |
| TC-D1-02 | Reconcile existing and new eligible allocations | IC-2, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D1-03 | Disable one tenant while another publishes in a separate zone | IC-1, IC-2, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D1-04 | Save ExternalIP DNS settings through the installed Enclave Wizard | IC-1, IC-8 | high |
| TC-D2-01 | Assign stable names across projects and tenants | IC-3, IC-4 | high |
| TC-D2-02 | Separate reserved prefixes from competing FQDN claims | IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D3-01 | Publish independently and preserve other records under the same suffix | IC-3, IC-4, IC-9 | critical |
| TC-D3-02 | Deny unauthorized publication sources | IC-4 | critical |
| TC-D3-03 | Verify live CaaS endpoint DNS across ExternalIP publication and release | IC-3, IC-4, IC-9 | critical |
| TC-D3-04 | Arbitrate concurrent ExternalIP and ClusterOrder DNS writes | IC-1, IC-3, IC-4, IC-6, IC-8, IC-9 | critical |
| TC-D3-05 | Keep template-owned DNS in a separate subtree | IC-1, IC-8 | critical |
| TC-D4-01 | Keep a reservation's DNS across detachment and moves | IC-3, IC-4 | critical |
| TC-D4-02 | Converge after outage, re-enable and same-name/IP reuse | IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-03 | Move between accessible publication domains | IC-1, IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-04 | Retain old-zone cleanup and reject stranding configuration | IC-1, IC-2, IC-5, IC-6, IC-7 | critical |
| TC-D4-05 | Recover a missing Service and reject stale feedback | IC-4, IC-5 | critical |
| TC-D4-06 | Upgrade with existing reservations and drain before rollback | IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-07 | Retain a claim when the hub disappears before withdrawal | IC-3, IC-4, IC-5 | critical |
| TC-D4-08 | Move overlapping record names between writers in the same view | IC-1, IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-09 | Recover after an unexpected publisher writes a different ownership marker | IC-1, IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-10 | Retain a deleting Cluster’s unresolved DNS grant | IC-3, IC-4, IC-9 | critical |
| TC-D5-01 | Enforce tenant and provider reads and writes | IC-1, IC-2, IC-3, IC-5, IC-6, IC-7 | critical |
| TC-D5-02 | Distinguish submission from publisher health and confirmation | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-03 | Preserve foreign ownership and show the submitted request | IC-3, IC-4, IC-5, IC-6, IC-7 | critical |
| TC-D5-04 | Find failed or outstanding cleanup after allocation and tenant deletion | IC-1, IC-3, IC-5, IC-6, IC-7 | high |
| TC-D6-01 | Qualify private Infoblox publication and release | IC-1, IC-3, IC-4, IC-6, IC-7 | critical |
| TC-D6-02 | Prove the provider writes and cleans up in the intended view | IC-1, IC-4 | critical |
| TC-D6-03 | Verify publication, handoff and cleanup against authoritative BIND9 in routine CI | IC-4 | high |

## Execution matrix

Each case names its execution rows below. DEV owns unit, Envtest, component integration and contract tests. QE owns deployed E2E journeys. Automated means scriptable with the specified environment. Manual entries require a controlled operator action, lab change or release decision. All case additions below are proposed.

| Row and owner | Tier and boundary | Suite and execution from the indicated directory | Real dependencies, doubles and omissions |
|---|---|---|---|
| GO · Fulfillment DEV | Unit. Readable label, shortening, scope and eligibility (TC-D1-02, TC-D2-01/02, IC-3). | Proposed table tests named `TestExternalIPDNS*` in `internal/networking`. From `fulfillment-service/` run `go test ./internal/networking -run '^TestExternalIPDNS' -v` with the workspace Go toolchain. | Pure inputs include trusted owner kind, name, endpoint, scope token and suffix. No database, Kubernetes or provider. DB covers token persistence, retries and competing claims. |
| FEEDBACK · operator and Fulfillment DEV | Unit. Current and stale source feedback (TC-D4-05, TC-D5-02, IC-3/4). | In `osac-operator/` run `go test ./internal/controller -run '^TestExternalIPDNS' -v`. In `fulfillment-service/` run `go test ./internal/controllers/externalip -run '^TestExternalIPDNS' -v`. Add named Go tests in these packages and confirm the proposed cases run. | In-memory input and observation structs only. HUB covers actual API-server writes and preconditions. |
| DB · Fulfillment DEV | Component integration. Backfill of stored reservation and owner names (TC-D1-02), backend reference guards, atomic claims, exact and wildcard contention with CaaS (TC-D3-04), template scope admission (TC-D3-05), deleting Cluster grants (TC-D4-10), retirement revisions, release history and restart (D2–D4, IC-1–5/8/9). | Extend `internal/servers` in `fulfillment-service/`. Run `ginkgo run --timeout 10m internal/servers` with a container runtime. | In-process servers and real PostgreSQL testcontainer. Controlled identities and clients. No deployed publisher. |
| API · Fulfillment/proto/CLI DEV | Component integration, service-only phase. Authenticated configuration, enrollment authorization (TC-D5-01), tenant reads, diagnostics and CLI rendering (D1, D4, D5, IC-1–3/5/6). | Extend `fulfillment-service/it/it_external_ip_test.go` and reuse `it_tenant_lifecycle_test.go` for TC-D5-04. From the OSAC root after dev infra setup run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. The service-only Ginkgo phase uses `--skip 'Networking with operator\|ComputeInstance storage handoff'`. For schema changes also run `make -C proto generate lint`. | Real Fulfillment, PostgreSQL, authentication, Kubernetes and CLI. Seed trusted observations for status reads and history. This phase proves the API and CLI behavior for those inputs. |
| API operator · Fulfillment / operator DEV | Component integration, networking-operator phase of the same installer command. Check the disabled-provider boundary (TC-D4-05, IC-4/5). | Extend the existing TC-OP-03 in `fulfillment-service/it/it_networking_operator_test.go`, under `Describe("Networking with operator")` and `--label-filter 'networking-operator'`. | Real OSAC operator reports pool readiness to Fulfillment. Provider networking is disabled. Verify the public ExternalIP create is refused and produces no allocation DNS Service. DISPATCH and VM cover successful ExternalIP DNS feedback. [Installer phases](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1297-L1305) · [Disabled-provider control](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/it/it_networking_operator_test.go#L326-L362) |
| HUB · OSAC operator DEV | Envtest. Backend reconciliation with a stub credential reader, hub ExternalIP DNS conditions, Service reconciliation, generation ordering, UID preconditions, withdrawal acknowledgements and field ownership (D1–D5, IC-3–5). | Extend `osac-operator/internal/controller/suite_test.go` with ExternalIP DNS cases. From `osac-operator/` run `make test`. | Real API server/etcd. Controllers driven in-process. Stub Fulfillment feedback and publisher conditions. No provider apply or runtime Service-account authorization proof. |
| KIND · OSAC operator DEV | Component integration. Installed watches, namespace restrictions, garbage collection of owned Services, and source authorization (D3, D4, IC-4). | Extend `osac-operator/test/integration/networking_rbac_test.go` and cleanup coverage. From `osac-operator/` deploy current image, CRDs, roles and chosen admission control to dedicated Kind, then `make integration-tests`. | Real controllers, API server, scoped identities and authorization rules. Use the release's publisher RBAC for access checks. Provider and real publisher omitted. |
| VITEST · console DEV | Unit, IC-7. Render the invalid stored name reason (TC-D1-02), tenant settings and Disabled (TC-D1-01), proposed names and conflict reasons (TC-D2-02), role-specific controls (TC-D5-01), submission and health labels (TC-D5-02), and cleanup details (TC-D5-04). | From `osac-ui/` run `pnpm --filter @osac/app-frontend run test` after installing workspace dependencies. Extend `libs/ui-components/src/components/ExternalIp/ExternalIpListPage.test.tsx`; add proposed cases alongside the tenant settings and diagnostics components. | Real React components and field mapping with a mock Connect transport. Supply role and resource fixtures for rendering. |
| BROWSER · console QE | E2E, IC-7. Check settings before allocation (TC-D1-01), the cleared name after disablement (TC-D1-03), conflict and lifecycle displays (TC-D2-02, TC-D4-01, TC-D4-04), role-scoped access, status and filtering (TC-D5-01–04), and each qualification status (TC-D6-01). | From `osac-ui/` run `pnpm --filter @osac/playwright exec playwright test --project=external-ip`. Extend the existing create, list and isolation specs under `apps/e2e-tests/src/networking/`. Set `OSAC_UI_BASE_URL`, install the browser and supply the case's test identities and pool. | Live browser, SPA, proxy, Keycloak and Fulfillment. Use actual roles and server responses for authorization. For allocation journeys use a networking-enabled deployment; the VM suite owns numeric-IP connectivity and the DNS runner owns authoritative checks. |
| BIND · networking DEV | Contract. Source → publisher → authoritative DNS, including replacement ownership (D4, D6, IC-4). | Proposed isolated harness `tests/contract/externalip-dns/`. Proposed repo-root target `make -C tests/contract/externalip-dns test-bind`. Use the [authoritative publication check](#authoritative-publication-check) and the polling rule in TC-D6-03. Requires BIND9, DNS tools, TSIG and allowed AXFR in the test zone. | Real BIND and reconciliation/registry code from the matching operand revision. In-memory Kubernetes source and RFC 2136 provider. No WAPI, shipped Operator deployment, or outside-client network. |
| VM · networking QE | E2E. Manual reservations, VM reservations, tenant policy, recovery and moves. Covers D1–D6 through the real interfaces in each case. | Extend the complete ordered `tests/e2e/networking/vmaas/test_vmaas_networking.py` suite. From repo root run `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py`. | Deployed OSAC, Kubernetes, auth, database, VM, real networking manager/AAP and usable IPv4 pool. Use the GA Operator, zone and permitted external client for the [authoritative publication check](#authoritative-publication-check) and outside resolution. No provider mocks. |
| BM · networking QE | E2E. Standalone bare-metal automatic ExternalIP and release (TC-D1-02, TC-D2-02, TC-D6-01, IC-3, IC-4). | Extend `tests/e2e/networking/bmaas/test_external_ip_ownership.py`. Its existing test reserves an IP directly. Add a standalone instance with automatic external access and observe the allocation through instance creation and deletion. From repo root run `uv run pytest -n 0 tests/e2e/networking/bmaas/test_external_ip_ownership.py`. | BMaaS/Netris profile, private API and hub access, a free IPv4 /30, and an available bare-metal host. Run real provisioning, AAP, Fulfillment and the configured publisher. For qualification use the [authoritative publication check](#authoritative-publication-check) in the Infoblox lab. |
| CAAS · networking QE | E2E. CaaS and ExternalIP publish to disjoint names and contend for API and ingress names in both orders within one Route 53 hosted zone, TC-D3-03 (D3, IC-3/4/9). | Follow TC-D3-03 from a QE host with hub access and an authorized resolver, from any directory. Use a disposable delegated public test zone on an AWS-compatible OpenShift test deployment, with separate scoped identities for the two writers. | Real ClusterOrder, HostedCluster, AAP endpoint jobs using `dns.route53.dns`, Red Hat AWS publisher and authoritative Route 53 answers. Record the hosted-zone ID and effective configurations. A shared Infoblox offering requires a separate run with a supported pair for its view. |
| DISPATCH · Fulfillment and operator DEV | Component integration. Private Cluster intent through the PostgreSQL grant to job dispatch or Service submission. Covers the infrastructure-admin CLI and enrollment API through dispatch, real Service-to-Fulfillment feedback and Cluster grant recovery (TC-D3-04, TC-D4-05/10, IC-1/3/4/5/6/8/9). Use a networking-enabled profile in this dedicated suite. | Proposed installer Kind suite `SUITE=dns-coexistence`, using a disposable Kind cluster and candidate images. From the OSAC root, proposed command `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=dns-coexistence`. Extend the installed-controller harness under `osac-operator/test/integration/`. | Real CLI, authenticated admin and tenant identities, two independently credentialed OAuth clients on the same hub, Fulfillment with its actual token validation and grant policy, PostgreSQL, Kubernetes and both controllers. Include a different-hub client, denied enrollment calls, a refused binding and a live dispatch control. Seed ready HostedCluster and address observations. Use a recording AAP, a test barrier at the decision and controlled provider evidence for enrollment. Submit evidence through the admin API. No DNS provider or physical provisioning. TC-D3-03 checks real DNS. [Installed Fulfillment/controller precedent](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/docs/testing/osac-operator.md#test-tiers) |
| DNS · infrastructure / QE | E2E qualification and independent oracle. Two-tenant isolation, private view, authoritative ownership, outside resolution and release (D1, D3–D6, IC-1–5). | Run the VM/BM commands and lab procedures in the case. For the [authoritative publication check](#authoritative-publication-check), run `dig @<authority> <fqdn> A +norecurse` and query each expected TXT name similarly. From the permitted outside client run `dig <fqdn> A`. | Real Infoblox, private-zone DNS, scoped publisher and authorized test access. TC-D1-03 needs two zones and two publishers. TC-D4-08 needs distinct writers with overlapping publication names in one view, separate credentials and the request-delay control described in FORMAT. Keep negative responses, ownership, view controls and client network in the qualification record. No runtime OSAC DNS query. |
| UPGRADE · deployment QE | E2E. Existing data, client/server skew and rollback (TC-D4-06, IC-2–5). | Follow the manual release-pair procedure in TC-D4-06 on a disposable installation. Run the two CLI binaries against the indicated API endpoint from the QE host, from any directory. | Real persisted allocations, migrations, hub controllers, publisher and DNS. QE records the baseline and candidate versions and digests before the run. Release artifacts and the lab are outstanding prerequisites. |
| HELM · installer DEV | Contract. Render subscription and bootstrap inputs and distinguish omitted, empty and populated template DNS subtrees (TC-D1-01, TC-D3-05, IC-1/8). | From `osac-installer/` run `make helm-validate`. Extend the existing networking render fixture, `scripts/test-networking-values.py`, reached through `make helm-networking-test`. Extend it to render `charts/osac-deps` for the enabled and shared subscription setups, and `charts/osac` for seed and subtree hook inputs. | Real Helm, candidate chart templates, schema and fixture values. Offline, with no cluster, OLM, hook execution, OSAC API or DNS provider. The DNS assertions are proposed. [Render target](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1567-L1589) |
| INSTALL · installer DEV | Component integration. Verify subscription ownership, bootstrap, scope updates and resolver authorization on a disposable OpenShift hub (TC-D1-01, TC-D3-05, TC-D5-01, IC-1/8). | From `osac-installer/` follow the [OpenShift installer lifecycle](#openshift-installer-lifecycle) for each subscription setup. The proposed fixture uses the `vmaas-ci` profile, namespace `osac` and the candidate charts and images. | Real Helm releases, OpenShift/OLM, installed OSAC and Red Hat controllers, OSAC API, credential store and admission. Use the deployed backend identity for resolver checks. ROTATE and DNS verify actual provider writes. Candidate lifecycle runs are pending. |
| WIZARD · Enclave QE with installer DEV | E2E. Installed plugin schema → live Wizard → installer Helm values and bootstrap (TC-D1-04, IC-1/8). | Follow TC-D1-04 from a QE browser on a disposable Enclave installation with the candidate OSAC plugin, Wizard and installer chart. Exercise an empty installation and a staged first bootstrap against prepared stores. The procedure may run from any directory. | Real plugin, UI, Helm release and OSAC API. No simulated form or DNS provider write in this case. |
| FORMAT · deployment QE with DNS team | E2E recovery drill on a disposable OpenShift hub (TC-D1-01, TC-D4-09, IC-1–5). | Follow TC-D4-09 from an authorized QE host, in any directory. Requires a test-only Infoblox zone/view, independent reader and a lab control that can hold a real outbound DNS update from the test writer after source selection. Capture request progress without recording credentials. The DNS team needs evidence of terminal provider outcomes. | Real OSAC, Service, Infoblox and operand. A one-pass operand Job injects the alternate naming convention. The installed Operator and OSAC keep their production configuration. TC-D1-01 separately exercises actual image-change detection. |
| ROTATE · deployment QE | E2E from OSAC credential rotation through the running publisher to authoritative DNS (TC-D1-01, IC-1, IC-4). | From the authorized QE host, use the VM and DNS procedures in TC-D1-01 step 7 on the same disposable OpenShift deployment. The OSAC, OpenShift and DNS client commands can run from any directory. | Real Vault-compatible store, authenticated OSAC API, projected Secrets, Red Hat publisher and a delegated test zone with an independent DNS reader. Record the applied revision and the write and withdrawal in the intended view. The same installation supplies evidence for INSTALL and ROTATE. |

The [OSAC testing policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md) defines these tiers. The Infoblox lab, BIND contract target and DNS-specific test selectors are not established CI coverage. Infrastructure/QE own the lab prerequisite under the [design handoff](https://redhat.atlassian.net/browse/OSAC-6159). At decomposition, assign the BIND9 harness to networking development and private Infoblox lab provisioning to infrastructure/QE. Those dedicated tickets and the disposable OpenShift installer-ownership suite have no assigned implementation tickets yet. Networking QE and the CaaS template maintainer own the proposed Route 53 fixture in TC-D3-03. At decomposition, link its task, the DISPATCH and BIND harness tasks and the private Infoblox lab task to their execution rows. Infra/QE and the CaaS DNS owner must identify a supported driver and view before qualifying a shared Infoblox deployment. It has no separate implementation ticket. Enclave QE owns the Wizard run. Deployment QE owns the alternate-prefix drill. The candidate plugin build and dedicated fixture tasks are pending decomposition. Fulfillment and operator DEV own the proposed DISPATCH suite. It has no implementation ticket yet.

### OpenShift installer lifecycle

Installer DEV runs this proposed fixture on two independent disposable OpenShift hubs. Use a fresh hub for the installer-owned subscription and a hub with an existing platform-owned subscription for the shared case. Point `KUBECONFIG` at the hub under test. Use `PLATFORM=openshift PROFILE=vmaas-ci NS=osac` throughout. Prepare the profile’s AAP license, accessible candidate images, the two-version OLM test catalog, a working OSAC credential store and the identities required by the case. Keep the unrelated publisher and its Secret in their normal locations outside the OSAC release namespace. [Installer prerequisites and inputs](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/README.md#L151-L195)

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

**Execution:** HELM, INSTALL, FORMAT, HUB, API, VITEST, BROWSER, VM, ROTATE, DNS. **Preconditions:** Two tenants share an offering. Both start without allocations. Use separate Cloud Infrastructure Admin and Cloud Provider Admin sessions and two permitted test suffixes, one for tenant A and one that will stay unused. For the VM and browser steps, enable provider networking and prepare a routable pool and a tenant B guest with SSH access. Tenant B's DNS naming stays disabled. Use a disposable OpenShift hub and a test catalog with an initial bundle and an available upgrade for approval, upgrade and uninstall checks. Record the site's accepted Operator and operand digests and the named subscription owner for each variant.

##### Steps

1. As Cloud Infrastructure Admin create a system-scoped `DNS_PUBLISHER_CREDENTIAL`. Create DNSBackend `dns-ci` with that reference, provider configuration, hosted fixture zone, explicit provider zone ID and authority/view ID. Record its ID, observed revision and dedicated publisher name. Read its system identity, spec and status from the generated API. After the test backend becomes available, on the hub compare the projected backend ID/UID with the identifiers on the dedicated publisher and Secret. Check that none carries a tenant owner.
   - **Zone validation (API).** Try an empty list, a blank ID, a duplicate entry, ten unrelated hosted zones and eleven. Try creating an Infoblox backend with both `example.test` and delegated `apps.example.test`. Try adding each to a backend that already has the other. Use separate parent and child backends with distinct publisher labels as a positive control.
   - **Stage the suffix.** After the backend is available call `DNSPublicationDomains/Create` with `{"object":{"metadata":{"name":"domain-a"},"spec":{"backend_id":"<saved-backend-id>","zone":"dns.example.test","suffix":"a.dns.example.test"}}}`. Create `domain-b` for `b.dns.example.test` in the same zone with explicit `closed=true`. Get and List both IDs as infrastructure admin and check their effective `spec.closed`. Change a metadata label by maskless gRPC Update with `closed` omitted. Retry with an explicit mask selecting `spec.closed` and no value. Before qualification try picking the staged suffix and assigning its known ID as provider admin. Leave it closed on a failed or blocked check. Keep it closed after a successful site write and withdrawal while the candidate’s required view or handoff evidence is pending. After the site and applicable candidate checks pass, set `spec.closed=false` by masked Update for both test registrations. Apply a metadata-only Update to each and read both back. In a separate isolated fixture, check Create with explicit `closed=false`. Use controlled evidence in the API fixture and the live Infoblox procedure in TC-D6-02.
   - **Discover the choices.** In a fresh provider-admin session with no supplied IDs or infrastructure inventory grant, list assignable domains for unassigned tenant A. Exercise the create-tenant picker separately with an identity authorized to create the tenant. Page the choices in the API and check the CLI and console. Save the unused choice. As infrastructure admin close that registration. Try assigning its cached ID in the provider-admin session, then delete it as infrastructure admin and repeat Get and List.
2. Before either tenant has an allocation or assigned domain, read A's settings as its Tenant Admin through the API, CLI and console. As Cloud Provider Admin, select `a.dns.example.test` from A’s refreshed choices and set `spec.dns.external_ip.dns_publication_domain_id` to the ID returned by that session with `spec.dns.external_ip.enabled=false`. Repeat all three reads as A's Tenant Admin. Enable A with a gRPC update masked to `spec.dns.external_ip.enabled` only. Include the deleted domain ID in the submitted object, outside the mask. Repeat all three reads and read B with B's credentials.
   In the API suite, send a maskless gRPC update containing only an explicit false for `spec.dns.external_ip.enabled`. Read A again. Once any required current hub withdrawals are acknowledged, clear the assignment with only the domain ID in the mask and its value unset. Read A, refresh the provider-admin picker, then reassign the surviving domain. In an isolated fixture with all registrations closed, open the unassigned tenant’s picker. In a separate fixture offer two open registrations with the same suffix and verify the admin can distinguish and select each by ID.
3. Try the same enablement for B with a well-formed domain ID absent from the inventory. In the API fixture, call domain Create with a suffix of 55 `a` characters, 55 `b` characters and 50 `c` characters in three labels followed by `.dns.example.test`. Repeat with one more `c`. Use a 48-character readable label and the nine-character project label when checking the maximum ownership TXT name.
4. On the VM deployment reserve an IPv4 for B, attach it to the test guest and run the suite's external SSH check against the numeric `object.status.address` from `ExternalIPs/Get`. Read that reservation in the deployed console. In Vitest render the same Disabled response from a fixture.
5. Attempt Tenant create and enable with a missing Operator, stale publisher generation, wrong selector and overlapping publisher. In the API fixture, advance the ExternalDNS generation, retain `DeploymentAvailable=True` and keep the old selector running. Repeat with the new Deployment spec but stale Deployment status, zero replicas, an old Pod still running, and a changed publisher UID during the read. On disposable OpenShift expand a test backend’s zones through OSAC. Delay replacement Pod readiness through its Recreate rollout. Attempt enablement during that delay and after rollout. Then interrupt the publisher and recover without toggling Tenant.
6. Installer DEV exercises both subscription setups below on disposable OpenShift. On the clean installation leave both DNS seed lists empty. Check installation completes and there are no backends or domains. As infrastructure admin create the system-scoped typed credential, save the returned OSAC reference and create the backend and domain through the API. In a separate staged first-install fixture, use an existing protected reference in the target Fulfillment store. Try an unknown reference first, then retry with the correct reference and omit `closed`. Interrupt the seed after backend creation and retry. After completion, edit the backend, retire an unused seeded domain through OSAC and upgrade with the original seed. TC-D1-04 exercises both starting states in the real Wizard.
7. Deployment QE extends a backend’s zones, then adds a second backend with its own credential and domain through OSAC. Submit a reservation at each destination and verify both writers’ authoritative A/TXT. Rotate the first credential through the OSAC Secrets API without editing the backend spec. Record its new revision. Observe the Deployment template and active Pod markers and retry tenant enablement during rollout. Once the current revision becomes Available, create a fresh reservation and verify its exact IPv4 and every ownership TXT in the intended view. Release it and check authoritative removal before revoking old access. Sample the second writer’s original records as a control.
8. In HUB, restart reconciliation between projection and feedback. Fail retrieval, then simulate a delayed operand Secret copy after a changed input Secret is projected. Leave the prior healthy Pod and completed Deployment at their old credential marker. Advance the Deployment template before replacing the Pod. Restore each stage in order. Repeat with identical effective credential data and with a second rotation while feedback for the first is pending.

| Variation | Operator subscription and ownership check |
|---|---|
| Fresh hub | Enable the Operator subscription and choose its channel. Verify manual InstallPlan approval. Leave the initial plan pending, then approve and check that admission, CRD and webhook precede publisher activation. Present a subsequent candidate plan after the initial setup, withhold approval and verify the running image digests remain at the qualified versions. After bootstrap create an unrelated application publisher. Exercise the guarded uninstall on disposable OpenShift. |
| Existing compatible Operator | Leave installation disabled. Record the subscription’s approval policy and the existing subscription, OperatorGroup, unrelated publisher and Secret UIDs. In this disposable environment exercise the platform team’s upgrade procedure against a build absent from the site qualification record. Detect the digest change, close the domains, attempt a fresh enablement, disable an active test tenant and check its withdrawal and authoritative cleanup. Restore a qualified configuration and re-enable. For a planned change to TXT naming, use the isolated FORMAT fixture defined in TC-D4-09. Before starting the alternate writer, close the registration, disable all assigned tenants and create a reservation during the drain. Withhold promotion until hub withdrawals are confirmed, the DNS team accounts for old writes under guard rail 5, and final authoritative cleanup of the original markers is verified. Resume service with the original qualified configuration. When qualifying a real format-changing replacement, repeat with its supported OSAC/publisher combination and verify the new attempt records exactly the new TXT names. TC-D4-09 exercises the separate case in which the alternate writer has already published. Test a generated publisher-name collision and a projected Secret-name collision in separately isolated backend fixtures. Upgrade, retire OSAC’s resources through the API and uninstall the OSAC release. |


##### Expected Results

- With tenant-settings permission alone the picker returns only open choices as ID and suffix, including before first assignment. No backend, zone references, credentials or cleanup details appear. Two registrations with the same suffix remain distinguishable by ID. A closed choice disappears on refresh. Submitting its cached ID fails with `FailedPrecondition` and preserves the previous selection. Omission and explicit true both produce a stored `closed=true`, including on a retried seed. The staged suffix stays out of the picker and direct assignment returns `FailedPrecondition`. An explicit false on Create or Update makes the qualified test registration assignable. An Update that omits the field preserves the saved value. A mask selecting it without a value returns `InvalidArgument` and preserves the state. The empty picker identifies the registration contact. Ten unrelated zones and multiple suffixes in one hosted zone are accepted. Empty, blank, duplicate, eleven-zone and nested hosted-zone inputs return `InvalidArgument`. A rejected Update preserves the running publisher and original configuration. Separate parent and child backends select only their own labeled sources.
- The backend Get returns its ID and metadata, the typed provider and zone settings, a credential reference, and output-only observed state. The publisher and Secret identify the same hub backend. Each domain Get returns its own `object.id` and effective `object.spec`, including the stored `closed` value. List includes both in `items`. After deletion, Get for the unused ID returns `NotFound` and only the surviving ID of the pair appears in List.
- Initially the Tenant Admin’s own-tenant List and a separately authorized provider-admin Get omit `status.dns.external_ip.assigned_suffix` and the CLI and console show “No domain assigned” for A. Once assigned, both reads return the surviving domain ID and its suffix (`a.dns.example.test` in the fixture). The CLI and console label the fields “External IP DNS naming” and “External IP DNS suffix”. The masked update enables A despite the stale ID in its input. The maskless update disables A. The explicit false preserves the saved domain ID and suffix. Clearing the assignment removes both, and reassigning the surviving registration restores both.
- B's update fails. A fresh Get still shows B disabled with no assigned suffix. Domain Create accepts the 50-`c` suffix (255 bytes on the wire for the ownership TXT name) and returns `InvalidArgument` for the 51-`c` suffix (256 bytes). The A name fits in both cases.
- The guest answers at the reserved IPv4 with the expected SSH host key. The deployed console shows Disabled on that allocation. The unit fixture renders the same label.
- Each premature enable returns `FailedPrecondition` and preserves the saved tenant state. A rejected Tenant create leaves no enabled tenant. With the expected source and zone settings running on all desired replicas and no old Pod running, both subscription cases admit enablement. A later outage preserves intent, local cleanup and IP use. The independent write and withdrawal check succeeds after credential rotation.
- In the naming-change rehearsal the candidate writes no records before promotion. After withdrawal the affected tenants have zero active sources and claims, including for the reservation created during the drain. After re-enable, each eligible allocation has one FQDN claim, its attempt lists the active qualified configuration’s expected TXT names, and authoritative answers match its IPv4 and current ownership. Obsolete markers are absent and the unrelated publisher retains its records. The fixture exercises the drain procedure. Production promotion requires a supported and qualified candidate.
- The empty installation succeeds with no DNS objects. Day-two creation returns one backend bound to the newly created credential and a closed domain. In the staged fixture an unknown reference fails before resource creation. Recovery and a partial-bootstrap retry yield one backend and one closed domain. Upgrade preserves the API edit and leaves the retired seed absent. The API creates one dedicated writer per backend. The original zone’s A and ownership TXT survive expansion and addition of the second writer. Replaced credential data reaches only the intended publisher’s input and operand Secrets. Store failure retains the last working Secret and marks rotation pending. The applied revision stays at the prior value while the copy or Pod is stale, and enablement returns `FailedPrecondition`. Only the current binding and revision with matching effective markers and a complete rollout become Available. Identical effective data can satisfy the check with the existing Pod. Stale feedback from the earlier rotation cannot acknowledge the later one. Collision attempts leave pre-existing objects intact and report an actionable reason. The unexpected build alerts the named owner. Closing domains rejects fresh enablements. Disabling the tenant withdraws its source, preserves numeric IP use and retains the writer and credentials through cleanup. Recovery reopens the verified domain. The shared subscription retains its approval policy through OSAC installation and removal, and its namespace, Secrets and unrelated writer retain identity and function after uninstall.

#### TC-D1-02: Reconcile existing and new eligible allocations

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** GO, DB, API, HUB, VITEST, VM, BM. **Preconditions:** Seed a detached reservation, VM and standalone bare-metal automatic allocations, automatic cluster API and ingress allocations, and a system default NAT allocation. Use trusted workload metadata. In GO, run the same trusted owner and endpoint combinations through allocation eligibility and compare the result with the expected included and excluded classes below.

##### Steps

1. Enable naming, then add another independent reservation. Include privately routed and internet-routable addresses in the test pool configuration.
2. Call `ExternalIPs/Get` for each eligible ID. Compare the selected Service's hostname and target annotations with `object.status.fqdn` and `object.status.address`. Inspect the hub for any ExternalIP publication Service belonging to either cluster endpoint or the system NAT allocation.

3. In the disposable DB fixture, give an older independent reservation the unexpected stored name `build_07` after migration and create a valid `build-07` in the same project. Repeat with the invalid input on the trusted VM or standalone bare-metal owner of an automatic allocation. Exercise first enablement, controller restart and disable/re-enable. Compare persisted names, IPv4s, attachments, claims and publication attempts. In HUB inspect the selected Services from the resulting intents. In API and Vitest use the resulting status to check the CLI and console wording.

##### Expected Results

- With naming enabled, the invalid allocation keeps its original resource identity, IPv4 and attachments. Get/List omit its FQDN and report `DNS_REQUESTED=False/InvalidDNSLabel`. The CLI and console explain the unusable stored name. Only the valid allocation claims and submits `build-07`. The invalid input creates no new attempt or Service on retry and completed disablement reports `Disabled`.
- Both address classes use the chosen suffix. Eligible allocations from before and after enablement receive their own names. Automatic names start with the workload name.
- Neither cluster endpoint nor the system NAT allocation receives an ExternalIP publication Service. Both cluster endpoint names and addresses retain their original values.

#### TC-D1-03: Disable one tenant while another publishes in a separate zone

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** VM, DNS, BROWSER. **Preconditions:** Use two test tenants on the same deployment and two distinct authoritative zones in the supported view. Create one backend per zone through OSAC. Register a domain on each and verify distinct publisher selectors and TXT owner IDs. Scope each publisher's credentials to its own zone. Give the QE runner authoritative query access to both zones. Start both tenants disabled and create one detached reservation named `build-07` in each.

##### Steps

1. As Cloud Provider Admin, call `Tenants/Update` for each tenant with its own registered `spec.dns.external_ip.dns_publication_domain_id` and `spec.dns.external_ip.enabled=true`. Keep both enabled. Save each reservation's FQDN and IPv4 from `ExternalIPs/Get`. On the hub, record the namespace/name of the Service selected by its assigned publisher.
2. Query each name in its assigned zone until its authoritative A and ownership TXT match that tenant's IPv4, publisher and Service. Save both answers for B before proceeding.
3. Set `spec.dns.external_ip.enabled=false` for A alone, masking only that leaf. After Fulfillment records local withdrawal, read the allocation by ID and in the tenant list. Refresh its CLI and console views and the tenant settings. Check these fields independently of authoritative cleanup. Poll A’s authoritative A and TXT for cleanup. Query B’s A and TXT alongside each poll and after B’s next publisher reconciliation. Read both tenants’ settings and allocations again.

##### Expected Results

- With both tenants enabled, each FQDN ends in its assigned suffix and each authoritative A contains exactly its reservation's IPv4. Each TXT identifies that zone's publisher and that allocation's Service.
- After local withdrawal, A’s `ExternalIPs/Get` and `List` responses omit `status.fqdn` and carry `DNS_REQUESTED=False` with reason `Disabled`. Its CLI and console show `Disabled` and no DNS name. The allocation keeps its ID and IPv4, and tenant settings still show the assigned suffix. A’s authoritative A and TXT pass the cleanup check by the deadline.
- B remains enabled with its original suffix, FQDN and IPv4. At every sample, B's A set and ownership TXT match the saved answers. A missing record, changed IPv4 or changed ownership in B fails isolation.

#### TC-D1-04: Save ExternalIP DNS settings through the installed Enclave Wizard

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | high | manual |

**Execution:** WIZARD. **Preconditions:** Enclave QE records the installed Wizard and OSAC plugin build IDs and installer chart version. The Enclave plugin owner confirms that this build consumes the candidate chart schema containing `externalDNS.enabled`, `externalDNS.channel`, `networking.dns.backends`, `networking.dns.domains`, `networking.dns.caasAuthorityViewId` and `networking.dns.caasTemplateDNSSubtrees`. An older schema or a missing compatible build blocks this run. Use two disposable installations, an offered channel and a test zone. Start the first with empty stores. For the second, use a prepared test Fulfillment database and its matching secret store. Create the typed credential through the target OSAC Secrets API in preparation, save its returned ID, and retain both stores for the first Helm release being tested. That release must have no completed seed. Protect all credential material throughout.

##### Steps

1. Open the OSAC configuration in the installed Wizard as infrastructure admin. Check the default subscription setting. Enable it and choose the test channel. Run each starting state below and save the resulting settings. For a seeded registration, first omit the required zone and attempt submission.
2. Apply the valid settings through the Wizard. Compare its saved choices with the user-supplied Helm release values. Check the installed Subscription channel. Read the backend and domain lists as infrastructure admin before and after the action specified for that row.

| Variation | Installer inputs and action |
|---|---|
| Empty installation | Omit both optional seed lists. After installation, verify both resource lists are empty. Create the typed credential through OSAC, use its returned ID to create the backend, then register the domain by API. |
| Staged first install | Use the pre-existing OSAC credential ID in a backend seed. Supply the CaaS authority/view binding and the template subtree `clusters.<test-zone>` for the staged hub. Correct the missing zone, supply the suffix and omit `closed`. Run the first bootstrap against the prepared stores. Read the seeded backend and domain. |

##### Expected Results

- The Wizard starts with the subscription disabled, exposes the two subscription inputs, both seed lists and the optional CaaS authority/view binding and template subtree list and, when a seed is entered, rejects the incomplete registration with a message identifying the missing zone. The invalid submission produces no installer change.
- Both installations use the selected channel. The empty installation becomes ready without a DNS credential or any seeded DNS objects. Its later API-created backend uses the returned credential ID. The fresh installation leaves CaaS coordination unset. The staged installation preserves the backend reference, zone, suffix and both CaaS inputs through Helm. It returns exactly one seeded backend bound to that ID. Both resulting domain registrations default to `closed=true`. Saved Wizard values, Helm release values and captured evidence contain no DNS credential data.

### D2 — Stable names and first claim

#### TC-D2-01: Assign stable names across projects and tenants

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4 | high | automated |

**Execution:** GO, DB, HUB. **Preconditions:** Use the same readable name in two tenants and in sibling projects named engineering.dev and finance.dev. Create two differently named reservations concurrently in one previously unused tenant/project pair. Create a reservation named `payments-ledger-eu-west-build-000001-abcdefghijklmnopqrstuvwxyz` (63 characters, with a hyphen at position 37). Include the tenant root Project. Attempt to set the token via public Project create and update.

##### Steps
 In GO, pass known tokens from two project scopes and verify the exact composed labels, including a shared token for two inputs from one scope. Run the length and digest examples below through the same helper. Also pass a 63-character stored name made from 50 lowercase letters, an underscore and 12 more letters. Expect `InvalidDNSLabel` before shortening, even though the underscore is beyond the retained portion. Keep the valid 63-character control.
1. Read the assigned FQDNs, repeat reconciliation, and compare a restarted controller's assignments for those same allocations.
2. Compare the middle label on the two concurrent reservations. In the DB suite, force one token candidate for a new scope to collide with an existing token and repeat assignment with a fresh candidate. Check the 63-character resource name, shortened first label and full ownership TXT wire name.

##### Expected Results

- The middle label matches `^ext-[a-z2-7]{5}$` and omits literal tenant and project names. The two reservations in one tenant/project share the same persisted token before and after restart. A forced collision leaves the existing scope’s token intact and assigns a different token to the new scope. Different tenants and full project paths receive distinct tokens. The readable part of a short name is unchanged. The persisted value belongs to the Project, including root, and user input cannot select or modify it.
- For the original 63-character `name`, `hashlib.sha256(name.encode("utf-8")).hexdigest()[:10]` returns `8e77a94eaf`. This suffix shortens the readable label. The tenant/project scope token is stored separately. The first label is exactly `payments-ledger-eu-west-build-000001-8e77a94eaf` before and after restart. The complete TXT name fits the DNS wire limit. The stored resource name still equals the original 63-character input.

#### TC-D2-02: Separate reserved prefixes from competing FQDN claims

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-6, IC-7 | critical | automated |

**Execution:** GO, DB, HUB, VM, BM, VITEST, BROWSER, DNS. **Preconditions:** Create a VM and an independent reservation with the same readable name in one project and suffix. Arrange concurrent assignment.

##### Steps

1. With tenant naming off, create the independent reservation and same-named VM with automatic external access. Verify that the automatic ExternalIP resource name is `auto-eip-<owner-id>` and the independent reservation retains its chosen name. For each fixture, wait until `ExternalIPs/Get` reports an IPv4 in `object.status.address` for each. Record their creation times and immutable IDs. Use a free FQDN in a clean test zone. Enable naming and process the newer allocation first. Repeat with creation order reversed and, in the DB fixture, with equal timestamps. Race a competing create with enablement and restart the controller during selection. Compare the claim rows, reservation DNS states and selected Service. Disable, wait for withdrawal, and re-enable with the same eligible allocations. Repeat first-time enablement with a pair created while naming was off.
2. Release the winner, allow retirement and handoff, then check the promoted reservation through the API, CLI and UI. Save its allocation ID and keep its publication active in the first project for step 3.
3. In a separate tenant fixture, race two eligible allocations for a free FQDN while naming is on. In the tenant from step 2, use a fresh project. Keep an older independent reservation pending until a newer automatic allocation holds `build-07` there, then give the older one an IPv4. Record both allocation IDs, addresses, attachment state, suffix and Project token.

   Disable naming for that tenant. Hold the current withdrawal acknowledgements for the promoted reservation and the new project’s holder. Replay stale feedback and try to re-enable. Deliver only the new project holder’s matching acknowledgement and try again. Inspect the first project’s claim rows. Deliver the promoted reservation’s matching acknowledgement. After Fulfillment records both withdrawals, restart Fulfillment and the hub controller and create an allocation while disabled. Inspect the tenant’s Services, FQDN claims and cleanup history before re-enabling.

   In a separate DB run, let a winner commit its claim and publication intent and never deliver its first submission feedback. Have a second reservation contend for that name without ever winning it. Disable before delivering the matching withdrawal. Inspect the claim rows, attempts and requested withdrawals for both IDs before and after that acknowledgement.
4. Re-enable the same suffix. In the new project, process the newer allocation first and check both reservations and the selected Service. After DNS converges, check the A and every ownership TXT for that project’s `build-07`. Release the older allocation and verify the waiting allocation can publish. Repeat with the older reservation obtaining its IPv4 while naming is off.
5. In DB, configure two registrations with the same suffix in different views. Disable and drain an uncontested holder in the first view, move it to the second, and re-enable. Replay the former view’s withdrawal after the same allocation has reacquired the FQDN. Inspect the claim rows and history for both destinations. Use a competing DB transaction to request the same A name in the former view while the new claim is live.
6. Run the same input table through GO and the DB/controller fixtures. In those fixtures, use `a-web`, `aaaa-web`, `cname-web`, `ns-web` and `external-dns-web` as the readable names for independent reservations and trusted VM and standalone bare-metal owners. Include a long name that still begins with a reserved prefix after shortening. Exercise the rule first in an empty project, then with an eligible `web` already published. Include allocations made before and after enabling the tenant. Disable, re-enable, release `web` and restart reconciliation.
7. On deployed OSAC, create an independent `a-web`, a VM `cname-web` and a standalone bare-metal instance `ns-web` with automatic external access. Inspect IDs, original names, IPv4s, provisioning and attachment state, Get/List, CLI and UI, and selected publisher Services. Verify eligible controls `a`, `api-web`, `cname1-web` and `team-a-web` in the component suite. On the deployed stack, publish `web` and read its authoritative address and both ownership markers before and after reconciling the reserved allocations.

##### Expected Results

- At each enable, contenders for an available FQDN are considered oldest first, with the lowest immutable allocation ID breaking an exact tie. For the same eligible contenders and available names, the same allocation wins both selections. Restart or duplicate processing cannot change a committed winner. While naming stays enabled, normal concurrent claims on a free FQDN yield one winner. The other allocation shows the proposed name and `NameConflict` and remains usable by IP.
- In the older-reservation case, the newer holder keeps the name when the older reservation obtains its IPv4. Both re-enable attempts return `FailedPrecondition`. Even after the new project’s withdrawal is recorded, the promoted reservation’s FQDN claim remains protected until its own matching acknowledgement arrives. After both are recorded and reconciliation completes, the disabled tenant has zero FQDN claims and zero publisher Services, including after restart and allocation creation. Both original IPv4s, IDs and attachments in the new project, its Project token and the tenant’s assigned suffix match the saved values. The former attempts remain available for cleanup.
- In the separate DB run, the winner’s claim and attempt commit together. Its claim stays protected until the matching withdrawal is recorded, even though its first submission feedback never arrived. The contender has no claim, attempt or withdrawal to acknowledge. Disable completes when the winner drains.
- Re-enabling now succeeds. In the new project, the older reservation claims the FQDN and the only Service for that project’s `build-07` FQDN. The newer allocation reports `NameConflict` and remains usable by IP. At convergence the A contains only the older reservation’s IPv4 and every ownership TXT identifies its source. On release the waiting allocation takes over and the A and TXT identify its address and source.
- Every matching label yields `DNS_REQUESTED=False` with reason `ReservedDNSPrefix` while naming is enabled. Get and List omit `status.fqdn`. The CLI and UI leave the name empty and identify the reserved prefix. No matching allocation acquires a claim, records a publication attempt or emits a publisher Service. Releasing `web`, re-enabling naming and restarting do not turn these into retryable conflicts.
- The original resource names, IPv4s and provisioning and attachment behavior are preserved in all allocation modes. The eligible controls receive their ordinary FQDNs. The A and both TXT records for `web` identify only the eligible `web` allocation throughout the deployed check.
- The cross-view move frees the former claim during disablement and reacquires the FQDN for the destination view on enablement. The competing transaction cannot claim the same A in another view. Delayed feedback preserves the winner’s claim, the new Service intent and the former cleanup entry.

### D3 — Coexistence and ownership

#### TC-D3-01: Publish independently and preserve other records under the same suffix

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-9 | critical | automated |

**Execution:** VM, DNS. **Preconditions:** Enable only ExternalIP naming for the test tenant. Use a disposable shared authoritative zone and view, with disjoint reservation and CaaS subdomains. Seed a separately owned A/TXT pair with the same readable first label under another subdomain of the test suffix. Use seeded CaaS records for `api.demo.clusters`, `api-int.demo.clusters` and `*.apps.demo.clusters` relative to the shared zone. Record their authoritative A values and any ownership records. Choose an application name under the wildcard that has no explicit record. Seeded controls exercise DNS coexistence. TC-D1-02 separately tests eligibility using cluster allocation metadata. For the overlap steps enroll only the automatic writer, with a verified empty template subtree list. Use separate disposable fixtures and read the actual persisted project label before constructing the CaaS inventory.

##### Steps

1. Create a named VM allocation and verify its authoritative IPv4 and ownership TXT. Release it and verify authoritative cleanup. Before creation, while published and after cleanup, read the same control records in the same view, including the literal wildcard owner. Resolve the fresh application label from the permitted client at each stage.
2. For an exact collision, let `P` be the actual project label (for example, `ext-k4m7s`). Use a CaaS inventory fixture whose HostedCluster name equals `P` with base `clusters.<test-zone>` and a reservation named `api` using that base as its suffix. Both paths request `api.P.clusters.<test-zone>`, substituting the value of `P`. In fresh fixtures, introduce the CaaS inventory first and then the ExternalIP, and reverse that order. Save the earlier owner’s records before introducing the contender.
3. For a wildcard collision, use `apps.demo.clusters.<test-zone>` as the proposed ExternalIP suffix. The address `web.P.apps.demo.clusters.<test-zone>` and its two TXT names all fall below the CaaS wildcard. Exercise both inventory orders. Sample both CaaS API addresses, the literal wildcard and a fresh application lookup before and after each attempted conflicting write. Repeat the guard at domain move and when adding an authorized zone to an existing backend.

##### Expected Results

- In the disjoint control, the permitted client resolves the allocation to its reserved IP while it exists. Both cluster API names retain the API IPv4. The literal wildcard retains the ingress IPv4, the application lookup returns that IPv4, and any existing control ownership records retain their original values.
- The name in the disjoint control uses `ext-<scope>`. Its publication and withdrawal preserve the separately owned A/TXT. In each overlap fixture, OSAC identifies the conflict and withholds the conflicting write. Existing records and any applicable wildcard answer match their baseline. If ExternalIP was first, its A and both ownership markers retain their values and the later CaaS path cannot overwrite them. If CaaS was first, the two API answers, wildcard and application lookup keep their original values. The allocation remains usable by IP. TC-D3-03 checks the live writers and authoritative answers. TC-D3-04 exercises concurrent decisions before dispatch.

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

#### TC-D3-03: Verify live CaaS endpoint DNS across ExternalIP publication and release

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-9 | critical | manual |

**Execution:** CAAS. **Preconditions:** Networking QE and the Cloud Infrastructure Admin prepare a disposable delegated public Route 53 test zone and an authorized client. Set `DNS_CLASS=dns.route53.dns` and `DNS_ZONE` to that zone for CaaS. Allow the cluster base domain in the endpoint playbook. Configure the Red Hat AWS publisher through DNSBackend for the same hosted-zone ID with a separate scoped identity. Record the actual account/zone binding, both component versions, Operator and operand digests and authoritative servers. Enroll the automatic ClusterOrder dispatcher with the same authority/view ID and a verified empty template subtree list. Supply a template using that dispatcher, an address pool for both endpoints and an ExternalIP tenant with naming enabled. Use a fresh fixture for each row below. For contested rows, configure the domain and tenant before either writer requests a name. Use distinct IPv4s and the actual persisted project label `P`. For the two API rows use a proposed lab-only variant of `ocp_small` named `qe-dns-exact-name`. First read `P` from a differently named reservation in the same project. Pass that literal label to the fixture as its HostedCluster name. The stock template takes this name from the generated `order-…` resource. In the QE variant use `P` consistently for HostedCluster creation, name-based access and kubeconfig lookup, and teardown. Keep the real working namespace, order association labels and the automatic API/ingress jobs. Before scoring a result, use the controller’s order-label selector to find exactly one HostedCluster in that namespace, then check its actual name and base domain against the expected FQDN. Verify teardown removes that object. Record the case as blocked until this fixture is available. [Default template](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-aap/collections/ansible_collections/osac/templates/roles/ocp_small/tasks/install.yaml#L30-L60) · [Controller lookup](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-operator/internal/controller/clusterorder_controller.go#L1275-L1292) A no-op driver or pre-created endpoints cannot exercise this case.

##### Steps

1. For the disjoint control, create a disposable CaaS cluster with automatic public API and ingress access or use a live test cluster provisioned that way. Match the ClusterOrder UID and its HostedCluster. Read the order with `oc -n <namespace> get clusterorder <order> -o json`. In `status.jobs`, save the task, manager, state and AAP job ID for `publish_public_dns_api` and `publish_public_dns_ingress`. Require manager `none` and state `Succeeded` on both. Save the allocated API and ingress IPv4s and the HostedCluster name and base domain. [Controller checks](https://github.com/osac-project/osac/blob/26d4c2b9c/osac-operator/internal/controller/clusterorder_networking.go#L86-L97)
2. Before creating the ExternalIP, query the intended authority for the A records of `api.<cluster>.<base>`, `api-int.<cluster>.<base>` and the literal `*.apps.<cluster>.<base>`. Quote the wildcard when using a shell. Save the baseline answers and any ownership markers identified by the CaaS DNS team. From the permitted client resolve a fresh, otherwise unused label under `apps.<cluster>.<base>`.
3. Create a separately named ExternalIP reservation in the test tenant. Wait for its exact authoritative A/TXT, then repeat the three authority queries, check the saved markers and use a new wildcard client label. Release the reservation, verify its owned A/TXT have cleared, and repeat the CaaS checks with another fresh label. Keep the cluster live through the final observation.
4. For each contested row, submit the first request alone and wait for its real DNS write. Record the owner, IPv4, expected ownership TXT and authoritative answers. Submit the contender through its normal OSAC API. Save the endpoint condition and AAP job history for the order UID, the reservation’s condition and its selected Services. Query the same authority after the rejection and after an observed controller retry while the winner still holds the name.

| Variation | Live fixture and request order |
|---|---|
| Disjoint control | Run steps 1–3 with the cluster and reservation under sibling suffixes. |
| API, CaaS first | Publish both cluster API names at the API IPv4. Then request an ExternalIP named `api` under the cluster base so its FQDN equals `api.P.<base>`. |
| API, ExternalIP first | Publish that reservation first. Then create the order whose automatic API endpoint needs both `api.P.<base>` and `api-int.P.<base>`. |
| Ingress, CaaS first | Publish the cluster wildcard. Then request `web.P.apps.<cluster>.<base>` using `apps.<cluster>.<base>` as the reservation suffix. |
| Ingress, ExternalIP first | Publish that reservation first. Then create the order whose automatic ingress needs `*.apps.<cluster>.<base>`. |

##### Expected Results

- In the disjoint control, both CaaS publication jobs succeed and the reservation gains and loses only its own records. At all three checkpoints the API names return the API allocation, the literal wildcard returns the ingress allocation, and the client resolves a fresh application name to that ingress IPv4. Existing CaaS ownership records, if present, retain their baseline values.
- When CaaS is first, save the winning endpoint’s successful AAP job ID. The losing reservation keeps its IPv4, reports `NameConflict` and emits no selected Service. For API, both API names retain the cluster API address. For ingress, the literal wildcard and a fresh application name retain the ingress address. The reservation name itself may resolve via the wildcard. The authoritative samples must preserve the winning records and any applicable ownership TXT, with no new ExternalIP ownership value.
- When ExternalIP is first, its authoritative A and all expected TXT continue to identify its address, publisher and Service. ClusterOrder must reach the ownership check and report the overlap. No publish or cleanup job for that rejected endpoint may appear, including after retry. Check both names of the rejected API pair or the literal wildcard and a fresh application lookup for rejected ingress against their baselines. Other endpoints can proceed independently.
- A missing prerequisite or a contender that never reaches the ownership check leaves that variation unverified. A losing write, a changed winning record, or a wrong authoritative answer at the deadline fails the variation.
- Record this result against the tested provider pair. To qualify shared Infoblox, repeat with a documented supported CaaS driver, separate identities and an independent reader of the same Infoblox view. If that pair is unavailable, keep shared Infoblox unqualified. TC-D4-02 and TC-D6-01/02 still run against Infoblox for ExternalIP.

#### TC-D3-04: Arbitrate concurrent ExternalIP and ClusterOrder DNS writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-3, IC-4, IC-6, IC-8, IC-9 | critical | automated |

**Execution:** DB, DISPATCH. **Preconditions:** For steps 1–3 use an enrolled automatic dispatcher with verified empty template bounds on the shared authority/view, an enabled tenant and an actual persisted project label `P`. Reuse the exact API overlap and wildcard fixture from TC-D3-01. In DB use independent PostgreSQL connections and a barrier immediately after taking the authority lock, before the winning transaction commits. In DISPATCH run the real controller entry points, persist the winning private intent or claim and pause its response or downstream submission. Record AAP task names by order UID and actual selected Service annotations by allocation ID.

##### Steps

1. Start with neither writer holding the name. Start the first path shown below and pause it. Submit the other path for the same authority/view while the first is pending. In DB confirm the contender waits on the common decision. Release the first transaction, then observe the contender's result. Include a disjoint allocation under the same authority as a control.
2. In DISPATCH run both requests with the same ordering. Drop the winner’s first response, restart its reconciler, and re-read current intent. Observe which annotated Service or publish job appears. Retry the losing path and an older release revision. Inspect the endpoint condition, DB grant, allocation status and recorded publish/remove calls. Send a grant update from an identity assigned to a different hub. Send an ordinary Cluster status update that omits the intent field. Read back the winner.
3. Release the winner. For a CaaS grant, pause the required removal and verify the contender remains blocked, then confirm cleanup. For an ExternalIP winner, withdraw its Service but withhold former-writer retirement evidence, retry CaaS, then complete retirement. Check that the waiting path can succeed after the relevant guard clears. Exercise a rollback before the first transaction commits in a fresh run.
4. In DISPATCH, exercise first enrollment through the proposed `osac dns enrollment` CLI against installed Fulfillment as Cloud Infrastructure Admin. Use a fresh shared authority/view with closed ExternalIP registrations, an already-running CaaS job that could still write, and a withdrawn ExternalIP source with a provider request outstanding. Keep an independently enrolled authority as a control.
   - Stop the old dispatchers. On the test authority call `begin` before binding. Use `get` to save the paused revision and “waiting for dispatcher binding” blocker. Try `record` with an empty inventory and `resume` at that revision. Race the same resume against the first IC-8 binding. In DB use separate connections and the authority lock to exercise each commit order. In DISPATCH send the binding through the installer and the concurrent resume through the enrollment API. Inspect phase, binding, history, revisions, grants and recorded launches.
   - On a fresh authority exercise the reverse order. Bind first, then repeat both `begin` and the identical binding. In a DB-only integrity fixture with an Active row missing its binding, try a first bind and grant request. Expect an infrastructure error, with no new binding or grant. On the test authority re-read the bound revision and expected writers. Before importing one writer’s items, call `resume <authority-view-id> --revision <current-revision>`. Expect `FailedPrecondition` identifying incomplete inventory. Submit an overlapping order and a disjoint order on the paused authority and a control order on the other authority.
   - Through `record <authority-view-id> --revision <current-revision> --file <inventory-file>`, submit the stopped dispatcher’s fencing evidence and the inventory, including the older job and the outstanding ExternalIP request for the disjoint name. Confirm that the imported grant is held. Restart Fulfillment and the dispatcher against the same PostgreSQL database, retry both pending orders, and repeat `begin` and `get`. Expect the saved progress. Try `resume` with the previous revision (`Aborted`), then the current revision (`FailedPrecondition` identifying the unsettled write). Try to open the ExternalIP registration. Inspect actual held grants and AAP calls by order UID.
   - Have the controlled provider complete the late write and supply its terminal outcome and cleanup evidence. Call `record` with that evidence and re-read the revision. While the pending disjoint order can now proceed on resume, run the TC-D5-01 denied enrollment requests with the three non-infrastructure identities. Compare the trusted enrollment read, held grants and AAP publish/remove calls for both orders before and after. Then call `resume` as Cloud Infrastructure Admin. Verify `get` reports `Active` and the ExternalIP registration is still closed. Retry both orders while the imported job is still running. Finish that job with a request outstanding and try to release its grant. Fence further writes, establish settlement, complete endpoint removal and retry the overlapping order. On a separate CaaS-only deployment using an unshared destination, exercise its existing endpoint path.
5. With the authority active, keep a live grant and save its owner, binding, phase, revision and inventory. Through the installer binding path, as an authorized configuration owner, try first a different control hub, then a distinct automatic dispatcher on the configured hub. Use a second authenticated OAuth client on the same hub and the live grant’s actual order UID, endpoint and revision. Explicitly request its grant, request an update and try to release it. Also read ordinary Cluster feedback with a caller authorized for that read. Have each rejected candidate try to dispatch. Reapply the original binding, retry Begin, rotate the enrolled client’s credential and restart its replica. Use that client to read the live grant and submit a fresh disjoint order. Inspect the authoritative enrollment read, grant owners and recording AAP by order UID.

| Variation | First transaction and competing request |
|---|---|
| Exact API name, CaaS first | ClusterOrder requests both API names. ExternalIP requests `api.P.clusters.<test-zone>`. |
| Exact API name, ExternalIP first | ExternalIP requests the address name before ClusterOrder requests the pair. |
| Ingress subtree, CaaS first | ClusterOrder requests the wildcard subtree. ExternalIP requests `web.P.apps.demo.clusters.<test-zone>`. |
| Ingress subtree, ExternalIP first | ExternalIP requests the name inside the subtree before ClusterOrder requests ingress publication. |

##### Expected Results

- A committed winner owns the complete endpoint set or the single allocation claim. An aborted transaction leaves no grant and the contender can win. The disjoint control proceeds. A lost reply and restart reuse the same grant. A stale version returns `Aborted` and an unrelated hub gets `PermissionDenied`. An ordinary status update preserves the grant.
- When CaaS wins, the recorder receives the expected API or ingress task for the admitted intent. The contender has its IPv4, `NameConflict` and no annotated Service. When ExternalIP wins, its selected Service carries the saved FQDN and IPv4. ClusterOrder reports the endpoint overlap and the recorder has no publish or remove for that rejected intent. The API pair is admitted or rejected as a unit.
- Local withdrawal alone cannot admit a CaaS successor over an outstanding ExternalIP writer. An outstanding CaaS removal keeps the subtree or API pair protected. Once the former writer clears its required cleanup, retry admits the contender. TC-D3-03 supplies independent deployed DNS evidence.
- Before binding, Record and Resume at the current revision return `FailedPrecondition`. If binding commits first, the racing resume gets `Aborted` for the stale revision. Both orders preserve the original record and leave exactly one binding revision increment, no attested inventory, no grant and no job. Binding first starts paused and bound. Reapplying that binding or repeating Begin leaves the revision and inventory intact.
- Each premature resume at the current revision leaves the enrollment paused and identifies the missing binding, inventory or evidence. During enrollment, neither new order for the paused destination gets a grant or launches a job, including after restart. The order on the other authority launches. Inventory commit alone admits neither order while the old ExternalIP request is unsettled, and the affected registration stays closed. After settlement and cleanup, the disjoint order launches. The imported CaaS grant blocks the overlapping order even after the job exits with a request outstanding. Only after settlement and endpoint cleanup can retry launch that order. Denied admin calls change no enrollment evidence, grant or recorded job. Authorized resume admits the disjoint order exactly once.
- Both attempted membership changes return `FailedPrecondition`. The saved binding, revision, inventory and live grant survive both refusals and the same-binding retries. The second same-hub client gets `PermissionDenied` on each explicit grant read, update or release. Ordinary feedback reads omit grant data. The held grant and the recorded publish/remove counts stay unchanged across denials. Neither newcomer launches through the legacy path. After rotation the enrolled replica sees its original grant and launches the fresh disjoint order once.

#### TC-D3-05: Keep template-owned DNS in a separate subtree

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | critical | automated |

**Execution:** HELM, INSTALL, DB. **Preconditions:** Installer DEV applies the candidate chart to the test hub. Use one authority/view and a closed ExternalIP registration for `access.<test-zone>`. Supply reviewed NICo or CI template configuration constrained to `clusters.<test-zone>`, including its effective external-access role and allowed base domains. DB uses the real Fulfillment admission code and PostgreSQL with that verified configuration as input. This case tests OSAC’s configuration checks without running a legacy DNS job.

##### Steps

1. Enroll the authority without the template subtree list. Attempt to open the registration. Apply the verified list containing `clusters.<test-zone>` through a Helm upgrade with seeding already complete and retry. Assign the open domain and submit a reservation.
2. Create a closed registration for `apps.dev.clusters.<test-zone>` and try to open it. Check equal and parent suffixes as well. Use `otherclusters.<test-zone>` as a sibling control. Inspect the picker and the effective scopes after each attempt.
3. With the reservation still active, try to expand the declared template bounds to the entire test zone. Close the reservation domain and retry while its earlier attempt still needs retirement. Keep the current template configuration in place. Drain and retire conflicting used registrations and close unused ones. Retry the scope expansion before applying the wider template configuration. In DB race reopening a conflicting domain against expansion using independent transactions.

##### Expected Results

- Omitted bounds keep sharing closed. Verified sibling subtrees permit the registration to open and the reservation to submit. Each equal, ancestor or descendant conflict returns `FailedPrecondition`. The conflicting registration stays closed and absent from the picker. DNS label boundaries preserve the sibling control.
- A rejected expansion keeps the previous effective bounds and the live reservation. Closing alone cannot release a prior DNS attempt. After retirement the wider scope can take effect. At most one conflicting concurrent change commits. On a separate hub with only the automatic dispatcher, pass an explicitly empty list through Helm and read back the empty list in Fulfillment. It permits the per-endpoint arbitration in TC-D3-04.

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

1. Try to change the domain while enabled. Disable naming. In HUB, hold an old Service create before it reaches the API, then repeat with a patch paused after reading the old UID and resource version. In API, try a domain change, clearing the selection and re-enabling with no acknowledgement while the Service list is empty. Deliver a withdrawal acknowledgement for an earlier revision and one for a replaced hub UID. Retry each operation.
2. Resume the old write on each side of the current withdrawal acknowledgement, including across a controller restart. Read the Service and its annotations directly. In VM, hold old Service deletion, disable naming and retry a switch twice. Release the hold without another tenant call. Wait for feedback on the current hub UID, generation and withdrawal revision. Select the new domain and re-enable. Compare the allocation and attachment IDs and check both authorities and the permitted client. With the destination backend already Available, hold the former backend unavailable and verify its Service can still be withdrawn. Attempt a switch before its matching acknowledgement arrives. As the provider admin, refresh the Tenant read before withdrawal, after current acknowledgement and claim release, and after selecting the disjoint destination while old DNS remains unverified.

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

**Execution:** DB, API, VM, BROWSER, DNS. **Preconditions:** Publish two allocations in the former zone, one to retain and one to release. Save their allocation IDs, IPv4s, FQDNs, publisher and Service identities and domain ID. Derive each destination name from its existing readable and scope labels and the destination suffix. Use the [two-writer retirement fixture](#two-writer-retirement-fixture). Keep the second publisher active and save the A and TXT for an unrelated name it owns. Block only the original publisher’s access to the former authority. Keep the destination reachable and allow the authorized DNS test client to query the former authority.

##### Steps

1. As the Cloud Provider Admin, disable naming, wait for the hub withdrawal acknowledgements, select the destination and re-enable naming. Release one allocation with its tenant credentials. As the Cloud Infrastructure Admin, list live and archived ExternalIPs by former domain ID across all pages. Check that the allocation ID, publication revision, name, zone and publisher identify each outstanding entry in the CLI and console.
2. As the Cloud Infrastructure Admin, set `spec.closed=true`. Query both former names and the second publisher’s control name. With the old TXT owner still present and the local withdrawals acknowledged, leave the retirement evidence unverified and try Delete. Read `metadata.version` and `status.cleanup_revision`. In DB, change an archived entry’s ownership evidence during the authoritative DNS check. Use the latest domain version but submit the earlier cleanup revision and the reference to that DNS check. Separately submit the latest cleanup revision with a stale domain version. Check both before retrying. With the second backend still serving the same authority and view, retry removing the original writer. Its outstanding cleanup must still block removal.
3. Restore publisher access while keeping the retiring registration closed. On a second live registration of the same publisher, submit a fresh, disjoint reservation while the first registration is closed and its verification is outstanding. Capture publication of its exact A and expected ownership TXT in its view and recheck them after retirement. For Infoblox, have the site’s DNS team identify the NIOS audit evidence accessible to them and correlate outstanding requests by account, time, names and view. Exercise an unaccounted request before sign-off. Record the escalation and keep access to finish cleanup. Once all outstanding requests have settled, document the evidence under guard rail 5. From the authorized DNS test client, verify both former names in the intended view. As the Cloud Infrastructure Admin in OSAC, read the current revisions and attest to that evidence with `spec.retirement_acknowledgement`. Read back the audit evidence after a simulated lost response. Race a material history change against Delete. Verify changed evidence again if the change committed first. Leave the survivor published at its destination.
4. In a separate fixture, use a dedicated backend, credential and registration with one published reservation. Save the allocation ID and authoritative A/TXT. Block only this writer’s DNS access, close its registration, disable tenant naming, wait for the matching hub withdrawal and clear the tenant’s domain assignment. Attempt to remove the authorized zone, delete the registration and backend, and delete the referenced credential. Release the fixture’s only reservation and repeat all four attempts while its old DNS records remain. Find its outstanding history by archived allocation ID. Restore writer access, establish settlement, verify final authoritative cleanup, record the retirement acknowledgement, then retire the fixture’s resources in dependency order.

##### Expected Results

- Delete with outstanding use or unverified entries returns `FailedPrecondition`. Both stale attestations return `Aborted`. Neither verifies any entry. A successful acknowledgement records the authenticated actor, server time, evidence reference and exact checked revision on the matching entries. Archiving unchanged evidence preserves verification. A material change invalidates verification for the affected entry. Concurrent Delete cannot succeed on an obsolete snapshot. The live registration on that same publisher publishes the fresh name during retirement and preserves its A/TXT afterward. Missing provider evidence keeps the retiring registration closed and unverified. If the site cannot isolate the writers or observe settlement, record that limitation and the maintenance or escalation procedure. A static answer for a pre-existing record cannot pass the live-update check.
- By the recovery deadline, both former names and the released allocation's destination name pass the authoritative cleanup check. In the destination the survivor's A set contains exactly its saved IPv4 and its TXT identifies the destination publisher and Service.
- While the original TXT owner remains, Delete returns `FailedPrecondition` and the original publisher retains its credentials. The second publisher’s control name retains its saved A and TXT before and after retirement. Each unsafe OSAC edit leaves the old writer, its access and independent control records intact. After retiring all referring domains and satisfying outstanding cleanup, retire this backend. Only its managed publisher and projected Secret disappear. Any source credential referenced by another backend remains.
- In the single-reservation fixture, each premature removal returns `FailedPrecondition` before and after the final IP release. The archived attempt remains visible. OSAC preserves the writer configuration and credential reference so it can finish cleanup when DNS access returns. The survivor in the main fixture continues to resolve at the destination.
- Local withdrawal alone never reports authoritative confirmation. For a reused name accept the replacement’s exact A/TXT after verifying the former allocation no longer owns it. After all dependencies and outstanding checks clear, deregistration succeeds with an auditable acknowledgement.

#### TC-D4-05: Recover a missing Service and reject stale feedback

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4, IC-5 | critical | automated |

**Execution:** FEEDBACK, DB, HUB, KIND, API operator, DISPATCH, VM. **Preconditions:** Save current hub ExternalIP UID/generation, DNS intent and Service UID/resource version. Arrange delayed feedback and deletion. Use a live claimant and a replacement allocation with the same FQDN. Include an allocation whose first publication feedback is held and a contender that never acquired a claim.

##### Steps

1. Remove a live claimant’s Service using the authorized test identity. Restart reconciliation before repair feedback persists. Observe recreation without reallocating the IPv4 or relaunching Fabric provisioning. Repeat after intentional disable or release, including replaying the old watch event.
2. Reject the controller’s Service create and delete in separate test passes. Verify the tenant sees the submission failure while the address stays usable. Verify failed deletion holds release and retains the old destination for the Cloud Infrastructure Admin. Restore permission and observe both retries finish without a tenant edit.
3. Move A→B→A. In the HUB test fixture, inject a replacement hub ExternalIP with a new UID and the same generation as the original. Replay the original object's DNS feedback and a delayed delete using the stale Service UID/resource version. Check that the replacement's Service and the reservation's DNS status survive the replay. The fixture supplies the replacement solely to test stale feedback. In the FEEDBACK unit tables, pass the same old/current identities without API clients and verify the selected condition before exercising the HUB write.
4. Hold first feedback after the hostname and target reach the Service. Release the reservation immediately, restart the controller, and finish local withdrawal before delivering that first observation. Repeat with a lost response to the annotation patch. Inspect the archived former destination by domain ID. Release the never-winning contender as a control. In the disposable VM deployment, start with a detached reservation, interrupt the feedback path before enabling naming, and release after observing the annotated Service directly. Restore feedback and wait for the archive. Use HUB fixtures for precise replay ordering. Hold DNS feedback while the public allocation is deleting but the hub parent still exists. Restart before the receipt is saved and inspect the order of feedback persistence, hub deletion and Fabric release.
5. In API operator, verify a pool reaches Ready through actual operator feedback. Public ExternalIP creation returns `FailedPrecondition` and creates no DNS Service. In the networking-enabled DISPATCH fixture, seed the IPv4 and qualified backend prerequisites, then let the real OSAC controllers generate all DNS feedback. Compare the created Service UID and DNS revision to Fulfillment history and read the matching FQDN and `True/Requested` through the public API. Disable naming, wait for Service deletion and the matching hub withdrawal, then verify the public read omits the FQDN and reports `False/Disabled`. The VM run exercises the same path with real address allocation.

##### Expected Results

- Exactly one correct source exists for a live claimant; after intentional withdrawal there is none. Trusted tenant/owner, FQDN and IPv4 match the allocation. Old events cannot delete a replacement Service or change DNS, allocation or attachment status.
- Before the annotation patch the reservation is Pending and the empty Service requests no DNS record. The attempted destination survives release, with allocation ID, publication revision, FQDN, IPv4, domain, publisher and expected Service name. A missing UID stays unknown until correlated evidence identifies it. Delayed submission cannot revive the name, supersede withdrawal or change the successor. No withdrawal exists for the never-winning contender. TC-D4-02 verifies the final authoritative owner. The hub can deliver withdrawal during public deletion without resetting allocation lifecycle. No hub deletion or Fabric release starts before Fulfillment durably saves the current acknowledgement. The hub finalizer checks child absence and attachment/NAT dependencies before Fabric release.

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

- The candidate CLI can read existing allocation fields on the baseline server and indicates DNS information is unavailable. The baseline CLI can read those fields on the candidate server. The candidate CLI shows Disabled before enablement and shows both assigned FQDNs after backfill.
- Premature retirement or downgrade is blocked while the only cleanup path is needed. Early deletion returns `FailedPrecondition`. The retirement acknowledgement also returns `FailedPrecondition` when only the empty tenant still references the domain. After references clear and the infrastructure admin attests to current authoritative evidence, retirement succeeds. After downgrade both reservation IDs, IPv4s and attachment state match the baseline snapshot.

#### TC-D4-07: Retain a claim when the hub disappears before withdrawal

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5 | critical | automated |

**Execution:** Fulfillment DEV extends the unit tests in `internal/controllers/externalip` with their fake hub client and reader. From `fulfillment-service/` run `ginkgo run --timeout 10m internal/controllers/externalip`. Use the DB component integration suite for persisted claims, archives and diagnostics with real PostgreSQL. Supply controlled hub feedback in both suites.

##### Steps

1. Request release for two detached allocations. The first holds a claim and has a recorded publication attempt. The second has never received publication intent. Hold the first allocation's withdrawal acknowledgement.
2. Exercise deletion with the hub deregistered, with a registered hub missing its ExternalIP object, and with no saved hub ID when canonical hub lookup fails. For the permanent-loss case, keep the hub reachable and its ExternalIP absent across retries. Reconcile twice. Read the finalizers, live and archived allocations, outstanding withdrawal and claim. In the DB suite, have another allocation request the first FQDN.
3. In a fresh run, persist the matching withdrawal and pause the simulated Fabric release with the hub ExternalIP still terminating under its finalizer. Keep the hub registered and run a Fulfillment deletion pass. Inspect the hub object and the live and archived allocation. Then simulate successful Fabric release and normal deletion of the hub object. Deregister the hub before Fulfillment’s final deletion pass. Run that pass and retry the contender’s claim.

##### Expected Results

- With withdrawal outstanding, the first allocation stays live with its finalizer, claim and cleanup history. Diagnostics identify the outstanding withdrawal. The contender cannot acquire the name. The controller issues no hub ExternalIP delete request across retries.
- After permanent loss of the hub ExternalIP, the hub object stays absent, the withdrawal stays unacknowledged and Fabric release never starts. The Cloud Infrastructure Admin can retrieve the allocation ID and outstanding withdrawal revision for escalation.
- The allocation without publication intent follows ordinary deletion and needs no DNS acknowledgement. During the planned drain, the first allocation stays live while Fabric release is pending, even with `Withdrawn` persisted. The terminating hub object remains visible and the allocation has no archive entry. After successful release and hub object deletion, Fulfillment archives the allocation with its acknowledgement and the contender can acquire the claim.

#### TC-D4-08: Move overlapping record names between writers in the same view

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** DB, API, VM, DNS. **Preconditions:** Use the [two-writer retirement fixture](#two-writer-retirement-fixture) with an open test registration on each backend for the same suffix. Use the evaluated two-TXT configuration. Use the FORMAT lab control to delay the first real provider update for a third reservation in tenant A, `late`. Capture its old writer, source UID and provider request. The control must hold that write after the publisher reads the Service and before it changes DNS. Tenants A and B share the former registration. Publish A’s `build-07` and B’s `web` and save each allocation, address, all record names and source identity. Save the authoritative A/TXT of an unrelated name on a separate registration using the old backend as a control.

##### Steps

1. Once the two baseline names have published, create `late` and hold its first update. Confirm its A and both expected TXT records are still absent. Block the old writer’s other provider writes and close its registration. Disable A, wait for the matching withdrawal, then attempt to select the new registration. Clear A’s old assignment and retry selection. Read A’s settings, the hub Services and authoritative records after each attempt. Have the infrastructure admin attempt retirement while B is still assigned.
2. Disable B, obtain the hub withdrawal, clear the assignment and release `web`. With B’s project now empty, select the new registration and enable naming. Create a new `web` reservation in the same project and record its new allocation ID. Its FQDN is free of live claims, but the archived attempt identifies the other writer for those names in this view. Restart reconciliation. In a separate DB/API fixture, race two writers’ first attempts for the same free name in one view. Commit one, then resume the other. Verify only the winning intent persists and only its writer can submit a source.
3. Restore the old writer’s access while keeping the captured first update paused. After withdrawal, record the current cleanup revision and the still-empty authoritative answers for `late`. Withhold attestation, try deleting the registration, and retry overlapping destination selection. Release the delayed write and observe its terminal outcome and the former writer’s A/TXT for `late` before allowing its cleanup pass. Let the old writer reconcile the withdrawn sources. Account for all affected instances and prior requests, then verify final authoritative removal of each former A and TXT. Submit the checked cleanup revision and the evidence covering settlement and final answers. Before deleting the old registration, retry A’s selection and verify B still has no Service publishing the disputed name. Delete the drained registration, leaving the old backend and its unrelated registration running. Select the new registration for A and re-enable. Allow B to reconcile without a tenant edit.

##### Expected Results

- Before retirement, A’s overlapping selections return `FailedPrecondition` with `InfrastructureActionRequired` to its authorized editor. The response identifies no other tenant, backend, record or writer. Each failed update preserves its preceding assignment, including the explicitly cleared state. Premature retirement returns `FailedPrecondition` for outstanding references or unverified cleanup. No destination Service submits either disputed name. B’s reservation keeps its IP and shows `NameConflict` even after restart. Infrastructure diagnostics identify the former registration, including B’s archived attempt.
- Empty answers for `late` and a current revision leave retirement unverified while its first write is pending. Delete and overlapping selection return `FailedPrecondition`. Capture the late write and subsequent cleanup before attesting. Mark the test blocked if the lab cannot establish that timing. After retirement, A’s original allocation ID and IPv4 remain intact. A’s name and B’s replacement `web` each resolve to their reserved IPv4, and every expected TXT names the new writer and current Service. The old backend’s unrelated control keeps its saved answers throughout. During the delayed cleanup a correct IPv4 by itself never permits the switch.

#### TC-D4-09: Recover after an unexpected publisher writes a different ownership marker

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | critical | manual |

**Execution:** FORMAT, DNS. **Preconditions:** Use a disposable test registration, an enabled tenant and a dedicated Infoblox writer. Record the baseline image digests, effective arguments and a separately owned A/TXT control in the intended view. Deployment QE prepares a one-pass Job from the pinned operand image in the disposable publisher namespace, with its scoped Service-read permissions. Reuse the test publisher’s Service source, selector, stable owner ID, zone restriction and Secret references. Replace the baseline TXT prefix with `drill-%{record_type}-` and set `--once`. For the evaluated baseline the expected markers for `web` begin with `external-dns-web` and `external-dns-a-web`. The Job generates `drill-a-web` under the same project label and suffix. The Job simulates a changed configuration using the real registry and provider. Keep the baseline and alternate writers’ provider access mutually exclusive. The lab must be able to hold and release a real update before delivery to Infoblox, identify it without logging request bodies, and independently observe its final disposition. Give the alternate Jobs distinct identities in the evidence and prevent automatic relaunch. [Operand one-pass mode](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L633)

##### Steps

1. Block only the baseline writer’s provider access. Reserve `web` and wait until OSAC submits its Service. Save the allocation history and verify the intended authority has no A or ownership TXT for it yet. Run the alternate Job against that same Service. Wait for it to exit. Before declaring the incident, read the exact IPv4 and the alternate marker naming this publisher and Service. Confirm the marker is absent from the saved attempt.
2. With the baseline writer still isolated, reserve `late` in the same project. Start a second one-pass Job with the alternate settings. Hold its first provider mutation for `late` after it has read the Service and before Infoblox applies it. While the request is outstanding, close the registration, disable the tenant and confirm both sources are withdrawn. From the independent reader, record absence of the A and all possible TXT for `late`. Attempt enablement by ID while closed. Record that sign-off is withheld.
3. Release the held request and allow that one pass to finish. Capture the late authoritative write after withdrawal. Stop or block the alternate writers from sending further updates, verify they cannot restart with access and account for all submitted requests with the DNS team. Record the writer identities, fence time and terminal provider outcomes. If the fixture cannot establish this ordering or the provider outcome, mark the drill unverified and keep the domain closed.
4. Keep the alternate writers isolated. Restore the qualified writer with the current source set. If the fixture-owned A for `web` remains, the DNS team verifies ownership before removing it. Capture the four `web` answers in the intended view. Require absence of its A and both baseline TXT names while the alternate TXT still identifies the retired Service. Exercise the support decision with the alternate arguments withheld and then available. Attempt enablement while the extra marker remains.
5. Once both configurations and the full set of names are known, have the DNS team finish ownership-verified cleanup for both allocations in the intended view. Record the final answers and compare the foreign control. Confirm the qualified configuration is running before reopening. Re-enable the tenant and verify each reservation’s exact A and all qualified ownership TXT.

##### Expected Results

- The empty DNS sample for `late` overlaps an outstanding update. Enablement by ID returns `FailedPrecondition`, and the late write demonstrates why the administrator withheld sign-off. A timeout or process exit alone cannot establish the provider outcome.
- OSAC’s saved attempt still lists the baseline markers. The pre-incident authoritative sample proves the other writer emitted the extra marker. Missing this checkpoint leaves the recovery drill unverified.
- The admin withholds sign-off when the alternate convention is unknown or its marker survives rollback. While closed, the domain stays out of the picker and enablement returns `FailedPrecondition`. The allocation retains its IPv4. The admin’s decision uses DNS-team evidence. OSAC enforces the closed flag.
- Before reopening, each retired record is authoritatively absent in the intended view and the foreign A/TXT match their saved values. After re-enable, the A matches the original IPv4, the qualified markers identify the current Service, and the alternate marker remains absent. Save both configurations, the withdrawal and held-request timestamps, writer isolation and provider completion evidence, the answers for both allocations and the reopening decision. This rehearsal does not qualify the alternate prefix for production.

#### TC-D4-10: Retain a deleting Cluster’s unresolved DNS grant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-9 | critical | automated |

**Execution:** DB, DISPATCH. **Preconditions:** For each variation persist an automatic CaaS endpoint grant in PostgreSQL and record a publish job whose outcome is unknown. Queue an overlapping ExternalIP. Create a second Cluster with no DNS grant. Use the installed controllers, real private API and recording AAP from DISPATCH. Supply controlled evidence for job termination, provider request outcomes and authoritative answers for the recovery procedure. TC-D3-03 exercises live writers.

| Variation | Deletion path |
|---|---|
| Missing ClusterOrder | Remove the original order from the hub before Fulfillment can observe terminal cleanup. |
| Decommissioned hub | Remove the test hub registration while the grant is held. |

##### Steps

1. Request deletion of both Clusters. Exercise the indicated path, restart the reconciler and retry the reservation. Read both Clusters, the held endpoint UID and revision, and any selected ExternalIP Service. Try to acquire a new endpoint grant on the deleting Cluster. Disable provisioning in a fixture and retry.
2. Attempt a masked recovery update as a tenant and as another hub. As the authorized infrastructure admin, omit the outcome or evidence reference, then try a stale Cluster version and a different grant revision. Capture whether any attempt releases the name. Restore the normal assigned-hub path in a control with a reachable order and complete its removal job.
3. For the stranded grant, fence future dispatch and stop the affected job after it has sent a provider request. Model an empty authoritative lookup while that request is pending. Withhold the admin attestation, retry the waiting ExternalIP and inspect its address, DNS status, Service and the held grant. Then deliver the late write, record the final provider outcome, remove the endpoint’s records and verify final absence of its API pair or ingress wildcard and applicable ownership records in the intended view. Submit `RemovedAfterFencing` with the evidence reference.
4. In a separate no-dispatch control, stop the dispatcher before launch and attest to `NeverDispatched` with the dispatch evidence. Submit the current Cluster version and matching UID, endpoint and revision. For the last held grant, drop the successful reply. Wait for Cluster archival and confirm the live row is gone. Let the waiting reservation acquire the name, then resend the identical authorized request with the original version. Read the audit entry and the successor’s grant or claim. Repeat with an unauthorized identity and then with different evidence.

##### Expected Results

- The no-grant Cluster finalizes normally. The other retains its finalizer and grant across retries and restart. Missing objects and disabled provisioning leave the contender with its IP, `NameConflict` and no publication Service. New grants on a deleting Cluster are refused.
- Unauthorized recovery returns `PermissionDenied`. Incomplete or mismatched evidence cannot clear the grant. A stale version on a fresh recovery returns `Aborted`. A confirmed normal removal releases only its matching grant.
- The initially empty lookup leaves the grant held. The waiting reservation retains its IP, reports `NameConflict` and has no publication Service through the late write and cleanup. After the admin attests to verified cleanup, recovery releases the matching grant once. After archival the authorized exact replay returns the recorded result with a single audit entry. The tenant or wrong hub receives `PermissionDenied`. Different evidence cannot replay the decision. All retries preserve the successor’s identity and ownership. The retained audit entry identifies the order, endpoint, revision, actor, time and evidence reference after Cluster archival. The Cluster finalizes after both endpoint grants clear. The waiting reservation can then submit its Service.

### D5 — Role-scoped visibility and publication evidence

#### TC-D5-01: Enforce tenant and provider reads and writes

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-5, IC-6, IC-7 | critical | automated |

**Execution:** API, INSTALL, VITEST, BROWSER. **Preconditions:** Use distinct Tenant User, Tenant Admin, Cloud Provider Admin and Cloud Infrastructure Admin credentials. Create controls in a second tenant and project. For the resolver test, provision a backend assigned to the calling hub and another assigned to a different hub.

##### Steps

1. Use A's Tenant Admin credentials with tenant settings and allocation read access and no provider domain inventory grant. Before A's first allocation, read its assigned suffix through the API, CLI and console while disabled. Check the console’s intended-network and application-connectivity guidance. As a settings editor scoped only to A, read the summary before any work and after A has moved to a disjoint destination and archived an allocation from the former registration. Its hub withdrawal is acknowledged. Keep B assigned to the former registration while its DNS records for A disappear. As infrastructure admin try to acknowledge retirement before draining B. Read A’s summary again. Close the former registration, drain all remaining references, then submit current guard rail 5 evidence for its entries. Read A’s summary before deleting the registration. Keep separate pending work for B on another registration throughout. Try reading B and writing A’s output-only cleanup state. Exercise missing summary data in the client fixture. Return to A’s Tenant Admin identity. Use B's known IDs in the scoped Tenant read and `ExternalIPs/Get`. Check for B's allocation across all pages of `ExternalIPs/List` as A.
2. In the API suite, try to update DNS settings as Tenant Admin, submit output-only DNS status, and list provider diagnostics as Tenant User. Repeat the authorized reads and writes through the CLI. Use tenant credentials and an identity granted only tenant-settings administration to create or update backends and read the infrastructure credential. As infrastructure admin, try to bind a tenant Secret and a system-scoped Opaque Secret containing otherwise valid provider keys. Try changing the Opaque type in place. With a tenant-settings-only grant try to create or rotate a DNS publisher credential, browse a tenant outside that grant, and list the infrastructure domain inventory. With Tenant Admin credentials try the assignable-domain picker. Check OSAC diagnostics and the hub namespace before and after.
3. As a Cloud Provider Admin authorized to edit A's settings, try an update masked to `status.dns.external_ip.assigned_suffix`. Separately, try to toggle naming with a mask selecting the parent `spec.dns.external_ip`. Read A's settings after each attempt.
4. In Vitest, check which controls render for each role fixture. In Playwright, sign in as each real role. Open the settings and diagnostics views directly and apply the tenant filters. Verify the permitted reads and updates and check that denied access exposes no other tenant's data.
5. On the installed cluster use the dedicated hub credential resolver identity. Resolve a backend bound to this hub, then request a backend assigned to another hub. Attempt ordinary Secrets/Get on the unrelated system Secret and on the DNS credential. Replace the authorized binding through OSAC, then call the resolver again using the original backend ID.
6. In the API suite prepare a paused enrollment ready to resume and an unused authority ID. Save the current revision, inventory, blockers and evidence as Cloud Infrastructure Admin. As Tenant User, Tenant Admin and Cloud Provider Admin with only tenant-settings access, call `DNSAuthorityEnrollment/Get` on both IDs, `Begin` on both IDs, and `Record` and `Resume` on the existing ID. Supply a valid evidence update and current revision so an authorized caller could change state. Compare the authorized reads after each role. As the infrastructure admin, confirm the unused ID is still absent, repeat `Begin` on the paused enrollment, compare it with the saved read, then resume it. TC-D3-04 checks actual dispatch across the denied calls.

##### Expected Results

- All four enrollment operations return `PermissionDenied` for each unauthorized role. Denied Begin and Get return indistinguishable errors for the existing and unused IDs and disclose no inventory, evidence or blockers. The unused ID stays absent. Both the authorized read and the authorized repeat Begin retain the existing phase, revision, inventory, evidence and blockers. The infrastructure admin can resume it.
- A's Tenant Admin sees its registered suffix even without a domain inventory grant. Reads using B's ID disclose no B settings or assigned suffix. A starts at `NO_OUTSTANDING_WORK`. Its archived attempt remains `AWAITING_DNS_VERIFICATION` in API, CLI and console even after the records disappear. Acknowledgement with a live reference returns `FailedPrecondition`. Once the closed, drained registration’s current acknowledgement succeeds, A returns to `NO_OUTSTANDING_WORK` before registration deletion. B’s separate pending work is never included in A’s summary. Out-of-scope reads expose no summary. A tenant reader without settings-edit permission receives no cleanup field. A write mask on the summary returns `InvalidArgument`. Missing data renders as unknown for the authorized editor. Both existing invalid mask attempts return `InvalidArgument`. Get still returns A's original enablement, domain ID and suffix. Assignment changes by the authorized Cloud Provider Admin succeed. Unauthorized writes return PermissionDenied. Clients cannot set observed DNS status.
- Tenant-facing lists and views disclose no foreign allocations, settings, backend errors or cleanup. Provider actions and filters match the granted scope. Backend and credential access requires the infrastructure grant. An unauthorized or ineligible reference cannot produce a publisher or copy a credential. The Opaque type is immutable. Creating or rotating the DNS type requires the infrastructure grant. The scoped hub identity receives the currently bound keys and revision only for its own backend. Foreign backend resolution and generic Secret reads are denied. Tenant and out-of-scope picker requests are denied. Raw values and credential hashes stay out of OSAC status and diagnostics.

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
5. In this API test, supply fixture evidence for the DNS team’s verification through the domain’s existing retirement acknowledgement, using the current domain version and cleanup revision. Retire the domain and its backend in dependency order. TC-D4-04 exercises the independent live DNS verification.

##### Expected Results

- Results include the released allocation and only matching destinations for that tenant, zone and name. Each entry includes allocation ID, domain, publisher, Service identity, reason and observed time. Local submission failure and withdrawal awaiting verification remain distinguishable.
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
| Automatic VM | The readable label equals the short VM name. Its FQDN serves the automatic allocation's IPv4. | Delete the VM. Get for its automatic allocation eventually returns `NotFound` and its authoritative A and TXT disappear. |
| Automatic standalone bare metal | The readable label equals the short bare-metal instance name. Its FQDN serves that instance's automatic allocation IPv4. | Delete the instance. Get for its automatic allocation returns `NotFound` and its authoritative A and TXT disappear. |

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

All six decisions have planned test cases. TC-D1-03 requires two provisioned zones and publishers to verify tenant isolation on disablement. TC-D4-04 requires two independently credentialed publishers in the same zone and view so QE can interrupt only the retiring publisher. TC-D4-08 also requires independently controlled writers and a delayed first provider write during ordinary same-view retirement. TC-D4-10 requires an exact recovery retry after the last grant clears and the Cluster is archived. TC-D3-03 requires two real Route 53 writers, disjoint names, an exact API collision and an ingress overlap, with each contender first. A supported CaaS driver for a shared Infoblox view remains unverified. TC-D3-04 and TC-D4-10 require the proposed installed-controller dispatch suite and real PostgreSQL. TC-D3-04 also requires the candidate enrollment CLI and admin API to record inventory and evidence and exercise the resume decision. TC-D3-05 requires the chart-to-Fulfillment template bounds and concurrent scope changes. TC-D1-04 requires a real Wizard, compatible plugin and both empty and prepared target stores. TC-D4-09 requires the isolated alternate writer, a verified pre-incident marker, a delayed live update and evidence that every outstanding request settled before DNS verification. TC-D5-03 requires evidence of publisher passes over both source states and a working clean control, even when only one foreign TXT remains. These deployed checks are pending. TC-D5-02/03 check the approved 0.6 submission status against both successful DNS publication and provider-side failures. TC-D6-01 requires independent DNS evidence for each allocation mode. Per-record publisher results and runtime drift reporting remain future coverage once a supported release exposes them.

D4's manual Infoblox case measures final ownership after delayed cleanup. In the local BIND9 experiment, the pinned publisher transferred ownership when it reconciled the withdrawal first. With only the replacement visible at its next pass, three reconciliations retained the retired Service in the TXT and the correct IPv4 in the A record. That timing did not meet the handoff criterion. For release sign-off, match both passing BIND9 timings, the TC-D4-02 Infoblox handoff and the TC-D6-02 intended-view results to the candidate digests and site configuration. The earlier local BIND9 results do not establish the complete two-form checks. A stale TXT, missing result or blocked view keeps that production configuration disabled. If none qualify, verify the 0.6 offering stays disabled. Record any separately approved scope change and its qualification evidence. [Publisher update decision](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

### Interface Change Coverage Gaps

All nine proposed interfaces have planned cases. Source selection has local BIND evidence. Existing Infoblox tests used a mock WAPI connector. Neither establishes the full direct-write lifecycle on the deployment. Record the GA build, domain/view, outside-client location, fixture ownership, results and blocked assertions before claiming qualification. OLM ownership, admission and Cluster grant dispatch, finalization and recovery require installed evidence. The proposed Kind dispatch suite has no implementation ticket yet. Record the Wizard/plugin/chart versions and saved release values for TC-D1-04, and the two effective publisher configurations and authoritative samples for TC-D4-09. Both subscription cases share DNS qualification only for equivalent supported builds and effective provider settings. Credential delivery, rotation and restart require the deployed OSAC store, Kubernetes Secret and real publisher rollout. The projected backend controller, bootstrap retry and lifecycle tests remain implementation work.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 42 |
| Critical | 31 |
| High | 11 |
| Medium | 0 |
| Low | 0 |
| Automated | 25 |
| Manual | 17 |
| Requirements with planned test cases | 6 / 6 |
| Interface changes with planned test cases | 9 / 9 |
