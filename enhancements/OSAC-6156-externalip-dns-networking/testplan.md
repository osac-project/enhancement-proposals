# Test plan — Managed DNS names for ExternalIP allocations

## Overview

- **Feature** — [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). Design task [OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159).
- **Total test cases** — 36 primary execution variants across 27 scenario IDs. Fault injections and recovery checkpoints within a variant are listed in its steps. Count each installer setup, Wizard starting state, tenant-isolation layout, live coexistence lifecycle, domain-move variant, allocation mode and BIND9 handoff timing separately. TC-D4-07 has two variants: release ordering and saved-hub claim reuse.
- **Planned coverage** — 6 of 6 [PRD decisions](clarifications.md) and 8 of 8 design interfaces (IC-1–IC-8). The PRD uses D1–D6 as its identifiers. During decomposition, map each implementation story’s acceptance criteria to these existing test cases. Record execution results against the candidate build during implementation and release qualification.
- **Execution status** — Proposed coverage. The initial deployment qualifies **Infoblox as the record store**, using the latest supported GA Red Hat Operator selected for the release. Record the actual Operator and operand versions and image digests used for qualification. No release lab run is claimed here.

### Authoritative publication check

Routine CI and Infoblox qualification both require an independent publication check. From a runner with access to the intended view, poll the authoritative server once the name and expected allocation address are available. Require exactly the allocated IPv4 and the expected publisher owner in every ownership TXT. Record each TXT’s Kubernetes source label. Fresh publication requires the allocation-specific Service in every marker. TC-D4-02 and TC-D6-03 specify the one exception for a known predecessor after a same-publisher handoff. Derive the expected TXT names from the qualified registry configuration independently of the implementation helper and DNS answers. For the evaluated 1.3.12 configuration, query both `external-dns-<readable>` and `external-dns-a-<readable>` under the project label and suffix. Throughout the cases below, “A/TXT” includes the A and all expected TXT records. Run this check even when the customer interfaces continue to show Publication requested.

QE leads Infoblox qualification as a manual release exercise and also queries the permitted outside client's normal resolver. QE may script the checks and attach their output to the qualification report. If the lab or view is unavailable, mark the run blocked. If a reachable authority still has missing, extra, wrong or foreign data at the deadline, fail publication and save the last observed values. A timeout, SERVFAIL or answer from the wrong view cannot establish successful cleanup.

Poll for final outcomes within the suite's configured test deadline. Capture last observations on timeout. A test deadline bounds the run and sets no product SLA. Record the actual identity of the replacement and a separate unrelated control. An identical IPv4 alone cannot distinguish them.

**Evidence for a retained predecessor TXT (TC-D4-02 and TC-D6-03).** Apply this exception separately to each TXT that still names the original Service at the replacement checkpoint. Save its FQDN and original authoritative value. Account for all writes to that marker from the baseline through the replacement-only reconciliation and its authoritative sample. Check that the trace captured the original creation and final withdrawal. Validate the trace on a separate disposable record with a rewrite that leaves the same final TXT value. QE may reuse that validation for the same capture configuration. A gap, an unresolved write, or a batch whose affected records cannot be identified leaves retention unverified. Matching before-and-after answers alone cannot establish retention. A rewrite with the predecessor label fails the case. Inconclusive evidence leaves the run unqualified under the exception. When all markers name the replacement, use the ordinary handoff and final-withdrawal assertions.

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
| TC-D3-04 | Add ExternalIP DNS to a serving CaaS installation | IC-1, IC-8 | critical |
| TC-D3-05 | Reject CaaS suffix overlap on publication domain creation | IC-1, IC-8 | critical |
| TC-D4-01 | Keep a reservation's DNS across detachment and moves | IC-3, IC-4 | critical |
| TC-D4-02 | Converge after outage, re-enable and same-name/IP reuse | IC-2, IC-3, IC-4, IC-5 | critical |
| TC-D4-03 | Move between accessible publication domains | IC-1, IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-04 | Retain old-zone cleanup and reject stranding configuration | IC-1, IC-2, IC-5, IC-6, IC-7 | critical |
| TC-D4-05 | Recover a missing Service and reject stale feedback | IC-4, IC-5 | critical |
| TC-D4-06 | Upgrade with existing reservations and drain before rollback | IC-2, IC-3, IC-4, IC-5 | high |
| TC-D4-07 | Release through the hub finalizer and normal missing-object paths | IC-3, IC-4, IC-5 | critical |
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

| Row and owner | Tier and boundary | Suite and execution from the indicated directory | Real dependencies, doubles and omissions | Execution status / infrastructure tracking |
|---|---|---|---| --- |
| GO · Fulfillment DEV | Unit. Exact name, length boundary, scope and eligibility (TC-D1-02, TC-D2-01/02, IC-3). | Proposed table tests named `TestExternalIPDNS*` in `internal/networking`. From `fulfillment-service/` run `go test ./internal/networking -run '^TestExternalIPDNS' -v` with the workspace Go toolchain. | Pure inputs include ExternalIP name, trusted owner kind, endpoint, scope token and suffix. No database, Kubernetes or provider. DB covers token persistence, retries and competing claims. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| FEEDBACK · operator and Fulfillment DEV | Unit. Current and stale source feedback (TC-D4-05, TC-D5-02, IC-3/4). | In `osac-operator/` run `go test ./internal/controller -run '^TestExternalIPDNS' -v`. In `fulfillment-service/` run `go test ./internal/controllers/externalip -run '^TestExternalIPDNS' -v`. Add named Go tests in these packages and confirm the proposed cases run. | In-memory input and observation structs only. HUB covers actual API-server writes and preconditions. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| DB · Fulfillment DEV | Component integration. Enablement for existing allocations using their stored ExternalIP names (TC-D1-02), backend reference guards, atomic claims, retirement revisions, release history and restart (D2–D4, IC-1–5/8). | Extend `internal/servers` in `fulfillment-service/`. Run `ginkgo run --timeout 10m internal/servers` with a container runtime. | In-process servers and real PostgreSQL testcontainer. Controlled identities and clients. No deployed publisher. | Planned. |
| API · Fulfillment/proto/CLI DEV | Component integration, service-only phase. Authenticated configuration, configuration authorization (TC-D5-01), tenant reads, diagnostics and CLI rendering (D1, D4, D5, IC-1–3/5/6). | Extend `fulfillment-service/it/it_external_ip_test.go` and reuse `it_tenant_lifecycle_test.go` for TC-D5-04. From the OSAC root after dev infra setup run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. The service-only Ginkgo phase uses `--skip 'Networking with operator\|ComputeInstance storage handoff'`. For schema changes also run `make -C proto generate lint`. | Real Fulfillment, PostgreSQL, authentication, Kubernetes and CLI. Seed trusted observations for status reads and history. This phase proves the API and CLI behavior for those inputs. | Planned. |
| API operator · Fulfillment / operator DEV | Component integration, networking-operator phase of the same installer command. Check the disabled-provider boundary (TC-D4-05, IC-4/5). | Extend the existing TC-OP-03 in `fulfillment-service/it/it_networking_operator_test.go`, under `Describe("Networking with operator")` and `--label-filter 'networking-operator'`. | Real OSAC operator reports pool readiness to Fulfillment. Provider networking is disabled. Verify the public ExternalIP create is refused and produces no allocation DNS Service. FEEDBACK-INSTALL and VM cover successful ExternalIP DNS feedback. [Installer phases](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1297-L1305) · [Disabled-provider control](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/it/it_networking_operator_test.go#L326-L362) | Planned. |
| HUB · OSAC operator DEV | Envtest. Backend reconciliation with a stub credential reader, hub ExternalIP DNS conditions, Service reconciliation, generation ordering, UID preconditions, withdrawal acknowledgements and field ownership (D1–D5, IC-3–5). | Extend `osac-operator/internal/controller/suite_test.go` with ExternalIP DNS cases. From `osac-operator/` run `make test`. | Real API server/etcd. Controllers driven in-process. Stub Fulfillment feedback and publisher conditions. No provider apply or runtime Service-account authorization proof. | Planned. |
| KIND · OSAC operator DEV | Component integration. Installed watches, namespace restrictions, garbage collection of owned Services, and source authorization (D3, D4, IC-4). | Extend `osac-operator/test/integration/networking_rbac_test.go` and cleanup coverage. From `osac-operator/` deploy current image, CRDs, roles and chosen admission control to dedicated Kind, then `make integration-tests`. | Real controllers, API server, scoped identities and authorization rules. Use the release's publisher RBAC for access checks. Provider and real publisher omitted. | Planned. |
| VITEST · console DEV | Unit, IC-7. Render the invalid stored name reason (TC-D1-02), tenant settings and Disabled (TC-D1-01), proposed names and conflict reasons (TC-D2-02), role-specific controls (TC-D5-01), submission and health labels (TC-D5-02), and cleanup details (TC-D5-04). | From `osac-ui/` run `pnpm --filter @osac/app-frontend run test` after installing workspace dependencies. Extend `libs/ui-components/src/components/ExternalIp/ExternalIpListPage.test.tsx`; add proposed cases alongside the tenant settings and diagnostics components. | Real React components and field mapping with a mock Connect transport. Supply role and resource fixtures for rendering. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| BROWSER · console QE | E2E, IC-7. Check settings before allocation (TC-D1-01), the pre-save disablement guidance, Cancel and subsequent withdrawal (TC-D1-03), conflict and lifecycle displays (TC-D2-02, TC-D4-01, TC-D4-04), role-scoped access, status and filtering (TC-D5-01–04), and each qualification status (TC-D6-01). | From `osac-ui/` run `pnpm --filter @osac/playwright exec playwright test --project=external-ip`. Extend the existing create, list and isolation specs under `apps/e2e-tests/src/networking/`. Set `OSAC_UI_BASE_URL`, install the browser and supply the case's test identities and pool. | Live browser, SPA, proxy, Keycloak and Fulfillment. Use actual roles and server responses for authorization. For allocation journeys use a networking-enabled deployment; the VM suite owns numeric-IP connectivity and the DNS runner owns authoritative checks. | Planned. |
| BIND · networking DEV | Contract. Source → publisher → authoritative DNS, including replacement ownership (D4, D6, IC-4). | Proposed isolated harness `tests/contract/externalip-dns/`. Proposed repo-root target `make -C tests/contract/externalip-dns test-bind`. Use the [authoritative publication check](#authoritative-publication-check) and the polling rule in TC-D6-03. Requires BIND9, DNS tools, TSIG and allowed AXFR in the test zone. | Real BIND and reconciliation/registry code from the matching operand revision. In-memory Kubernetes source and RFC 2136 provider. No WAPI, shipped Operator deployment, or outside-client network. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| VM · networking QE | E2E. Manual reservations, VM reservations, tenant policy, recovery and moves. Covers D1–D6 through the real interfaces in each case. | Extend the complete ordered `tests/e2e/networking/vmaas/test_vmaas_networking.py` suite. From repo root run `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py`. | Deployed OSAC, Kubernetes, auth, database, VM, real networking manager/AAP and usable IPv4 pool. Use the GA Operator, zone and permitted external client for the [authoritative publication check](#authoritative-publication-check) and outside resolution. No provider mocks. | Planned. |
| BM · networking QE | E2E. Standalone bare-metal automatic ExternalIP and release (TC-D1-02, TC-D2-02, TC-D6-01, IC-3, IC-4). | Extend `tests/e2e/networking/bmaas/test_external_ip_ownership.py`. Its existing test reserves an IP directly. Add a standalone instance with automatic external access and observe the allocation through instance creation and deletion. From repo root run `uv run pytest -n 0 tests/e2e/networking/bmaas/test_external_ip_ownership.py`. | BMaaS/Netris profile, private API and hub access, a free IPv4 /30, and an available bare-metal host. Run real provisioning, AAP, Fulfillment and the configured publisher. For qualification use the [authoritative publication check](#authoritative-publication-check) in the Infoblox lab. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| CAAS · networking QE | E2E. Verify scoped IAM permissions and independent publication and cleanup in the same Route 53 zone (TC-D3-03). | From the authorized QE host, run both [TC-D3-03 manual procedures](#tc-d3-03-verify-both-independent-dns-lifecycles-in-disjoint-route-53-subtrees) with the standard cluster template. Any working directory is suitable because the steps use deployed APIs and DNS. | Real ClusterOrder/AAP and Red Hat publisher, separate IAM identities, actual authoritative DNS and an authorized outside client. An isolated AWS account or delegated test zone, cluster provisioning capacity and the qualified provider pair are required. | Planned. No dedicated fixture issue yet. Networking QE owns the shared Route 53 fixture at decomposition. |
| FEEDBACK-INSTALL · Fulfillment and operator DEV | Contract. Prove Service creation and withdrawal reach Fulfillment through the actual networking-enabled controller (TC-D4-05, IC-3/4/5). | Proposed Kind suite `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=externalip-dns-feedback` from the OSAC root. Extend `osac-operator/test/integration/` with a `dns-feedback` selector and wire it to this target. | Real installed Fulfillment, PostgreSQL, Kubernetes and OSAC reconcilers. Seed address and ready-backend prerequisites only. Observe controller-generated feedback. No DNS provider, AAP or physical provisioning. VM covers a real allocation. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| SAVED-HUB · Fulfillment DEV | Contract. Production Fulfillment archival, hub selection and direct Service lookup govern same-publisher claim acquisition (TC-D4-07, D4, IC-3/4/5). | Proposed serial Ginkgo spec in `fulfillment-service/it/it_external_ip_dns_reuse_test.go`. Proposed repo-root command: `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=externalip-dns-reuse`. Add dispatch for the `externalip-dns-reuse` spec label and the single networking hub and separate API negative control. Reuse the installed feedback environment. | Real Fulfillment service/controller, PostgreSQL, Kubernetes authorization and the registered networking hub API and a separate unregistered test API. Run the real Service projection controller for the replacement. Seed only assigned IPv4s and ready publisher configuration. These inputs bypass Fabric and provider setup while leaving the source lookup, claim, archival and projection paths real. | Proposed, not implemented or run. Fulfillment DEV owns suite wiring, the second API endpoint and scoped fault controls. No dedicated Jira issue yet. Create it at decomposition. |
| DNS · infrastructure / QE | E2E qualification and independent oracle. Two-tenant isolation, private view, authoritative ownership, outside resolution and release (D1, D3–D6, IC-1–5). | Run the VM/BM commands and lab procedures in the case. For the [authoritative publication check](#authoritative-publication-check), run `dig @<authority> <fqdn> A +norecurse` and query each expected TXT name similarly. From the permitted outside client run `dig <fqdn> A`. | Real Infoblox, private-zone DNS, scoped publisher and authorized test access. TC-D1-03 runs with a shared registration and also with separate zones and publishers. TC-D4-08 needs distinct writers with overlapping publication names in one view, separate credentials and the request-delay control described in FORMAT. Keep negative responses, ownership, view controls and client network in the qualification record. No runtime OSAC DNS query. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| UPGRADE · deployment QE | E2E. Existing data, client/server skew and rollback (TC-D4-06, IC-2–5). | Follow TC-D4-06 from the QE host on one disposable 0.6 installation. Use the release-pair steps when testing a supported upgrade. | Real persisted allocations, migrations, hub controllers, publisher and DNS. QE records the versions and digests under test. The lab is required for every run and baseline artifacts are required for a release-pair run. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| HELM · installer DEV | Contract. Render subscription and bootstrap inputs and check projection of the existing CaaS base-domain settings to Fulfillment (TC-D1-01, TC-D3-05, IC-1/8). | From `osac-installer/` run `make helm-validate`. Extend the existing networking render fixture, `scripts/test-networking-values.py`, reached through `make helm-networking-test`. Extend it to render `charts/osac-deps` for the enabled and shared subscription setups, and `charts/osac` for seed and suffix inputs. | Real Helm, candidate chart templates, schema and fixture values. Offline, with no cluster, OLM, hook execution, OSAC API or DNS provider. The DNS assertions are proposed. [Render target](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L1567-L1589) | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| INSTALL · installer DEV | Component integration. Verify subscription ownership, bootstrap, create-time suffix validation through the installed API and resolver authorization on a disposable OpenShift hub (TC-D1-01, TC-D3-04/05, TC-D5-01, IC-1/8). | From `osac-installer/` follow the [OpenShift installer lifecycle](#openshift-installer-lifecycle) for each subscription setup. The default fixture uses the `vmaas-ci` profile, namespace `osac` and the candidate charts and images. Run the proposed host-side `make bootstrap-externalip-dns` from `osac-installer/` in TC-D1-01 step 6 with an authenticated OSAC client, exercising protected credential files and an existing credential ID as separate inputs. | Real Helm releases, OpenShift/OLM, installed OSAC and Red Hat controllers, OSAC API, credential store and admission. Use the deployed backend identity for resolver checks. TC-D3-04 controls provider outcomes and a sibling authority’s DNS responses in the fixture while exercising the installed admin API, Helm release and running writers. CAAS, ROTATE and DNS verify actual provider writes. Candidate lifecycle runs are pending. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| WIZARD · Enclave QE with installer DEV | E2E. Installed plugin schema → live Wizard → installer Helm values and bootstrap (TC-D1-04, IC-1/8). | Follow TC-D1-04 from a QE browser on a disposable Enclave installation with the candidate OSAC plugin, Wizard and installer chart. Exercise an empty installation and a staged first bootstrap against prepared stores. The procedure may run from any directory. | Real plugin, UI, Helm release, OSAC API, credential store, hub input Secret and installed publisher rollout. This case verifies delivery and readiness. ROTATE checks authoritative writes. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| FORMAT · deployment QE with DNS team | E2E recovery drill on a disposable OpenShift hub (TC-D1-01, TC-D4-09, IC-1–5). | Follow TC-D4-09 from an authorized QE host, in any directory. Requires a test-only Infoblox zone/view, independent reader and a lab control that can hold a real outbound DNS update from the test writer after source selection. Capture request progress without recording credentials. The DNS team needs evidence of terminal provider outcomes. | Real OSAC, Service, Infoblox and operand. A one-pass operand Job injects the alternate naming convention. The installed Operator and OSAC keep their production configuration. TC-D1-01 separately exercises a compatible OLM upgrade and recovery from an incomplete rollout. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |
| ROTATE · deployment QE | E2E from OSAC credential rotation through the running publisher to authoritative DNS (TC-D1-01, IC-1, IC-4). | From the authorized QE host, use the VM and DNS procedures in TC-D1-01 step 7 on the same disposable OpenShift deployment. The OSAC, OpenShift and DNS client commands can run from any directory. | Real Vault-compatible store, authenticated OSAC API, projected Secrets, Red Hat publisher and scoped and overbroad fixture principals, disjoint disposable DNS scopes and an independent DNS reader. Record the applied revision and the write and withdrawal in the intended view. The same installation supplies evidence for INSTALL and ROTATE. | Planned. No dedicated Jira issue yet. Row owner to track at decomposition. |

For proposed fixtures, the named row owner owns implementation and ticket creation at decomposition. Candidate execution is pending. The saved-hub variant reuses the [serial controller restart procedure](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/it/it_controller_recovery_test.go) and [hub Secret registration pattern](https://github.com/osac-project/osac/blob/094210ffd93d0b799a997760708a4272c3391e82/fulfillment-service/it/it_hub_kubeconfig_secret_test.go). Supply working kubeconfigs in place of the registration test’s placeholder.

The [testing policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md) defines these tiers. At decomposition, link implementation tasks for the proposed installed-feedback and BIND9 suites (Fulfillment/operator and networking DEV), disposable OpenShift lifecycle fixture (installer DEV), live Route 53 fixture (networking QE with CaaS maintainers), and private Infoblox lab (infrastructure/QE). Enclave QE supplies the matching plugin build. Deployment QE owns the alternate-prefix drill. These fixtures, selectors and candidate DNS results remain pending. [Design handoff](https://redhat.atlassian.net/browse/OSAC-6159)

### OpenShift installer lifecycle

Installer DEV runs this proposed fixture on two independent disposable OpenShift hubs. Use a fresh hub for the installer-owned subscription and a hub with an existing platform-owned subscription for the shared case. Point `KUBECONFIG` at the hub under test. Use `PLATFORM=openshift PROFILE=vmaas-ci NS=osac` for the two publisher setups. For the CaaS-only control in TC-D3-05, use `PROFILE=caas-ci` with the CaaS fixture values and prerequisites for both install and upgrade. Prepare the profile’s AAP license, accessible candidate images, the two-version OLM test catalog, a working OSAC credential store and the identities required by the case. Keep the unrelated publisher and its Secret in their normal locations outside the OSAC release namespace. [Installer prerequisites and inputs](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/README.md#L151-L195)

1. **Install.** From `osac-installer/`, set `DNS_INFRA_VALUES` and `DNS_INSTANCE_VALUES` to the absolute paths of the fixture’s infrastructure and platform values files. The first selects the subscription setup and channel. The second supplies the OSAC DNS settings, candidate images and any seed references from TC-D1-01. Use references for credentials. Run the two commands below in order. On the fresh hub, a second admin session observes and approves the manual InstallPlan at the checkpoint in TC-D1-01. On the shared hub, record the existing subscription UID and approval policy, OperatorGroup UID, publisher UID and Secret UID before installation.

   ```sh
   make install-infra PLATFORM=openshift PROFILE=vmaas-ci NS=osac INFRA_VALUES_EXTRA="-f $DNS_INFRA_VALUES"
   make install-osac PLATFORM=openshift PROFILE=vmaas-ci NS=osac INSTANCE_VALUES_EXTRA="-f $DNS_INSTANCE_VALUES"
   ```

2. **Upgrade.** Record the Helm revisions, backend IDs and UIDs of the projected publisher and Secret. Save the subscription, OperatorGroup and unrelated control UIDs for the fresh setup too. Retain the platform values used for install. Apply the API edit and seed retry in TC-D1-01, then rerun the platform command against the same release with the original seed values. For TC-D3-05, repeat with the specified subtree changes. Inspect the installed Helm values and effective writer settings after each attempt. After the permitted configuration change and server rollout, exercise the direct domain Create in TC-D3-05 and verify the retired seed stays absent. For subscription changes, rerun the infrastructure command with that variant’s values and exercise manual or platform-owned upgrade approval as specified in TC-D1-01. [Helm upgrade targets](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L634-L639) · [Platform release](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L974-L989)
3. **Uninstall.** Drain and retire OSAC’s test domains and backends through the API. Keep the unrelated publisher as a live control. Run `make uninstall-osac PLATFORM=openshift PROFILE=vmaas-ci NS=osac`, then exercise the dependency removal with `make uninstall-infra PLATFORM=openshift PROFILE=vmaas-ci NS=osac` on the disposable hub. Verify that the OSAC publisher and projected Secret are gone. While the unrelated publisher depends on the Operator, its subscription, OperatorGroup, publisher and Secret must survive with their saved UIDs, and its control record must still reconcile. Record any guarded refusal. On the fresh hub, release the test consumer and retry removal of installer-owned dependencies. On the shared hub, also verify the original approval policy. Capture release revisions, object UIDs and outcomes for each variant. [Infrastructure uninstall](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/Makefile#L695-L713)

## Test fixtures and API reads

Use two test tenants, A and B, and save their assigned IDs. Use project path `engineering.dev` in both tenants and `finance.dev` as A's sibling project. Use `build-07` for the same-name cases. In an isolated fixture use zone `dns.example.test`, suffixes `a.dns.example.test` and `b.dns.example.test`, authority/view ID `fixture-default` and an OSAC backend named `dns-ci`. Save its ID and derived publisher name. In a deployed lab substitute the delegated zone, registered view ID, configured publisher and pool address. Capture fresh IDs in each run. For cases that seed DNS before requesting a name, read the persisted scope label from a differently named reservation in the same tenant and project. For cases that require an assignable domain, explicitly open the isolated test registration as Cloud Infrastructure Admin. A new registration with `closed` omitted starts closed.

Examples use public `osac.public.v1` names. Read tenant DNS fields through the authorized own-tenant read. Where a Tenant Admin lacks `Tenants/Get`, verify the scoped `Tenants/List` projection including default and empty-tenant cases. The backend, domain, Tenant DNS fields, ExternalIP DNS fields and privileged history filters are proposed. [API design](design.md)

| Read | Input and assertion |
|---|---|
| Allocation | Call `ExternalIPs/Get` with `{"id":"<allocation-id>"}`. Match `object.id` and save `object.status.address` (for example, `192.0.2.43` in an isolated fixture). Check `object.status.fqdn` and the status/reason of `DNS_REQUESTED` in `object.status.conditions`. Check the allocation lifecycle independently. For tenant lists, call `ExternalIPs/List` with that identity and compare IDs in `items` across all pages. |
| Tenant setting | Read the assigned tenant as its authorized provider administrator or via the Tenant Admin’s scoped read. Compare enablement, selected registration and assigned suffix. For a blocked update, inspect its tenant-safe reason and the conditions on affected live allocations. |
| Infrastructure diagnostics | As infrastructure admin, page through outstanding attempts including archives. Locate each by its tenant, zone and FQDN and retrieve the allocation by saved ID. Compare destination, source, publisher, outcome and timestamp. For retirement, account for every outstanding attempt on that registration and reread its cleanup revision. Tenant reads cannot enumerate archive entries. |

For authoritative cleanup, query the saved A name and each saved ownership TXT name separately with recursion disabled. Each must return an authoritative NXDOMAIN or authoritative NOERROR with no record of the requested type. Capture the server and the last answers. If a required lab vantage point is unavailable, report that assertion as blocked. Incorrect data from a reachable, verified view at the test deadline fails the assertion. For a name legitimately reused by a successor, check the successor’s exact values and absence of retired ownership at that name. Every former record without a successor must pass the negative check.

## Test Cases

### D1 — Tenant enablement and eligible allocations

#### TC-D1-01: Enable publication for one tenant

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-6, IC-7, IC-8 | high | automated |

**Execution:** HELM, INSTALL, FORMAT, HUB, API, VITEST, BROWSER, VM, ROTATE, DNS. **Preconditions:** Two tenants share an offering. Both start without allocations. Use separate Cloud Infrastructure Admin and Cloud Provider Admin sessions and two permitted test suffixes, one for tenant A and one that will stay unused. For the VM and browser steps, enable provider networking and prepare a routable pool and a tenant B guest with SSH access. Tenant B's DNS naming stays disabled. Use a disposable OpenShift hub and a test catalog with an initial bundle and an available upgrade for approval, upgrade and uninstall checks. Record the minimum and release line under test, actual Operator and operand versions and digests, and subscription owner. In the separate shared-subscription fixture use Automatic approval and a disposable catalog with a compatible update that rolls out a new operand image. Prepare a controlled delay that leaves the old writer’s effective configuration unverified while the new writer becomes ready. This catalog exercises upgrade behavior. Only a supported candidate passing the release suite provides production evidence.

##### Steps

1. As Cloud Infrastructure Admin create a system-scoped `DNS_PUBLISHER_CREDENTIAL`. Create DNSBackend `dns-ci` with that reference, provider configuration, hosted fixture zone, explicit provider zone ID and authority/view ID. Record its ID, observed revision and dedicated publisher name. Read its system identity, spec and status from the generated API. After the test backend becomes available, on the hub compare the projected backend ID/UID with the identifiers on the dedicated publisher and Secret. Check that none carries a tenant owner.
   - **Zone validation (API).** Try an empty list, a blank ID, a duplicate entry, ten unrelated hosted zones and eleven. Try creating an Infoblox backend with both `example.test` and delegated `apps.example.test`. Try adding each to a backend that already has the other. Use separate parent and child backends with distinct publisher labels as a positive control.
   - **Stage the suffix.** After the backend is available call `DNSPublicationDomains/Create` with `{"object":{"metadata":{"name":"domain-a"},"spec":{"backend_id":"<saved-backend-id>","zone":"dns.example.test","suffix":"a.dns.example.test"}}}`. Create `domain-b` for `b.dns.example.test` in the same zone with explicit `closed=true`. Get and List both IDs as infrastructure admin and check their effective `spec.closed`. Change a metadata label by maskless gRPC Update with `closed` omitted. Retry with an explicit mask selecting `spec.closed` and no value. Before qualification try picking the staged suffix and assigning its known ID as provider admin. Leave it closed on a failed or blocked check. Keep it closed after a successful site write and withdrawal while the candidate’s required view or handoff evidence is pending. After the site and applicable candidate checks pass, set `spec.closed=false` by masked Update for both test registrations. Apply a metadata-only Update to each and read both back. In a separate isolated fixture, check Create with explicit `closed=false`. Use controlled evidence in the API fixture and the live Infoblox procedure in TC-D6-02.
   - **Discover the choices.** In a fresh provider-admin session with no supplied IDs or infrastructure inventory grant, list assignable domains for unassigned tenant A. Exercise the create-tenant picker separately with an identity authorized to create the tenant. Page the choices in the API and check the CLI and console. Save the unused choice. As infrastructure admin close that registration. Try assigning its cached ID in the provider-admin session, then delete it as infrastructure admin and repeat Get and List.
2. Before either tenant has an allocation or assigned domain, read A's settings as its Tenant Admin through the API, CLI and console. As Cloud Provider Admin, select `a.dns.example.test` from A’s refreshed choices and set `spec.dns.external_ip.dns_publication_domain_id` to the ID returned by that session with `spec.dns.external_ip.enabled=false`. Repeat all three reads as A's Tenant Admin. Enable A with a gRPC update masked to `spec.dns.external_ip.enabled` only. Include the deleted domain ID in the submitted object, outside the mask. Repeat all three reads and read B with B's credentials.
   In the API suite, send a maskless gRPC update containing only an explicit false for `spec.dns.external_ip.enabled`. Read A again. Once any required current hub withdrawals are acknowledged, clear the assignment with only the domain ID in the mask and its value unset. Read A, refresh the provider-admin picker, then reassign the surviving domain. In an isolated fixture with all registrations closed, open the unassigned tenant’s picker. In a separate fixture offer two open registrations with the same suffix and verify the admin can distinguish and select each by ID.
3. Try the same enablement for B with a well-formed domain ID absent from inventory. In the API fixture create a suffix with 55 `a` characters, 55 `b` characters and 54 `c` characters in three labels followed by `.dns.example.test`. Repeat with one more `c`. Use a 48-character ExternalIP name and five-character project token when validating the maximum ownership TXT wire name.
4. On the VM deployment reserve an IPv4 for B, attach it to the test guest and run the suite's external SSH check against the numeric `object.status.address` from `ExternalIPs/Get`. Read that reservation in the deployed console. In Vitest render the same Disabled response from a fixture.
5. In API, exercise Tenant create and enable with missing, stale, unavailable and current backend feedback, plus an overlapping publisher. Compare identity, generation and current credential revision at admission. In HUB, exercise the concrete Red Hat objects. Advance the ExternalDNS generation while `DeploymentAvailable=True` and the old selector is running. Repeat with stale Deployment status, zero replicas, an old Pod still running, a publisher UID change during the read and a missing Operator. Check the resulting backend feedback. On disposable OpenShift, expand a test backend’s zones through OSAC, delay readiness of replacement Pods and attempt enablement during and after rollout. Interrupt the publisher and recover without toggling the tenant. In HUB change only the Operator build, then only the bundled operand build, using compatible fixture metadata and new digests. With each rollout complete, request a source. Then exercise a below-minimum CSV, a newer CSV with a substituted or known-incompatible operand, an unserved API version, a missing required field, unrecognized TXT settings, and a mixed rollout with the old selector on one replica. During each hold, try a fresh submission, repair of a missing source and retargeting an existing source. Restart reconciliation, retry, then restore compatible inputs and check all three operations. Step 8 exercises an unverifiable credential rollout. When qualifying a supported Operator signal for seamless upgrades, use the installed test below. During an actual rollout with old and new writers able to publish, verify the signal covers both for the current configuration, then submit a fresh reservation and observe its Service before rollout completion. In HUB, replay the signal with a stale generation or a writer whose configuration it does not cover.
6. Installer DEV exercises both subscription setups below on disposable OpenShift. For the clean installation leave both DNS seed lists empty. Verify installation completes with no backends or domains. Run the post-install target from a deployment runner with Cloud Infrastructure Admin authorization and OSAC API access only.
   - **Runner with credential files.** Supply the disposable provider credential files and backend/domain settings. Interrupt after credential creation, resume with the saved ID, then interrupt after backend creation and resume again. Record the resulting IDs, system Secret type and revision. Exercise the credential-delivery check below before testing rotation. Rotate through the API, rerun with the saved IDs and verify the API edit and revision survive. Try a colliding name whose ownership is unknown after a lost reply and verify the runner reports the ambiguity without adopting or updating the object. Check Helm values and logs for fixture-secret leakage without printing values. Repeat with a tenant-only identity and verify it cannot create system objects.
   - **Runner with an existing credential.** Independently create a system-scoped `DNS_PUBLISHER_CREDENTIAL` through the API. Record its ID, data revision and the set of fixture credential IDs. Start a fresh runner invocation with that ID, fresh backend and domain names, no saved run state and no credential files. Read back the backend binding and compare the credential IDs and revision with the values recorded before the run. Exercise the same credential-delivery check.
   - **Helm seed.** On a separate staged first install, supply an existing protected reference in the target Fulfillment store. Try an unknown reference first, then retry with the correct reference and omit `closed`. Interrupt the seed after backend creation and retry. Let installation finish before running the credential-delivery check. Then edit the backend, retire an unused seeded domain through OSAC and upgrade with the original seed. TC-D1-04 exercises both starting states in the real Wizard.
   - **Credential delivery for each setup.** Check the bound ID, then use the assigned controller to resolve the current typed credential. Compare the applied revision with the store revision and observe the running publisher become ready. The registration stays closed and the picker excludes it throughout.
7. Deployment QE adds a zone and a second independently credentialed backend. Publish a control on each. Keep zone and suffix fixed. Before updating the OSAC reference, have the DNS team test an overbroad candidate identity on disposable records. A successful sibling write fails site isolation, so the admin does not deploy that identity. Repeat with a restricted credential that can mutate its own records and receives denial in its sibling. Exercise both an in-place Secrets API update and a backend reference change. Check enablement during rollout. When every effective writer uses the current credential, publish and withdraw a fresh reservation in the intended view. Observe the independently credentialed backend throughout.
   - On the same hub, bind an additional backend to the first backend’s credential ID within the same permitted write scope. Keep its registration closed. Rotate that credential once through the Secrets API. Compare each bound backend’s applied revision with the new store revision and check the effective credential on every active publisher replica using the design’s rollout check. Both publishers must become ready on the new revision. The independently credentialed backend must keep its original revision and continue serving. Retain the unbound caller’s denial check in TC-D5-01.
   - Delete the first backend’s projected input Secret using the authorized fixture. Exercise recovery with the original store value and after rotating it to a new scoped value. Observe the new Secret UID, applied revision and running publisher without exposing secret data.
   - Interrupt store access during recovery. Attempt a new publication while the old Pod is healthy. Check backend unavailability, absence of the new source, continued IPv4 usability and preservation of existing sources. Disable the control tenant and observe local withdrawal. Restore access and verify automatic projection of the currently bound revision, readiness and end-to-end publication and withdrawal after re-enabling.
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
- Compatible updates in HUB admit new sources with different Operator or operand digests. Each incompatible or unverifiable fixture reports the failed prerequisite or capability and holds creates, repairs and retargets across restart. In the installed OLM case, the first tenant keeps its enabled setting, existing Service UID and target, and submitted status. Its new reservation gets an IPv4 and BackendUnavailable with no Service while any writer’s effective settings remain unverified. Explicit release runs the existing finalizer. Disabling a live allocation reports withdrawal. Both retain unresolved cleanup history. When the new rollout passes, the waiting source appears on its own, its authoritative address and ownership match, and fresh enablement succeeds. Infrastructure diagnostics identify the observed builds and the hold reason. For the seamless-upgrade check, the backend stays Available and the fresh Service is submitted during the rollout. Verify its A and all expected ownership TXT at the authority. A stale or incomplete signal holds new submissions. If the candidate exposes no qualified signal with that coverage, use the completed-rollout check exercised above.
- In the naming-change rehearsal the candidate writes no records before promotion. After withdrawal the affected tenants have zero active sources and claims, including for the reservation created during the drain. After re-enable, each eligible allocation has one FQDN claim, its attempt lists the active qualified configuration’s expected TXT names, and authoritative answers match its IPv4 and current ownership. Obsolete markers are absent and the unrelated publisher retains its records. The fixture exercises the drain procedure. Production promotion requires a supported and qualified candidate.
- The file-based bootstrap creates one typed credential. The existing-ID path preserves the credential and its revision. Retrying a partial seed preserves object identity and API edits. An unknown ID fails safely. Both runner variants and the seed produce one backend, one closed registration and a ready publisher once it uses the current credential. On rotation, stale feedback or an old Pod cannot advance the applied revision. A store or rollout failure holds new publication and allows local withdrawal. Recovery uses the current bound value. A second backend continues serving. Upgrade preserves the API edit, retired seed and unrelated resources. Subscription ownership and approval policy survive OSAC installation and removal.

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

**Execution:** WIZARD. **Preconditions:** Enclave QE records the installed Wizard and OSAC plugin build IDs and installer chart version. The Enclave plugin owner confirms that this build consumes the candidate chart schema containing `externalDNS.enabled`, `externalDNS.channel`, `networking.dns.backends`, `networking.dns.domains`. An older schema or a missing compatible build blocks this run. Use two disposable installations, an offered channel and a test zone. Start the first with empty stores. For the second, use a prepared test Fulfillment database and its matching secret store. Create the typed credential through the target OSAC Secrets API in preparation, save its returned ID, and retain both stores for the first Helm release being tested. That release must have no completed seed. Protect all credential material throughout.

##### Steps

1. Open the OSAC configuration in the installed Wizard as infrastructure admin. Check the default subscription setting. Enable it and choose the test channel. Run each starting state below and save the resulting settings. For a seeded registration, first omit the required zone and attempt submission.
2. Apply the valid settings through the Wizard. Compare its saved choices with the user-supplied Helm release values. Check the installed Subscription channel. Read the backend and domain lists as infrastructure admin before and after the action specified for that row.

| Variation | Installer inputs and action |
|---|---|
| Empty installation | Omit both optional seed lists. After the Wizard finishes, verify both resource lists are empty. From the authorized deployment runner use the post-install API bootstrap from TC-D1-01 step 6. Check the returned OSAC credential ID, backend and closed registration. The Wizard receives no provider keys. |
| Staged first install | Use the existing OSAC credential ID in a backend seed. Correct the missing zone, supply the suffix and omit `closed`. Finish the Wizard against the prepared stores. Read the backend binding, compare its applied revision with the current typed Secret, observe effective publisher readiness and read the domain again. |

##### Expected Results

- The Wizard defaults the subscription to disabled, exposes the subscription inputs and optional seed lists, and identifies a missing registration zone before changing the installation.
- Both installations use the selected channel. An empty installation starts without DNS objects. The seed binds the existing credential ID and the later bootstrap uses its returned ID. In each setup the assigned hub receives the bound credential, the publisher can become ready and the registration remains closed. Saved Wizard and Helm values and captured evidence contain references only.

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
2. **ExternalIP introduction and release with live cluster.** Start with CaaS alone. Provision a Cluster through its usual path and save its authoritative API, internal API and literal `*.apps` RRsets plus a fresh ingress lookup. Keep the first ExternalIP registration closed while the DNS team verifies the boundaries. After recording the provider results, open it and enable ExternalIP naming for the tenant. Create and release a reservation, checking its A, both ownership TXT, IPv4 and Service identity. Repeat the CaaS checks before opening and through onboarding, publication and withdrawal. Keep the existing cluster, its DNS settings and credentials in use.
3. **Cluster deletion with live ExternalIP.** Start with naming enabled and the reservation published. Create and delete a disposable cluster using its normal API and AAP lifecycle. Wait for deletion and authoritative cluster cleanup. Check the reservation’s Service UID and owned RRsets before, during and after. Release the fixture reservation at the end.

##### Expected Results

- Each identity can mutate its own records and the provider denies cross-scope writes. Both deletion orders remove only the departing consumer’s records. Capture AAP outcomes and authoritative answers from both subtrees. An unavailable provider pair blocks this qualification. Route 53 evidence applies only to the tested configuration.

#### TC-D3-04: Add ExternalIP DNS to a serving CaaS installation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | critical | automated |

**Execution:** INSTALL. **Preconditions:** Use the [installed OpenShift lifecycle](#openshift-installer-lifecycle) with `PROFILE=caas-ci NS=osac`, a serving CaaS Cluster, its effective driver/zone and active base domains, and a control on an unrelated authority. Use disposable provider fixtures for installer assertions. TC-D3-03 exercises actual Route 53 write permissions and both deletion orders.

##### Steps

1. Record the serving Cluster’s API, internal API and wildcard ingress answers, effective DNS settings and unrelated control. Install the optional ExternalIP publisher, bind its scoped credential and register the sibling suffix closed.
2. Keep ExternalIP publication unavailable during setup. Read the existing cluster endpoints and control again. After the DNS team verifies effective provider boundaries, open the registration and publish and release a test allocation. Repeat the reads throughout.
3. Follow ordinary CaaS deletion while the ExternalIP registration is closed. Observe the existing AAP cleanup and Cluster deletion path. In the paired live-provider case retain the active ExternalIP control during cluster deletion.

##### Expected Results

- Cluster provisioning, endpoint reads and deletion continue through the existing driver and AAP path. Adding or closing the ExternalIP registration changes neither CaaS settings nor its credentials. The unrelated authority continues serving.

#### TC-D3-05: Reject CaaS suffix overlap on publication domain creation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-8 | critical | automated |

**Execution:** HELM, INSTALL. **Preconditions:** Use a disposable installation with CaaS base `clusters.example.test`, a second allowed base `platform.example.test` and hosted zone `example.test`. Use a Cloud Infrastructure Admin client and a compatible ExternalIP backend for that zone. TC-D3-03 separately verifies real provider permissions and both writers’ DNS lifecycles.

##### Steps

1. In HELM, render the CaaS and Fulfillment workloads from the same values. Verify the server receives only the read-only domain inputs for this check, including the effective HostedCluster base and all entries in the supported list. In INSTALL, seed an overlapping closed registration via the ordinary bootstrap Create. Observe the rejection, then retry bootstrap with a disjoint seed suffix.
2. After installation, with no installer invocation, call `DNSPublicationDomains/Create` directly for `clusters.example.test`, its parent `example.test`, a child `apps.clusters.example.test` and the second configured base. Include case and trailing-dot normalization on the configured input, and an explicitly closed request. List registrations before and after each rejection. As positive controls, create the siblings `access.example.test` and `otherclusters.example.test` in the same hosted zone.
3. On the disposable fixture, have the admins check existing registrations before adding a disjoint allowed CaaS base. Apply the normal configuration rollout and repeat the direct Create against that new base. Confirm the earlier sibling registrations and serving DNS controls are unchanged. Also exercise a CaaS-only install/upgrade with `PROFILE=caas-ci NS=osac` and an ExternalIP-only Create with no configured CaaS bases.

##### Expected Results

- The overlapping seed and each equal, ancestor or descendant day-two request return `FailedPrecondition`, identify the conflicting CaaS base and leave no registration behind. Both siblings succeed. After rollout the API rejects the newly configured base. A CaaS-only site needs no ExternalIP backend. An ExternalIP-only site can register its suffix without CaaS. Provider permissions and any template overrides remain part of the administrators’ separate site verification.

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

**Execution:** VM, DNS. **Preconditions:** Networking QE uses an isolated Infoblox zone with one reusable IPv4, an independent reader in the intended view and control over only the publisher’s provider connection. Keep the publisher Pods running with access to the Kubernetes API. Capture time-correlated hub and publisher observations for the reconciliation passes.

To evaluate a stale label, collect the grid’s record-level WAPI audit for the isolated view or a sanitized lab trace on its only writer’s WAPI path. Start before original publication and continue through final withdrawal. Use a source that identifies the TXT name or resolvable object reference, the mutation and its outcome, including subrequests in a batch. Verify this visibility on the deployed NIOS version early in implementation. The evaluated operand implements TXT updates as delete by object reference followed by create. On the disposable control, verify the capture identifies both successful operations and maps the deleted object back to its TXT name and view. This check applies only when qualification relies on retained predecessor attribution. [Evaluated Infoblox writer](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/provider/infoblox/infoblox.go#L474-L485) · [NIOS audit settings](https://infoblox-docs.atlassian.net/wiki/spaces/nios90/pages/1393852570/Specifying%2Bthe%2BAudit%2BLog%2BType)

Save the original allocation and Service identities, its authoritative A and all ownership TXT, an uncontested survivor’s FQDN and address, and unrelated tenant and foreign-owner controls. Include a second published reservation with a distinct name to release without replacement.

##### Steps

1. Block the publisher’s access to Infoblox while leaving the QE reader connected. Disable naming and release both reservations marked for release. After the first release completes, reserve its name and exact IPv4 for a new allocation. Create another eligible allocation with a different name while naming is off.
2. After Fulfillment records the matching hub withdrawals, re-enable the same suffix and restart the OSAC controller. Keep provider access blocked. Read the selected Services on the hub. Verify the retired Service is absent and only the replacement requests the reused FQDN. Record the replacement Service’s namespace, name and UID. Verify its hostname and target annotations match the original FQDN and IPv4. Independently query the intended authority. Require the original A and every expected TXT identifying the retired Service at this checkpoint.
3. Wait for any in-flight blocked pass to end before restoring provider access. Keep the selected sources stable. Save the timestamped selected-Service snapshot, the end of the blocked pass, the time access returned and the next pass from the publisher log or lab trace. Establish that the first successful pass for the reused FQDN saw only the annotated replacement and that no withdrawal-only pass succeeded first. If the lab cannot establish the order, record this timing as unverified and repeat before qualification.
4. Poll the intended authority for the replacement, survivor, new allocation and retired distinct name. Record the exact A, publisher owner and source label of each expected TXT, and any temporary loss of the reused name. Compare the unrelated and foreign-owner controls to their baselines.
5. Once the replacement checkpoint is recorded, release only the replacement. Leave its DNS records untouched, including any TXT naming the predecessor. Observe a successful pass after the replacement source disappears, then poll for authoritative absence of its A and every expected TXT. Sample the survivor and controls again.

##### Expected Results

- While the replacement is live, require exactly its IPv4, the expected publisher in both TXT forms and evidence from steps 2–3 tying the writer’s pass to the replacement. Apply the [retained-TXT evidence rule](#authoritative-publication-check) to the audit or lab trace for each marker that still names the retired Service. Accept the limitation only if final withdrawal removes all three RRsets by the deadline and the controls are preserved. A missing marker, missing or unrelated source label, foreign owner or inconclusive evidence blocks qualification.
- At convergence the survivor has its original FQDN and address, and the allocation created while disabled has its own FQDN and address. Each TXT identifies its current Service. The distinct name released without replacement passes the authoritative cleanup check. Both controls match their saved values at every sample.

#### TC-D4-03: Move between accessible publication domains

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2, IC-3, IC-4, IC-5 | high | automated |

**Execution:** HUB, API, VM, DNS. **Preconditions:** Both domains are reachable. Use an attached allocation and controls in both domains. For the deterministic race, use the Envtest client to hold a create or repair at the API boundary. Use trusted feedback fixtures in the API suite. Run the actual move and DNS checks on the VM deployment.

##### Steps

1. Try to change the domain while enabled. As Cloud Provider Admin, disable A with a settings-only update. In HUB, hold an old Service create before it reaches the API, then repeat with a patch paused after reading the old UID and resource version. In API, try a domain change, clearing the selection and re-enabling with no acknowledgement while the Service list is empty. Deliver a withdrawal acknowledgement for an earlier revision and one for a replaced hub UID. Retry each operation.
2. Resume the old write on each side of the current withdrawal acknowledgement, including across a controller restart. Read the Service and its annotations directly. In VM, hold old Service deletion, disable naming and retry a switch twice. Release the hold without another tenant call. Wait for feedback on the current hub UID, generation and withdrawal revision. Select the new domain and re-enable. Compare the allocation and attachment IDs and check both authorities and the permitted client. With the destination backend already Available, hold the former backend unavailable and verify its Service can still be withdrawn. Attempt a switch before its matching acknowledgement arrives. As the provider admin, read the saved assignment and the reason returned by each blocked move. After local withdrawal, verify that the saved selection reflects the successful update while old DNS remains unverified.
3. In the API and HUB portions of each move, exercise disable with the former registration closed for loss of qualification and with the publisher unavailable. Withhold hub feedback. Read A’s saved disabled setting and domain. Inspect the allocation condition and the update’s precondition reason for the pending withdrawal. A move, clear and re-enable still wait for the current acknowledgement. Restore hub feedback independently of publisher readiness and confirm local withdrawal. Tenant B on the same registration retains its sources and allocation throughout.

##### Expected Results

- Every premature move returns a tenant-safe reason and preserves the selection. A stale create or patch cannot publish or remove a successor. The disjoint move and re-enable succeed after local withdrawal. The provider sees the saved selection without a retry prompt. Unverified former attempts remain visible to infrastructure staff while the shared registration serves B. The new name resolves to the original IPv4 and the old owned records eventually disappear. TC-D4-08 covers writer retirement for overlapping names.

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

1. As the Cloud Provider Admin, disable naming, wait for the hub withdrawal acknowledgements, select the destination and re-enable naming. Release one allocation with its tenant credentials. As the Cloud Infrastructure Admin, page through outstanding live and archived attempts and identify the former registration by ID. Check that the allocation ID, publication revision, name, zone and publisher identify each outstanding entry in the CLI and console.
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
4. In the DB fixture, commit a `web` intent for the evaluated Infoblox configuration with hub projection paused. Read the single FQDN claim and its attempt before any Service write. Expect both `external-dns-web` and `external-dns-a-web` under the same project and suffix on that attempt. Restart and check the saved names. Hold first feedback after the hostname and target reach the Service. Release the reservation immediately, restart the controller, and finish local withdrawal before delivering that first observation. Repeat with a lost response to the annotation patch. Inspect the archived former destination by domain ID. Release the never-winning contender as a control. In the disposable VM deployment, start with a detached reservation, interrupt the feedback path before enabling naming, and release after observing the annotated Service directly. Keep feedback interrupted and observe normal release and archival. Restore feedback and replay the delayed event. In HUB, restart while the parent is terminating. Inspect owned-Service removal, the first Fabric invocation and final hub deletion in order.
5. In API operator, verify a pool reaches Ready through actual operator feedback. Public ExternalIP creation returns `FailedPrecondition` and creates no DNS Service. In the networking-enabled FEEDBACK-INSTALL fixture, seed the IPv4 and qualified backend prerequisites, then let the real OSAC controllers generate all DNS feedback. Compare the created Service UID and DNS revision to Fulfillment history and read the matching FQDN and `True/Requested` through the public API. Disable naming, wait for Service deletion and the matching hub withdrawal, then verify the public read omits the FQDN and reports `False/Disabled`. The VM run exercises the same path with real address allocation.

##### Expected Results

- Exactly one correct source exists for a live claimant; after intentional withdrawal there is none. Trusted tenant/owner, FQDN and IPv4 match the allocation. Old events cannot delete a replacement Service or change DNS, allocation or attachment status.
- Before the annotation patch the reservation is Pending and the empty Service requests no DNS record. The attempted destination survives release, with allocation ID, publication revision, FQDN, IPv4, domain, publisher, the original expected TXT names and expected Service name. A missing UID stays unknown until correlated evidence identifies it. Delayed submission cannot revive the name, supersede withdrawal or change the successor. No withdrawal exists for the never-winning contender. TC-D4-02 verifies the final authoritative owner. Fulfillment initiates normal hub deletion with DNS feedback interrupted. A late event cannot restore a released claim. The hub finalizer checks child absence and attachment/NAT dependencies before Fabric release.

#### TC-D4-06: Upgrade with existing reservations and drain before rollback

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3, IC-4, IC-5 | high | manual |

**Execution:** UPGRADE. **Preconditions:** For initial 0.6 qualification, use one disposable deployment and its matching CLI. Start with tenant DNS disabled. Record the IDs and addresses of a detached reservation and an attached reservation, its attachment ID and target VM. For later releases, deployment QE records the release owner’s documented support decision separately for in-place upgrade, each CLI/server pairing and binary downgrade. Mark unsupported paths N/A and link the procedure for any supported downgrade. Record a missing support decision or required procedure as a blocked release-pair check. For a supported upgrade, prepare the same fixtures on the baseline release, record both builds and take a database backup. Use these same records for every read.

##### Steps

1. Describe both reservations with the installed CLI. On a release-pair run, also read them with the candidate CLI if that combination is supported. Expect DNS information to be unavailable when the baseline server lacks those fields.
2. For a release-pair run, install the candidate schema, API, hub DNSBackend CRD, extended hub ExternalIP CRD, admission and RBAC with naming disabled. Read both reservations with the baseline CLI against the candidate server if supported. Finish the controller rollout. On every run, read both reservations with the matching CLI, assign a registered test domain to the tenant, enable naming and verify both existing reservations receive an FQDN. Assign that domain to a second tenant with naming disabled and zero allocations.
3. As the Cloud Infrastructure Admin, read and save the current allocation history for each FQDN with tenant, domain, original allocation ID, publisher and Service identity.
4. As Cloud Infrastructure Admin, close the used registration with a masked update setting `spec.closed=true` and read back the stored value. Interrupt publisher access. As Cloud Provider Admin, disable naming. The infrastructure admin inspects the saved withdrawal observations and tries retiring the closed domain before clearing its references or verifying former ownership. Restore access, obtain evidence of old-write settlement under guard rail 5, then check authoritative removal independently.
5. After Fulfillment records the matching hub withdrawals, the provider admin clears the first tenant’s assignment with a mask selecting only the domain ID and no value. The infrastructure admin verifies former ownership in the intended view and tries to acknowledge retirement while the empty tenant still has the domain assigned. Clear that last assignment as provider admin and verify both assigned suffixes are absent. As infrastructure admin, reread the current revisions, verify the evidence is current, record the acknowledgement and delete the closed registration. Drain the affected writers, preserve shared infrastructure used by other consumers, and exercise binary rollback only for a supported downgrade path.
6. After retirement (and after rollback if exercised), read both allocations and the attachment with the CLI matching the running server. Compare the IDs, addresses and target VM to the saved values. Check that the detached reservation still has no attachment.

##### Expected Results

- Each supported CLI/server combination exercised preserves the existing allocation fields. The matching CLI shows Disabled before enablement and shows both assigned FQDNs after enablement.
- Premature retirement is blocked while the only cleanup path is needed. Early deletion returns `FailedPrecondition`. The retirement acknowledgement also returns `FailedPrecondition` when only the empty tenant still references the domain. After references clear and the infrastructure admin attests to current authoritative evidence, retirement succeeds. Both reservation IDs, IPv4s and attachment state match the initial snapshot.

#### TC-D4-07: Release through the hub finalizer and normal missing-object paths

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3, IC-4, IC-5 | critical | automated |

**Preconditions:** Enable tenant DNS with a ready publisher. Seed one detached allocation with a committed claim, selected Service and known owner UID, a disjoint published control, and an allocation with no DNS intent. Give the DB fixture independent sessions and barriers, and the hub fixture control over Service deletion, parent visibility and Fabric responses.

**Execution, release-ordering variant:** HUB, KIND and DB. Exercise the existing Fulfillment reconciler with its fake hub client (`ginkgo run --timeout 10m internal/controllers/externalip` from `fulfillment-service/`). Use real PostgreSQL for claim/archival assertions, the installed controller for owned-Service deletion, and a recording Fabric boundary for ordering and failures. VM/DNS cover live Fabric release and eventual provider cleanup.

##### Steps

1. Release a detached published allocation and an unpublished control. Pause deletion of the owned Service, replay an old repair, and restart the hub controller. Check Fabric calls and ownership of another allocation’s control Service. Repeat with a remaining attachment or NAT dependency.
2. Allow the owned Service to disappear, then hold and retry Fabric release. Observe the terminating parent, claim and live allocation. Finish Fabric release and hub deletion without delivering separate DNS withdrawal feedback to Fulfillment. Check archive, claim release and protection of unrelated sources.
3. Exercise a transient hub read error, a confirmed missing hub object and a deregistered hub separately. Observe retry on the transient error and the existing deletion result for the confirmed-absence cases. In the missing-parent fixture keep the old annotated Service selectable while garbage collection is delayed. Use two PostgreSQL sessions and explicit barriers. Pause archival after it takes the name lock but before commit. Start acquisition for the same publisher and name, observe its lock wait, then commit archival. The contender must see protected history. Reverse the order with acquisition holding the lock first. It must see the live claim before archival can proceed. In both orders assert zero committed replacement attempts and zero replacement Services. Retry after restarting reconciliation and verify that a disjoint name can publish. Then remove the old Service and retry the claim. In the removed-hub variant keep the source unreadable and exercise the existing verified retirement path before reuse. Include an allocation that never committed DNS intent.

##### Expected Results

- The finalizer confirms its own source is absent and the normal attachment/NAT guards pass before invoking Fabric. A delayed repair cannot recreate a deleting allocation’s source. The unrelated Service survives.
- Fulfillment retains the live claim while the existing hub object is terminating. Normal finalizer completion releases the name through the existing deletion path. A missing feedback event adds no DNS-specific finalizer or decommission gate.
- Transient failure retries. The confirmed missing-parent and removed-hub cases archive normally. A committed attempt with uncertain source removal prevents same-publisher reuse across archival and restart. The contender keeps its IPv4, reports `NameConflict` and gets no publication Service. After a direct read confirms the old Service is absent, or after safe retirement prevents it from publishing again, the contender can publish through the eligible writer. The disjoint control proceeds throughout. The unpublished control leaves no hold. These paths provide no affirmative evidence of provider cleanup or Fabric success.

**Saved-hub reuse variant (SAVED-HUB, automated DEV contract).** Register A as the only networking hub. Keep the original allocation, contender, disjoint control and publisher on A. B is a separate test API with no OSAC hub registration or publisher. Give the fixture administrator read access to both APIs and verify that the same Service key is absent on B. Seed addresses and backend readiness as disclosed in the matrix. Enable API request observation for the Fulfillment identity on A and B. Use a test-only finalizer on the original Service to hold it through parent deletion and garbage collection. Restore scoped permissions, connectivity and finalizers during teardown.

1. Prepare the exceptional starting state under fixture-admin control: the original hub parent is absent, its saved attempt remains live in Fulfillment, and its selected Service is held on A. Request ordinary allocation deletion through Fulfillment. Let Fulfillment archive the original allocation. Submit the same name to the same publisher on a waiting allocation. Save its ID and IPv4. Read the archive, claim, public condition and selected Services. Require the archived hold, `NameConflict`, and no replacement intent or Service. Observe the production lookup on A. An administrator's independent read on B must return `NotFound` for that key while reuse stays blocked.
2. Restart the Fulfillment controller against the same PostgreSQL database and drive another reconciliation. Exercise a transport failure to A, then a real Kubernetes `Forbidden` by revoking Service GET for its scoped credential while retaining hub access for the fixture administrator. Restore access between faults. Require evidence of each failed production lookup, the same archived protection and waiting ID/IPv4, and no new claim or Service. A timeout, denied read or unavailable hub must leave the outcome uncertain. Observe no fallback GET on B. In a separate archived-attempt fixture whose saved hub ID cannot resolve, verify that Fulfillment keeps the hold even when the key is absent on canonical hub A. The disjoint control on A retains its selected Service throughout and can submit a fresh source after A recovers.
3. Restore communication and RBAC and observe a successful read of the still-present Service on A. Remove the fixture finalizer and wait for the correct API server to return `NotFound` to Fulfillment for the saved key. With all other claim guards satisfied, let normal retries acquire the name. Require exactly one new claim and matching publication intent, the same waiting allocation ID and IPv4, and one annotated replacement Service with that FQDN and target. Verify the disjoint control throughout. The source establishes local publication submission. Authoritative DNS qualification stays in D6.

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

**Execution:** API, INSTALL, VITEST, BROWSER. **Preconditions:** Use distinct Tenant User, Tenant Admin, Cloud Provider Admin and Cloud Infrastructure Admin credentials. Create controls in a second tenant and project. For the resolver test, bind a backend to the sole networking hub and provision a second authenticated test caller without that binding.

##### Steps

1. Read A’s suffix as its Tenant Admin before allocation. As A’s settings editor, disable DNS and try a disjoint move first with withdrawal outstanding and again after local withdrawal. Keep B on the former registration. Verify the successful move in the API, CLI and console. As A’s Tenant Admin, try B’s IDs and page through A’s allocation list.
2. In the API suite, try to update DNS settings as Tenant Admin, submit output-only DNS status, and list provider diagnostics as Tenant User. Repeat the authorized reads and writes through the CLI. Use tenant credentials and an identity granted only tenant-settings administration to create or update backends and read the infrastructure credential. As infrastructure admin, try to bind a tenant Secret and a system-scoped Opaque Secret containing otherwise valid provider keys. Try changing the Opaque type in place. With a tenant-settings-only grant try to create or rotate a DNS publisher credential, browse a tenant outside that grant, and list the infrastructure domain inventory. With Tenant Admin credentials try the assignable-domain picker. Check OSAC diagnostics and the hub namespace before and after.
3. As a Cloud Provider Admin authorized to edit A's settings, try an update masked to `status.dns.external_ip.assigned_suffix`. Separately, try to toggle naming with a mask selecting the parent `spec.dns.external_ip`. Read A's settings after each attempt.
4. In Vitest, check which controls render for each role fixture. In Playwright, sign in as each real role. Open the settings and diagnostics views directly and apply the tenant filters. Verify the permitted reads and updates and check that denied access exposes no other tenant's data.
5. On the installed cluster use the dedicated hub credential resolver identity. Resolve the backend as its bound caller, then request the same backend as the unbound caller. Attempt ordinary Secrets/Get on the unrelated system Secret and on the DNS credential. Rotate the typed Secret and call the resolver again using the same backend ID. Repeat both calls after rotation. Only the bound identity receives the current revision. The unbound caller receives PermissionDenied and no credential data before and after rotation.
6. As a settings-only admin try to list archived DNS attempts and access another tenant’s backend and credential. Verify denied operations leave the binding, publisher and unrelated tenant unchanged.

##### Expected Results

- Infrastructure diagnostics and credentials require their own grants. Denied operations reveal no foreign membership or provider evidence.
- A sees its assigned suffix and authorized allocations. A blocked move explains what to wait for or whom to contact. After a successful move A sees the new selection without an ongoing warning while B remains served. Tenant reads expose no other tenant’s details. Invalid update masks leave the settings unchanged. The picker explains visibility of privately routed addresses.
- Tenant-facing lists and views disclose no foreign allocations, settings, backend errors or cleanup. Provider actions and filters match the granted scope. Backend and credential access requires the infrastructure grant. An unauthorized or ineligible reference cannot produce a publisher or copy a credential. The Opaque type is immutable. Creating or rotating the DNS type requires the infrastructure grant. The scoped hub identity receives only the current keys and revision for its assigned backend. Foreign backend resolution and generic Secret reads are denied. Tenant and out-of-scope picker requests are denied. Raw values and credential hashes stay out of OSAC status and diagnostics.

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

1. Release the allocation after its latest move. As Cloud Infrastructure Admin page through outstanding attempts including archived allocations. Locate its former tenant, zone and FQDN, then read the saved allocation ID. Repeat without archive permission.
2. Compare returned IDs, reasons and former-domain data across CLI, public API and the provider console.

3. Locate both outstanding former destinations for the same allocation after the last live allocation leaves inventory. Compare each recorded authority/view, writer and source identity with the saved publication attempt.
4. In the disposable tenant fixture, close its registration and disable tenant naming. Release its last ExternalIP and wait for local withdrawal and archival. Leave authoritative cleanup unverified. Remove other blocking tenant resources and delete the otherwise empty tenant through the authorized private `Tenants/Delete` lifecycle. Wait until private Get returns `NotFound`. As infrastructure admin repeat the public archive search by the saved IDs and try to delete the domain, backend and referenced credential. Repeat the archive search with an unrelated tenant identity.
5. In the diagnostics fixture hold one submission before the Service exists and one withdrawal awaiting the hub. Sample pending counts and oldest ages, then submit the first Service, deliver matching feedback and sample again. In this API test, supply fixture evidence for the DNS team’s verification through the domain’s existing retirement acknowledgement, using the current domain version and cleanup revision. Retire the domain and its backend in dependency order. TC-D4-04 exercises the independent live DNS verification.

##### Expected Results

- The outstanding list includes both former destinations on the released allocation, each identifiable by its tenant, zone and name. Each entry includes allocation ID, domain, publisher, Service identity, reason and observed time. Local submission failure and withdrawal awaiting verification remain distinguishable. Hold local submission and withdrawal work and check their counts and oldest age. A Service already submitted as `Publication requested` is excluded from the pending-submission count.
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

**Execution:** BIND. **Preconditions:** Provision a disposable BIND9 zone supporting TSIG-signed RFC 2136 and zone transfers. Configure the pinned publisher's Service source to select `ClusterIP` and OSAC's label and to accept hostname annotations. Use distinct Service names for the original and replacement allocations. Configure the registry prefix and TXT options to match the evaluated build. For 1.3.12 the fixture uses `external-dns-` with TXT encryption disabled. Have the harness record RFC 2136 UPDATE requests and their BIND responses on the fixture’s only update path, from original publication through final withdrawal. Inspect the operations in each accepted update, including whole-name or RRset deletion and delete/add within one message. [RFC 2136 update operations](https://datatracker.ietf.org/doc/html/rfc2136#section-2.5)

**CI polling rule.** For each publication, handoff or withdrawal checkpoint in either timing, start a 30-second monotonic deadline when the fixture releases that source state to the publisher. Drive a reconciliation immediately. After it completes, query the BIND authority directly for the A and every expected TXT in one sample. While the sample is incomplete, repeat reconciliation and sampling at one-second intervals without overlapping passes. Bound reconciliation and DNS queries by the remaining deadline. Pass only when one complete sample matches the checkpoint before expiry. A timeout or non-authoritative response cannot satisfy an absence check. At expiry fail that timing and save the elapsed time, pass count, last A/TXT answers and query errors. These are harness timings for the isolated BIND9 contract.

For each candidate registry configuration, derive the legacy and typed owner names from its naming functions. Check that distinct eligible first labels cannot share an owner name or claim another allocation’s address name. Exercise `web`, the near match `team-a-web` and a 48-character eligible label against the registry. Verify each emitted marker decodes to its original FQDN and fits the DNS wire limits. Record the effective prefix and TXT options with the candidate digests. A configuration that fails these checks stays closed.

##### Steps

1. For each timing, start with a fresh FQDN absent at BIND. Save the complete A and ownership TXT answers for an unrelated control owned by another publisher. Submit only the protected headless Service with no DNS annotations. Reconcile and verify that both A and ownership TXT remain absent. Add the original allocation’s hostname and explicit IPv4. Reconcile and query BIND for the exact A set, publisher and original Service in the TXT.
2. Delete the original Service. Create the replacement with the same hostname, IPv4 and publisher according to the timing below. Hold all other DNS inputs constant.
3. Capture the replacement allocation identity and its distinct Service namespace, name and UID. Show that the first pass after the switch read only that Service for the reused FQDN. Apply the CI polling rule and record the exact A, publisher owner and source label in each expected TXT. Compare the foreign control with its baseline.
4. Without correcting, deleting or reseeding any DNS data, withdraw the replacement and reconcile. Apply the CI polling rule to authoritative absence of its A and every expected TXT. Compare the foreign control’s A and TXT with their baseline again.

| Variation | Publisher timing |
|---|---|
| Publisher sees the withdrawal | Reconcile with neither Service present. Verify authoritative absence of the A and every expected TXT before creating the replacement. |
| Publisher sees only the replacement at its next pass | Delete and create between publisher passes. Resume reconciliation with only the replacement present. |

##### Expected Results

- Both timings require the exact IPv4 and the expected publisher owner in every required TXT while the replacement is live. If the old records were removed first, all new markers must identify the replacement. In the replacement-only timing, apply the [retained-TXT evidence rule](#authoritative-publication-check) to the RFC 2136 trace for each marker that still names the predecessor. Record the limitation only for markers shown to have survived untouched. Missing, extra or foreign ownership data fails the case.
- In both timings, final withdrawal must produce authoritative negative answers for the A and every expected TXT by the deadline. The foreign control must keep its original A and TXT at every checkpoint. Missing evidence for the replacement-only pass or cleanup cannot qualify the run.

## Gaps

### Requirement Coverage Gaps

All six decisions have planned cases. Live checks require a shared tenant registration as well as separate zones (TC-D1-03), two scoped Route 53 writers (TC-D3-03), independent same-view retirement writers and delayed provider writes (TC-D4-04/08/09), a compatible Wizard (TC-D1-04), authoritative samples through the foreign-TXT control (TC-D5-03), and private Infoblox for each allocation mode (TC-D6-01/02). Record blocked prerequisites. A provider-only failure can still display `Publication requested`. Future per-allocation status needs a supported publisher result.

D4's manual Infoblox case measures final ownership after delayed cleanup. In the local BIND9 experiment, the pinned publisher transferred ownership when it reconciled the withdrawal first. With only the replacement visible at its next pass, three reconciliations retained the retired Service in the TXT and the correct IPv4 in the A record. The earlier run did not establish final cleanup of the replacement’s A and both TXT records in that timing. For release sign-off, match both passing BIND9 timings, the TC-D4-02 Infoblox handoff and the TC-D6-02 intended-view results to the candidate digests and site configuration. Any functional or ownership-isolation failure, missing required result or blocked view keeps that production configuration disabled. Record the minimum supported Red Hat Operator and supplied operand demonstrated to pass, any known exclusions, and any observed stale predecessor attribution. If evidence covers only a specific combination, verify the offering uses controlled promotion. If none qualify, verify the 0.6 offering stays disabled. Record any separately approved scope change and its qualification evidence. [Publisher update decision](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

### Interface Change Coverage Gaps

All eight interfaces have planned cases. TC-D4-07 requires the proposed SAVED-HUB contract before signing off local reuse (IC-3/4/5). DB and KIND independently cover transaction ordering and operator deletion. OLM ownership, delivery of CaaS base domains and rejection through the direct Create API, live controller feedback and credential rotation require the installed fixtures. Local BIND evidence and mock WAPI tests cannot establish live Infoblox behavior. Record candidate builds, Wizard/plugin version, effective writer policy, authority/view, outside-client location and actual outcomes. Reuse evidence only for equivalent qualified configurations.

## Summary

| Metric | Count |
|---|---:|
| Total test cases | 36 |
| Critical | 25 |
| High | 11 |
| Medium | 0 |
| Low | 0 |
| Automated | 22 |
| Manual | 14 |
| Requirements with planned test cases | 6 / 6 |
| Interface changes with planned test cases | 8 / 8 |
