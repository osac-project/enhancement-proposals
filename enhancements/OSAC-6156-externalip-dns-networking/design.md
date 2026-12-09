---
title: managed-dns-names-for-externalip-allocations
authors:
  - tohughes@redhat.com
creation-date: 2026-12-01
last-updated: 2026-12-09
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-6156
  - https://redhat.atlassian.net/browse/OSAC-6159
prd:
  - prd.md
see-also:
  - /enhancements/OSAC-1433-unified-networking
---

# Managed DNS names for ExternalIP allocations

## Summary

The DNS name follows the ExternalIP because tenants can reserve that address, keep it and move it between workloads. OSAC names both manual and automatic allocations using `<ExternalIP-name>.<project-token>.<suffix>`. An ExternalIP name is unique within its project. A five-character token distinguishes projects across the deployment, including projects in different tenants that share a suffix. The Cloud Infrastructure Admin registers each publication domain once. The Cloud Provider Admin can assign it to multiple tenants and selects one domain per enabled tenant.

A reservation named `payments` gets `payments.k4m7s.access.example.com`. A VM also named `payments` can receive its own automatic ExternalIP and publish `auto-eip-0193a4b2-7c1e-7f30-8d56-2f96a8b132ce.k4m7s.access.example.com`. A standalone bare-metal instance can also be named `payments`. Its automatic ExternalIP uses its own workload UUID, so all three DNS names can coexist without restricting workload names. An eligible name follows the allocated address before attachment, while detached and after reattachment. Disablement withdraws the tenant’s sources and releases their claims.

In 0.6 the hub submits an annotated Service to the Red Hat OpenShift External DNS Operator. Tenants see **Publication requested** on submission. QE verifies DNS independently, including replacement ownership and the intended Infoblox view. Production naming stays disabled for unqualified configurations. [Release gates](#graduation-criteria)

Design for [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). See the [PRD](prd.md).

## Motivation

An ExternalIP can exist before any workload uses it. DNS must follow the reservation across attachment changes and across failures of the DNS service.

### Goals

Use one Kubernetes publication interface across supported provider configurations. Use protected OSAC credentials and give each publisher only the access its zones require. Qualify direct storage of records in Infoblox for the initial private-zone deployment.

### Non-Goals

This feature covers names owned by ExternalIP allocations. Guest DNS configuration, CaaS endpoints, custom aliases, IPv6 and tenant-managed records are outside its scope.

## Proposal

The OSAC management cluster (the **networking hub**) runs the ExternalIP controller and the DNS publisher. [Unified Networking design](../OSAC-1433-unified-networking/design.md#networking-hub-support-boundary)

```mermaid
flowchart LR
  A["Tenant settings and ExternalIPs"] --> F["Fulfillment: Project token, claims and allocation history"]
  F --> H["Existing hub ExternalIP controller and its DNS Services"]
  B["OSAC DNSBackend and credential reference"] --> F
  F --> C["Hub DNSBackend controller"]
  C -->|ExternalDNS and dedicated Secret| P
  C -->|backend condition| F
  H --> P["Red Hat ExternalDNS publisher"]
  P --> D["Provider authoritative DNS"]
  H -->|source and publisher observations| F
```

### Definitions

- A **claim** gives one allocation exclusive use of its normalized address FQDN across the deployment. The Project stores its unique scope token for the tenant and full project path.
- A **source** is the allocation-specific Service that supplies the name and IPv4. The **publisher** reconciles that Service against the target DNS authority and view.
- A **publication attempt** records the destination and owning revision before the source is submitted. Its history survives release and archival.

### Guard Rails

1. Claim the FQDN and record the attempt in one transaction before publishing.
2. Preserve each previous destination and its ownership evidence through archive.
3. Require the hub’s matching withdrawal acknowledgement before releasing the claim or address for any allocation with prior publication intent.
4. After local withdrawal, allow a move to disjoint names. An overlapping former writer must retire first.
5. Retire the last writer only after new writes are fenced, outstanding requests have settled and authoritative records are verified.
6. Accept feedback only for the matching allocation, hub object and intent revision.

[Transaction and withdrawal rules](#transaction-and-withdrawal-rules) · [Coexistence with CaaS](#coexistence-with-caas)

### Workflow Description

The tenant setting covers eligible existing and new reservations, including detached, privately routed and internet-routable addresses. Fulfillment selects the name and stores the claim. The hub controller creates its Service and reports submission status. Users read that status through the UI, CLI or API. Release, disablement and domain changes withdraw the source. The infrastructure admin can trace attempts after the allocation leaves inventory.

#### Coexistence with CaaS

CaaS already publishes and cleans up its cluster API, internal API and wildcard ingress through its configured driver and AAP templates. Its existing endpoint cleanup holds the automatic attachment until required DNS removal completes. ExternalIP DNS uses its dedicated Red Hat External DNS publisher. Both can use the same corporate DNS infrastructure, including the same authoritative zone and view, when the provider enforces disjoint writable DNS subtrees. The site chooses both subtrees. For example, it can register `access.example.com` for ExternalIP and configure `clusters.example.com` as the CaaS base domain. Either label can be different. Many tenants can share `access.example.com` through the same ExternalIP registration. The boundary also applies to independent OSAC deployments sharing an authority and view. Project tokens and FQDN claims are local to each deployment. The corporate DNS team assigns disjoint writable subtrees and distinct writer IDs across deployments. [CaaS DNS configuration](../OSAC-1050-dns-api/README.md) · [BIND backend security](../OSAC-2281-local-dns-backend-bind/design.md#security-considerations)

**At registration and before opening.** The Cloud Infrastructure Admin identifies the actual authority and view, all effective CaaS write scopes there (ClusterOrder, `DNS_CLASS`/`DNS_ZONE`, allowed endpoint base domains, and direct-writing templates such as `ocp_4_20_small_nico` and `ocp_ci_small`), and the provider identities allowed to write them. Check rendered configuration including overrides. Declare the largest subtrees permitted by each identity, even if today’s template uses a narrower base. Register those bounds under IC-1/8 and qualify provider-side permissions in both directions. A shared destination requires separate credentials constrained to the respective subtrees, including wildcard ingress and ExternalDNS ownership TXT. The standard template’s `order-` names, a Service selector, and a successful DNS lookup each leave provider write rights untested.

**Admission.** Compare canonical suffixes by complete DNS labels within the same physical authority and view, including aliases for the same destination. Bind each configured ID to a DNS-team-verified provider authority and view. Reuse that ID for equivalent destinations and reject conflicting or unverifiable mappings. OSAC cannot discover an independent writer from its hostname alone. Equal or ancestor/descendant scopes overlap. For example, `apps.clusters.example.com` falls inside `clusters.example.com`, whereas `otherclusters.example.com` does not. Reject a known overlap on domain create or update, even for a closed registration. Missing evidence can leave a new registration staged and closed. On open, assignment and enablement, require current verified bounds. A site with zone-level controls can delegate and authorize separate child zones. An ExternalIP-only Infoblox destination needs evidence for its own publisher and view. It has no CaaS driver prerequisite.

**Day two.** A CaaS-only install or upgrade with no participating ExternalIP destination needs no ExternalIP configuration, Operator or scope service. When adding ExternalIP to a serving CaaS installation, keep the new registration closed until isolation is verified. Preserve CaaS provisioning and deletion throughout. While any Cluster exists, retain `DNS_CLASS`, `DNS_ZONE`, `EXTERNAL_ACCESS_BASE_DOMAIN` and `HOSTED_CLUSTER_BASE_DOMAIN` and keep each in-use base domain on `EXTERNAL_ACCESS_SUPPORTED_BASE_DOMAINS` through deletion. Omitting a Helm value cannot release a previously recorded boundary. [CaaS installation restrictions](https://github.com/osac-project/osac/blob/19230fd33ba988f767657384b3a86f447e8e73bb/docs/guides/installation/customer-install-guide.md#L2214-L2227)

Fulfillment reserves both old and proposed scopes while a writer change is pending. The normal installer apply and day-two API updates use the same versioned scope check (IC-1/8). For interruption before or after a writer switches, follow the [scope recovery procedure](operations.md#recover-an-interrupted-scope-change). CaaS credential rotation stays in the existing installer/AAP path. A DNSBackend rotation reaches only its dedicated ExternalIP publisher.

After 0.6, a shared configuration could map compatible drivers, zones, base domains and credential rotation across both paths. A common publisher would also need to meet the existing CaaS confirmed-cleanup requirement. [CaaS configuration review](https://github.com/osac-project/enhancement-proposals/pull/578#discussion_r4840151047)

### API Extensions

Public interfaces below use the REST prefix `/api/fulfillment/v1` and the corresponding gRPC services. The backend and domain resources use the Fulfillment envelope: server-assigned `string id`, shared `Metadata metadata`, a typed `spec` and an output-only typed `status`. Backend and domain records have system scope and no tenant or project owner. A domain references its backend by ID. Deletion follows the explicit retirement checks below.

| ID | Interface and behavior | Decision |
|---|---|---|
| IC-1 | Infrastructure-only `DNSBackends` and `DNSPublicationDomains` expose Create/Get/List/Update/Delete at `/dns_backends` and `/dns_publication_domains`. A backend owns a dedicated publisher. Its registrations bind zone and suffix. The existing Secrets API adds a DNS credential type and a private backend-scoped resolver. Check known writer scopes on create and update, require verified scopes on open, and enforce verified retirement. | D1, D3, D4, D6 |
| IC-2 | `Tenants` create/update sets `spec.dns.external_ip.enabled` and `dns_publication_domain_id`. Authorized reads include `status.dns.external_ip.assigned_suffix`, even without allocations. Settings editors also receive cleanup state and can use `Tenants/ListAssignableDNSDomains`. | D1, D4, D5 |
| IC-3 | `ExternalIPs/Get` and `List` expose optional `status.fqdn` and a typed `DNS_REQUESTED` condition. Completed disablement returns False/Disabled without an FQDN. InvalidDNSLabel, DNSLabelTooLong and ReservedDNSPrefix also return False without an FQDN. Address and attachment remain readable. | D1–D6 |
| IC-4 | Extend existing hub ExternalIP spec, status and feedback. Its controller watches the DNS Services it manages. One allocation-specific Service carries the selected name and IPv4. | D1–D6 |
| IC-5 | Extend `ExternalIPs/List` and `Get` for infrastructure diagnostics, including released allocations and former destinations. History is stored with the allocation and copied to its existing archive. | D4, D5 |
| IC-6 | The CLI displays allocation status, edits tenant settings and manages backends, credentials and domains. The diagnostics grant permits filtering live and archived history. | D1–D6 |
| IC-7 | Add names and status to External IPs, External IP DNS naming controls to tenant details, and backend and domain management and cleanup diagnostics to provider administration. | D1, D2, D4–D6 |
| IC-8 | Installer and Enclave Wizard offer optional Operator installation, first-install backend/domain seeds and the shared [DNS write-scope check](#coexistence-with-caas). OSAC manages its dedicated publisher for either subscription owner. | D1, D3, D6 |

**Domain picker.** `Tenants/ListAssignableDNSDomains` returns paginated open registrations with only `id` and `suffix`. Show IDs for repeated suffixes. Require tenant settings-edit permission or the requested tenant-creation scope. Recheck eligibility when a request selects a destination or enables naming. A Tenant Admin can read the assigned suffix before the first allocation without permission to browse alternatives.

**Enablement.** Read settings through the authorized `Tenants/List` projection, or Get where granted. Malformed suffixes return `InvalidArgument`. Enabling naming or assigning a new domain requires an open registration, backend authorization for zone and suffix, enforced admission, a running Red Hat Operator and a completed publisher rollout. An unavailable check returns actionable `FailedPrecondition`. An authorized update that only disables naming is saved even if the registration has closed or lost qualification, the publisher is unavailable, or the hub is offline. Fulfillment queues the withdrawal. Moving, clearing the assignment or re-enabling still requires the matching local acknowledgement. IPs and attachments remain usable.

**Tenant updates.** Mask writable leaves individually. Honor field presence on maskless updates. Reject whole-block and output-only masks. Explicit false preserves the assigned domain. Once disabled with hub withdrawal acknowledged, masking an unset `spec.dns.external_ip.dns_publication_domain_id` clears the assignment and displayed suffix. Tenant deletion removes settings. Infrastructure diagnostics retain history by tenant/allocation ID and protect the last writer until verified retirement.

**Cleanup visibility.** On an authorized Tenant read, expose the optional, output-only `status.dns.external_ip.cleanup_state` only to callers with settings-edit access for that tenant. Include its live and archived attempts. Derive the value from the same revisions, claim releases and evidence used for moves and retirement.

| Tenant cleanup state | Evidence |
|---|---|
| `WAITING_FOR_WITHDRAWAL` | A required local withdrawal acknowledgement or claim release is outstanding. |
| `AWAITING_DNS_VERIFICATION` | Local withdrawal is complete. A former attempt still lacks current verification. This can persist after records disappear and a disjoint move succeeds. |
| `NO_OUTSTANDING_WORK` | No attempts await either step. A current acknowledgement on a closed, drained registration clears its entries before registration deletion. |

Clients treat missing or unreadable state as unknown. Only the closed registration’s retirement acknowledgement records verification in 0.6. After a successful disjoint move the editor sees outstanding verification as informational history. Retry or escalation guidance applies to a blocked operation.

Update checks the requested destination. A writer that must retire first returns tenant-safe `FailedPrecondition/InfrastructureActionRequired`. Keep the assignment and direct the editor to the Cloud Infrastructure Admin. Only infrastructure diagnostics identify the writer, other tenants or individual archived records.

#### Proposed resource fields

| Resource | Fields and types | Ownership and validation |
|---|---|---|
| IC-1 · public `DNSBackend` | `DNSBackendSpec` contains immutable `string authority_view_id`, a typed provider configuration (oneof), `repeated DNSHostedZone zones` and optional `string credential_secret_id`. A version-checked backend Update accepts credential confirmation for this backend with `credential_secret_id`, opaque `data_revision` and `evidence_ref` for the verified destination and rights. For a shared authority/view, include its scope revision. Each zone contains `string zone` and `string provider_zone_id`. Infoblox settings include `string grid_host`, `uint32 wapi_port` and `string wapi_version`. AWS uses its own provider variant. `DNSBackendStatus` exposes the derived `string writer_id`, `conditions` including `Available`, `int64 observed_generation` and opaque `pending_credential_revision` and `applied_credential_revision` strings. Get identifies the pending credential by ID and data revision, including for an in-place Secret update. | The Cloud Infrastructure Admin supplies 1–10 distinct authorized zones and a system credential ID when the provider requires one. Validate the selected provider and its required settings before projection. OSAC assigns a stable writer ID unique across installations sharing the zone/view. A change of authority or writer requires a new backend. |
| IC-1 · public `DNSPublicationDomain` | `DNSPublicationDomainSpec` requires immutable strings `backend_id`, `zone` and `suffix`. It also carries the closure and retirement fields below. `DNSPublicationDomainStatus` reports the cleanup revision. | The zone identifies a hosted or delegated zone permitted by the backend. The normalized suffix must equal or lie beneath it at a label boundary. Backends targeting the same DNS namespace share its authority/view ID. The existing registration API applies the coexistence checks on Create and Update. |
| IC-1 · retirement on the same resource | `spec.closed: optional bool` defaults to true on Create. Fulfillment persists the effective value. An explicit false opens the registration. An Update that omits this field preserves its value. A mask selecting this field without a value returns `InvalidArgument`. `spec.retirement_acknowledgement` contains `cleanup_revision: uint64` and `evidence_ref: string`. `status.cleanup_revision: uint64` identifies the domain’s current cleanup evidence. | The Cloud Infrastructure Admin may close a used registration and attest to its checked history. The service records the authenticated actor, time, evidence reference and verified revision as output-only evidence retrievable with the allocation history. See guard rail 5. |
| IC-4 · existing hub ExternalIP | Spec includes FQDN, IPv4, backend/destination and monotonically increasing `dns_intent_revision`. `DNSRequested` on the hub carries `observedGeneration`, reason and transition time. Feedback identifies the hub UID, observed DNS revision and source namespace/name/UID when known. | Match the current hub UID, projected generation and intent revision. A replacement can restart at generation one. Fulfillment applies feedback with an optimistic version check. |
| IC-5 · allocation history | Identify each destination attempt by allocation ID and publication revision. Snapshot tenant, domain and backend IDs, authority/view, zone, FQDN, emitted ownership TXT names, writer identity, expected Service namespace/name and observed UID when available, last requested and observed timestamps, withdrawal outcome and safe reason for each attempted destination. | `ExternalIPs/List` accepts an infrastructure-only `dns_history_filter` for backend ID, domain ID, tenant, zone and FQDN plus `include_archived`. `Get` may include an archived allocation by ID with the same authorization. Match all filters on the same history entry. Default tenant reads expose only ordinary live allocation fields. |
| IC-1 · hub DNSBackend | One new cluster-scoped OSAC CRD projects backend ID, desired configuration, credential reference and revision to the networking hub. A private Fulfillment read resolves that backend’s bound credential for its assigned hub. | Fulfillment owns projection and receives backend feedback. The OSAC backend controller maintains its Red Hat `ExternalDNS` and dedicated namespaced Secret. |
| IC-1/8 · shared writer configuration | The proposed infrastructure operations `DNSWriteScopes/Get` and `DNSWriteScopes/Update` use the canonical authority/view as their key. Get returns applied and pending revisions with each writer’s bounds, pending age, blocker and evidence reference. A version-checked Update stages or confirms the revision. Fulfillment persists the applied and proposed bounds, their revisions and evidence references in PostgreSQL. On confirmation it records the actor and time. Only the Cloud Infrastructure Admin or an installer acting with that grant may confirm. Use the existing backend/domain administration permission. Authorize before lookup. | Normalize DNS names and reject ambiguous authority mappings, missing shared evidence and intersections with live or retiring scopes. Use one PostgreSQL transaction for revision and scope admission. Lock both old and new authority IDs in stable order when moving. Reject a stale revision with `Aborted` and unsafe changes with `FailedPrecondition`. Retrying a matching pending proposal returns its revision. An unrelated authority can proceed. |
| IC-8 · Helm and Wizard | `externalDNS.enabled` defaults to false. When enabled, `externalDNS.channel` selects the Subscription stream with manual InstallPlan approval. Optional `networking.dns.backends` and `networking.dns.domains` seed existing OSAC APIs once. For a shared destination, `networking.dns.caasWriteScopes` supplies rows of canonical authority/view ID, normalized effective CaaS suffixes and verification reference. Rendered installer settings must match the declared CaaS bounds. For participating changes the installer stages the revision before applying Helm values. Confirmation requires the actual writer rollout, DNS-team evidence for effective permissions and settlement of any departing scope. Helm success alone leaves the revision pending. | Initialize the configuration service before activating writers that will share a destination. If a new CaaS writer would enter a currently exclusive ExternalIP destination, stage the shared policy before enabling that writer. A missing policy or unavailable validator blocks the proposed shared rollout or registration open. Omitted scope data cannot establish that an existing writer is absent. A site may verify an exclusive destination independently. Keep credential values out of stored settings. Reconcile scope changes on upgrade even after seeding has completed. |

## UX Alignment

Before reservation creation, show the 48-character DNS limit and the five reserved prefixes beside the name field and in CLI help, even with tenant naming off. Explain that the restriction applies to managed DNS. A valid resource name remains submittable and the IPv4 remains usable.

Display the full, copyable FQDN returned by Fulfillment in External IPs and from attached VM and bare-metal details. Label it **External IP DNS name**. For `NameConflict`, show **DNS name conflict**, the proposed name and **Copy IP address**. For `DNSLabelTooLong`, show **DNS name too long** and explain the 48-character limit. For `ReservedDNSPrefix`, identify the prefix. For `InvalidDNSLabel`, explain that the stored name cannot be used for DNS. These three label errors omit the FQDN and leave the IPv4 visible and copyable. In automatic access details, tell users that recreating the workload assigns a new automatic ExternalIP DNS name. An independent reservation can retain its name across replacements.

Tenant Admins can see the assigned suffix before the first allocation and while naming is disabled. Cloud Provider Admins select from assignable domains and see which moves need infrastructure action. The picker explains that all eligible names and IPv4s, including privately routed addresses, are visible to clients able to query the selected domain. A public zone can disclose them even if the network is unreachable. An empty picker identifies the infrastructure contact. The infrastructure admin manages backends, credential references, registrations and filtered diagnostics. The UI uses its pinned generated public bindings. [UX handoff and acceptance criteria](https://github.com/osac-project/enhancement-proposals/blob/600fdb108311843e47305e941363a7bb5aa75cbb/enhancements/OSAC-6156-externalip-dns-networking/handoff.md#state-matrix) · [UX task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI task](https://redhat.atlassian.net/browse/OSAC-8573) · [Existing allocation hook](https://github.com/osac-project/osac/blob/cb8e5da9d/osac-ui/libs/ui-components/src/api/v1/external-ip-data.ts)

### Implementation Details/Notes/Constraints

| Change | Owning paths in the OSAC repository |
|---|---|
| DNSBackend and DNSPublicationDomain APIs, additive Tenant and ExternalIP fields, Project token, hub DNS intent and feedback | `proto/private/osac/private/v1/`, public contracts where applicable and generated bindings |
| Authorization, protected credential resolution, backend/domain/tenant settings, writer-scope configuration checks, allocation index and history, archive and hub projection | `fulfillment-service/internal/servers/`, `internal/database/migrations/`, `internal/controllers/` |
| Backend CRD and controller, Secret projection, ExternalIP conditions, Service watch and RBAC | `osac-operator/api/v1alpha1/`, `internal/controller/`, `config/rbac/` |
| CLI commands and console views | `fulfillment-service/internal/cmd/cli/`, `osac-ui/libs/ui-components/src/api/v1/` and `osac-ui/libs/ui-components/src/components/` |
| Optional install, API bootstrap and admission | `osac-installer/charts/`, Helm defaults/schema and deployment docs. Track Enclave plugin schema uptake and Wizard rendering/validation after the installer task. |

**Assign the name.** Use the existing ExternalIP resource name for both independent and automatic allocations, including on first enablement. An automatic VM or standalone bare-metal allocation already has the name `auto-eip-<full-workload-uuid>` (45 characters). Neither resource creation nor DNS naming requires a workload display-name lookup. Trusted creator, owner and endpoint metadata determine eligibility. Exclude system NAT reservations and automatic cluster endpoints. An independently created reservation stays eligible when a supported NAT gateway consumes it. DNS describes the allocated address and makes no claim about inbound reachability. Report ambiguous legacy origins to the Cloud Infrastructure Admin. [Unified networking](../OSAC-1433-unified-networking/design.md)

Fulfillment draws five random lowercase base32 characters on first use and stores the token on the Project, including the tenant’s root Project. Serialize first assignment on the Project, insert the token into a deployment-wide unique issued-token table in the same transaction, and retry a collision. Retain the five-character entry for the lifetime of the deployment, including after Project deletion or history pruning. A recreated Project gets its own token. Concurrent and subsequent allocations in the same tenant and full project path reuse the stored value. Two tenants can each reserve `payments` under the same registered suffix, for example `payments.k4m7s.access.example.com` and `payments.r2w6n.access.example.com`.

Because OSAC stores the tenant/project identity separately from the DNS label, a future release could let the Cloud Provider Admin choose a vanity subdomain under the registered suffix. The allocation saves each FQDN and destination it actually submitted, including after project deletion. A later change to a naming policy can use the domain-move procedure to publish a new name and withdraw the saved one.

Validate the full stored ExternalIP name against the OSAC resource naming rule first. It must be 1–63 characters long, contain only lowercase ASCII letters, digits and hyphens, and start and end with a letter or digit. Unexpected invalid data produces `False/InvalidDNSLabel`. For syntactically valid names, check length and then reserved prefixes. Each label error leaves the resource, IPv4 and attachments usable, omits the FQDN, and creates no claim, publication attempt or Service. Preserve cleanup for any earlier submission.

Publish an eligible ExternalIP name verbatim. The evaluated 1.3.12 publisher prepends `external-dns-a-` to the first label of its typed ownership TXT record. The 15-character prefix leaves 48 of the DNS label’s 63 octets available. A valid 49–63-character ExternalIP name produces `False/DNSLabelTooLong`. At domain registration, check the complete ownership TXT wire name with a 48-character first label, five-character project token and proposed suffix. [Operator naming limits](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#length-of-the-domain-name)

**Check the reserved prefixes.** With naming enabled, compare the ExternalIP name against `a-`, `aaaa-`, `cname-`, `ns-` and `external-dns-` at the start of the first label. A match yields `False/ReservedDNSPrefix` and identifies the prefix. A manual reservation `a-web` remains usable by IP. A VM named `a-web` can publish its automatic `auto-eip-…` ExternalIP. Prefixes elsewhere in the name, project token or suffix do not affect eligibility.

**Claim the name.** Prefer a dedicated delegated suffix. For a shared suffix, the Cloud Infrastructure Admin and DNS team reserve the generated names and ownership TXT for this publisher. Other records can share the zone.

On enable and re-enable, evaluate every eligible ExternalIP with an IPv4, including existing allocations and those created while DNS was off. Manual and automatic names occupy separate resource naming spaces. Keep the atomic final-FQDN claim and writer-retirement checks for actual overlap, including names still protected by a former ExternalIP writer. A blocked allocation shows its proposed FQDN and `NameConflict`, keeps its IPv4 and retries when the blocker clears. Completed disablement releases all DNS claims and retains cleanup history.

**Why these five prefixes?** For the evaluated 1.3.12 Infoblox publisher, `web` has a legacy ownership TXT at `external-dns-web` and a typed TXT at `external-dns-a-web`. For `a-web`, the legacy TXT would also be `external-dns-a-web`. On readback the registry decodes that marker as `web/A` even if there is no `web` allocation. The same parser interprets `aaaa-`, `cname-` and `ns-` as record types. Reserving `external-dns-` keeps tenant address labels out of the publisher’s ownership namespace. Under this convention, eligible FQDNs have disjoint ownership names, so they need only the FQDN claim. Verify both emitted TXT records during qualification and cleanup. [Operator prefix](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/pod.go#L468-L490) · [TXT generation](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/registry/txt.go#L212-L241) · [Ownership decoding](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/registry/txt.go#L333-L379)

**Publish and recover.** Before projecting a publication, Fulfillment commits its revision, FQDN, IPv4, domain, publisher, expected TXT names and expected namespace and Service name derived from the immutable allocation ID on the allocation. Its publication revision is the `dns_intent_revision` at this attempt. Pending intent preserves cleanup information even when the outcome of a Kubernetes write is unknown. The hub’s successful hostname-and-target write establishes `Publication requested`. Feedback adds the observed Service UID and time. Release or a move preserves the attempt even if that first feedback never arrives.

Serialize Service writes by allocation. On create, write a protected, headless, selectorless Service with a controller owner reference to the same-namespace hub ExternalIP (including its UID), the reserved publisher label and no DNS annotations. The dedicated publisher has no hostname template, so this object supplies no DNS name. To publish or repair, read the Service, then read the current hub ExternalIP directly. Check the Service belongs to that allocation and the hub UID, intent revision, claim and deletion state still authorize publication. Use JSON Patch to test the Service UID and resource version in the same request that sets the annotations. Patching a missing Service fails. A delayed create can only produce an empty source. A delayed patch cannot restore a deleted or replaced source. On a failed precondition, reconcile from fresh state. Disable explicitly deletes the Service while its parent survives. On parent deletion, Kubernetes can garbage-collect the child. The Service watch removes empty leftovers after withdrawal. [Service source behavior](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/source/service.go)

The dedicated publisher uses `spec.source.type: Service`, `spec.source.service.serviceType: [ClusterIP]`, `spec.source.hostnameAnnotation: Allow` and an exact `spec.source.labelFilter.matchLabels` for `osac.openshift.io/dns-publisher=<publisher-id>`. Omit `fqdnTemplate`. The Operator configures sync and TXT ownership. The selected Service is headless and selectorless, with `external-dns.alpha.kubernetes.io/hostname` and `external-dns.alpha.kubernetes.io/target` set by OSAC. Use a stable publisher name unique among writers to the same zone and view, including other hubs. The Operator derives the TXT owner ID from this name. Register the actual hosted zone or delegated child even if the publication suffix is narrower. [Operator Service filter](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L517-L541)

#### Deployment

On a new hub the Cloud Infrastructure Admin can enable the OSAC installer’s Red Hat External DNS Operator subscription. On a shared hub the OpenShift platform team can retain its existing compatible subscription. In both cases the infrastructure admin creates and updates OSAC ExternalIP publishers through DNSBackend. Red Hat manages their Deployments. Other applications can continue to manage their own publishers.

A new registration starts closed. The Cloud Infrastructure Admin can register another suffix on an existing backend, extend its zones, or create a backend for a separate writer or authority through the OSAC API or CLI after installation. Helm and Wizard seeds are optional. Direct assignment and picker selection both require an open registration. Existing assignments survive closure. For first-install seeding, see IC-8 above.

For Infoblox, register the hosted zone’s full WAPI reference in the grid’s effective default view. A narrower publication suffix can share that zone. One backend accepts 1–10 distinct zone IDs. Empty, duplicate or over-limit lists return `InvalidArgument`. On 1.3.12, reject nested hosted zones on the same backend because their publisher containers share one Service selector. Use separate backends and labels for delegated children. Check existing registrations before changing their authority.

Open a production suffix only after the DNS team verifies a write and withdrawal at the site and QE qualifies the effective build and configuration. Qualification covers decoding and disjointness of every ownership TXT and the longest generated name. [Zone and credential procedure](operations.md#onboard-a-zone-and-its-first-credential) · [Release criteria](#graduation-criteria)

**Credential management.** The Cloud Infrastructure Admin creates a system-scoped Secret with a new immutable type, `DNS_PUBLISHER_CREDENTIAL`, through the existing OSAC Secrets API. OSAC’s configured Vault-compatible store (including OpenBao) holds the source. Only a Cloud Infrastructure Admin with the credential-management grant can create or rotate this type. Fulfillment validates the caller’s infrastructure grant, scope, type and required provider keys on backend create or credential-reference change. Existing Opaque Secrets keep their type. An admin can create a typed credential and switch the reference through the rotation procedure.

The hub backend controller authenticates to a private Fulfillment credential resolver with a dedicated identity. It supplies a backend ID. Fulfillment checks the authenticated hub assignment, resolves only the credential ID and exact data revision approved for this backend, rechecks the system scope and DNS type, and returns only the provider keys and their data revision from the same credential version. The caller cannot supply a Secret ID or use this identity for general Secrets/Get. The controller projects those keys into its dedicated Secret in the Red Hat Operator namespace. Backend configuration and Helm values contain references only. [OSAC secret-store configuration](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/docs/guides/installation/secrets-management-configuration.md)

A credential-reference change or in-place Secrets API update stages the candidate for each affected backend. For initial delivery and each replacement, the Cloud Infrastructure Admin confirms the backend, credential ID and exact data revision against DNS-team evidence for the principal, effective permissions and authority/view. Password-only rotation may reuse evidence when the DNS team confirms the same principal and policy. A new identity or changed rights requires fresh boundary evidence before the private resolver can deliver that revision. Recheck the approval on delivery and ignore stale feedback. Preserve the approved hub Secret across failures and restarts. If source read or projection fails, retain the last approved projection, expose the pending revision and retry. If the approved projection is lost and its exact source version cannot be recovered, leave the publisher unavailable until an approved credential is available. Prevent deletion of credentials still in use. Only the Red Hat publisher connects to the provider for routine record management. [Rotation procedure](operations.md#rotate-a-publisher-credential)

**Resource ownership.** The cluster-scoped hub DNSBackend records the assigned Fulfillment backend ID. It has no tenant annotation or Kubernetes owner reference to a Fulfillment object. The controller stamps its dedicated `ExternalDNS` and namespaced Secret with the backend ID and hub backend UID and verifies both before update or deletion. These infrastructure objects have no tenant owner. The allocation Service uses the same-namespace ExternalIP controller owner reference described above. Refuse to adopt a colliding object. Retire these resources explicitly after the drain in guard rail 5. The provider credential, domain or individual allocation cannot trigger deletion of another backend’s writer. Before removing a subscription or namespace, its owner checks for other applications, publishers and Secrets that still depend on it.

At registration and on backend changes, check zone coverage, overlapping publishers and the protected Service selector. Fulfillment retains former authority, zone and writer information even if the backend or domain is subsequently retired. Only a DNS-authorized administrator or the DNS team verifies authoritative records during onboarding, rotation and retirement.

**Publisher readiness on 1.3.12.** Read the selected ExternalDNS UID and require its `status.observedGeneration` to equal `metadata.generation`. Require `DeploymentAvailable=True`. Match the Deployment’s controller owner UID to that publisher and compare its Pod template’s effective Service source, reserved selector, hostname policy, and zone filters to the registration. Check that its controller has observed the current Deployment generation. At least one replica is desired, all desired replicas are updated and available, and no old publisher Pod is still running, including one terminating. Recheck the publisher and Deployment identities and generations before accepting enablement. If either changes, evaluate again. For credential-backed publishers, also require the credential check below before reporting Available. Apply the same checks for both subscription owners. The pinned Operator uses a Recreate Deployment and reports generation separately from availability. [Operator status implementation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L85) · [Pinned Deployment strategy](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L233-L235) · [Deployment rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#complete-deployment)

**Credential rollout on 1.3.12.** Pending approval or rollout blocks new enablement on that backend. A working, approved projection continues serving existing sources. The Red Hat Operator copies the input Secret to an operand Secret and hashes the operand data onto its Pod template. For Infoblox the two projected WAPI keys are copied unchanged. From the approved key/value data, the OSAC backend controller computes the expected hash in memory using the pinned Operator algorithm. Compare it with `externaldns.olm.openshift.io/credentials-secret-hash` on the expected Deployment template and every active publisher Pod. Return the backend UID/generation, credential ID and data revision in hub feedback. Fulfillment compares them with its approved binding and data revision on a version-checked write, including after a controller restart. This uses the controller’s existing projected data and workload reads. A stale or missing marker keeps rotation pending even when the old Pod is healthy. Identical effective data can satisfy a new revision without a restart. Keep the digest and values out of OSAC status and logs. For another qualified provider or Operator version, verify how the projected keys translate into its effective rollout signal before enabling that configuration. [Operator Secret copy and provider handling](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/credentials-secret/credentials_secret.go#L100-L169) · [Pod template](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L211-L246) · [Digest calculation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L617-L635)

**Interpret feedback.** A successful Service write sets the public condition True/Requested. `False/InvalidDNSLabel` identifies an invalid stored resource name. `False/DNSLabelTooLong` identifies a valid resource name longer than 48 characters. `False/ReservedDNSPrefix` identifies a reserved publication prefix. False/Disabled, False/NameConflict, False/ServiceError and False/BackendUnavailable report disabled naming, a known conflict, a local write failure or a backend preventing submission. Unknown/Pending means work is in progress. Fulfillment combines its own claim result with current hub feedback. After submission, a later shared outage appears in backend diagnostics. A provider-only error may be invisible for that name. [Publisher permissions](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/config/rbac/operand_role.yaml) · [Operator status](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L63)

In 0.6, the UI, CLI and API keep `Publication requested` after successful submission, including when a test client has verified the record. The longer-term goal is to surface the supported publisher’s result for the current allocation and revision. Reserve `Published` for a result that confirms ownership and the expected address in the selected view. Report failures or drift when the publisher identifies them.

#### Transaction and withdrawal rules

**Claim and archive (1–2).** Insert the normalized FQDN claim and publication attempt, including expected TXT names, in one PostgreSQL transaction. The unique index spans the deployment, including different views. Record the allocation ID and owning revision. On conflict roll back both writes. The contender gets no Service. Stop new claims on disable, drain all committed intent including attempts with no first observation, and free each name only when its matching withdrawal and history commit. Wake eligible contenders after commit. Moving to another view releases and reacquires the name.

Preserve the previous destination before superseding it. Copy history to `archived_external_ips.data` in the release transaction. A late observation can fill an unknown Service UID on its own historical entry. It cannot update the current status. An allocation that never won a claim has no attempt to withdraw.

**Hub acknowledgement (3).** Stop issuing old intents. Project a newer withdrawal revision for each allocation that could have emitted a source. The hub serializes withdrawal with local writes, deletes the owned Service with UID and resource-version preconditions and checks absence by direct API read. Retry after restart or uncertain writes. Acknowledge `Withdrawn` with hub UID, observed generation, withdrawal revision and Service UID when observed.

Deliver withdrawal feedback even during deletion while the public finalizer is held. Every finalizer-removal path requires the matching acknowledgement for previous intent. A missing hub or hub ExternalIP holds the finalizer, claim and history and exposes the pending withdrawal in diagnostics. Persist acknowledgement and history before freeing the claim or asking Fabric to release the address. The hub finalizer also checks Service absence and attachment/NAT guards. Disablement keeps addresses and attachments. Release without prior publication intent follows the normal IP path. [Existing allocation deletion paths](https://github.com/osac-project/osac/blob/435bd4a20947aac9ba955910d81308979217afe0/fulfillment-service/internal/controllers/externalip/external_ip_reconciler_function.go#L259-L296)

**Domain moves (4).** Serialize disabling the tenant with publication intent issuance. Before clearing or changing the domain, or re-enabling, check matching acknowledgements and released claims for every affected attempt, including concurrent releases. Missing, unreadable or stale feedback returns `FailedPrecondition`. The assignment stays in place. No acknowledgement is due for a never-issued intent. Disjoint names can proceed after local withdrawal while the previous writer retains authorized access for DNS cleanup.

Before another writer can reuse any A or TXT name in the same view, delete the former registration after verified retirement. Compare proposed names with live and archived attempts at selection, enablement and again in the claim/intent transaction. Serialize with scope and retirement changes on the authority/view before locking allocation names in stable order, including names without existing rows. Reject a blocked selection. A later allocation keeps its IP with `NameConflict` and retries after retirement. Infrastructure diagnostics identify the blocking writer. If other tenants keep a registration active, retain its writer or choose a disjoint suffix.

**Retirement (5).** Close the used domain. Disable naming for all assigned tenants, acknowledge their withdrawals, then clear or move their assignments. Read `status.cleanup_revision` and all live and archived entries for that domain. Retain authorized cleanup access. Verify these conditions before attestation:

- Each issuing replica completed a pass on a post-withdrawal snapshot excluding the old sources, or was stopped or blocked from issuing stale writes, including after restart.
- Previously sent requests have terminal outcomes. Clean up late writes. An empty DNS answer, timeout or current revision alone cannot establish settlement.
- In the intended view each former A and TXT is absent or belongs to the legitimate successor with its expected address and source. Unrelated registrations can continue if their writes are isolated.

Submit the checked revision and reference to settlement and DNS evidence in a version-locked domain Update. Under the domain lock, verify registration version, cleanup revision and drained references. Stamp exactly those entries with actor, time and evidence, atomically. Stale version returns `Aborted`. Outstanding use returns `FailedPrecondition`. Re-read the domain after paging, and read the saved acknowledgement after a lost reply.

Serialize deletion and changes to membership or evidence under that same lock. Each material change advances the cleanup revision, even after archival. Unchanged entries retain verification across archival. Changed entries require fresh evidence. A used domain must be closed, drained and verified for deletion. An unused, unreferenced registration may be deleted directly. Deletion wakes waiting allocations. Backend deletion requires zero domain references. Treat changing a hosted zone’s provider ID as removing its old destination. Serialize zone removal and backend retirement with registration and cleanup checks. Reject changes that strand active or unverified historical entries. Only after verified cleanup or handoff may OSAC delete its backend, publisher and projected Secret and the infrastructure admin revoke last access. Another publisher’s presence or TXT owner ID cannot supply this evidence. [Infoblox retirement procedure](operations.md#verify-infoblox-retirement)

**Feedback (6).** Match the current hub ExternalIP UID, generation and DNS intent revision. Compare allocation version on write. A replacement UID invalidates old feedback even at the same generation. Use intent revisions and resource-version preconditions on hub writes. On conflict or UID change reread durable intent before retrying. Delayed withdrawal cannot change a successor’s claim or Service.

### Security Considerations

The installer enforces admission on the reserved publisher label across all namespaces watched, before activation. Restrict writes to selected Services to the trusted OSAC controller. Admission also permits the authenticated garbage collector to delete its owned child on parent deletion. Check old and new labels on update. Inventory preexisting matches against trusted allocations before activating or widening a publisher. Derive protected labels and annotations from system intent. Identify other hub publishers that could select these sources and block new enablement until the overlap is resolved. If another Service publisher can select OSAC sources, its OpenShift owner adds the following requirement to its existing `spec.source.labelFilter.matchExpressions`. This excludes every Service carrying the reserved key. Ordinary Services still have to match that publisher’s other selectors. OSAC alerts the admin on later drift. The admin coordinates writers outside the hub inventory with the responsible DNS teams.

```yaml
# Additional matchExpressions entry on an overlapping non-OSAC publisher
- key: osac.openshift.io/dns-publisher
  operator: DoesNotExist
```

### Failure Handling and Recovery

| Failure | Recovery | Visible outcome |
|---|---|---|
| Valid ExternalIP name exceeds 48 characters | Skip publication and keep the reservation usable. | The tenant sees **DNS name too long**, the limit and the IPv4. |
| ExternalIP name starts with a reserved prefix | Explain which prefix prevents ExternalIP DNS publication. | The Tenant User sees the reason and can use the allocation by IP. |
| Local claim conflict or Service submission failure | Retry when the claim or hub becomes available. | The Tenant User sees the proposed name and DNS failure reason. The IP remains usable. The Cloud Infrastructure Admin sees the hub cause in OSAC diagnostics. |
| Publisher or domain configuration becomes unavailable, or the DNS provider rejects a submitted name | Preserve source intent and cleanup. The Cloud Infrastructure Admin repairs the backend through OSAC or investigates a foreign record with the team managing the zone. | OSAC reports shared hub health in infrastructure diagnostics. A submitted allocation can remain at Publication requested. |
| Source deletion or former-zone access fails | Retry local deletion, retain old destination and writer. | The Cloud Infrastructure Admin sees the failed local step or outstanding DNS verification in OSAC. Acknowledged hub withdrawal gates IP release and domain changes. Authoritative cleanup may outlast both. |
| The hub is temporarily unreachable during withdrawal | Retry against the existing hub ExternalIP when connectivity returns. | The withdrawal stays pending until Fulfillment records the matching acknowledgement. |
| The hub ExternalIP is permanently lost before acknowledging withdrawal | OSAC 0.6 has no supported release path for this case. Follow the escalation in Support Procedures. | Fulfillment retains the finalizer, FQDN claim and cleanup history indefinitely. Fabric address release and planned hub decommission remain blocked. |
| Claim holder releases | Withdraw its source and recheck contenders. | A waiting allocation retries its original FQDN. |

### RBAC / Tenancy

Enforce tenant scope on resource reads before filtering. Tenant Users see their authorized allocations. Tenant Admins read their own tenant’s setting and suffix through an authorized tenant-scoped read without broad `Tenants/Get`. The Cloud Provider Admin edits Tenant. The Cloud Infrastructure Admin manages infrastructure backends, credential references and domains and searches DNS history. Provider-only reasons, former owners and archived entries stay off tenant-facing results. For backend writes, authorize the caller and each referenced platform credential for DNS use. Reject tenant or unrelated credentials and arbitrary target Secrets. Scope hub Secret permissions to the Operator namespace and use admission and ownership checks to protect unrelated Secrets and cluster-scoped publishers. Tenant allocations retain their trusted tenant and owner annotations.

### Observability and Monitoring

Correlate allocation ID, hub UID/generation, publisher and Service identity in structured logs. Expose which local step failed and its observation time. Keep provider credentials and raw provider errors out of tenant results.

Count source submission and deletion failures and transitions into claim conflict. Report the count and oldest age of pending local submissions and withdrawals from their original request time. A source at `Publication requested` has completed local submission. Infrastructure reads and logs expose the applied credential revision and the age and blocker of a pending scope change. In diagnostics distinguish failed local deletion, local withdrawal awaiting DNS verification, and a DNS check recorded by the Cloud Infrastructure Admin.

### Scale

Enabling a tenant considers its eligible IPv4 allocations. Changes to writer bounds and retirement serialize on the affected authority/view. Retirement pages through the domain’s live and archived attempts and rechecks the cleanup revision. These boundaries identify where to measure contention and cleanup backlog.

### Risks and Mitigations

Old authoritative answers can direct clients to a reassigned address during an outage. Cached answers can persist until their TTL expires after deletion. Document both windows. Service removal precedes address release. An outage can extend the authoritative window beyond the publisher’s next reconciliation. With a pool shared across tenants, the retired name can therefore direct a client to a different tenant.

Releasing an independent reservation and later reserving the same name in the same project and domain can reproduce its FQDN. An allocator that selects the first free address can also return its just-released IPv4. Recreating a same-named workload gets a new workload UUID and therefore a different automatic FQDN. Reattaching a surviving reservation keeps its existing Service. [Netris address selection](https://github.com/osac-project/osac/blob/cb8e5da9d3140762fab258f2ca4095f5c4443f69/osac-aap/collections/ansible_collections/osac/templates/roles/netris/tasks/create_external_ip.yaml#L2-L5)

The publisher in 1.3.12 polls every 60 seconds by default. If the old Service disappears and its replacement appears between polls, or while DNS writes are unavailable, the old records can survive the handoff. In a BIND9 check with the pinned publisher and the same FQDN and IPv4, the A record stayed correct while the ownership TXT still named the retired Service after three reconciliations. When the publisher removed the old records first, the TXT named the replacement. Qualify the final address and ownership together. [Publisher defaults](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L329-L332) · [Publisher update logic](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

In a local BIND9 check, the planner, TXT registry and RFC 2136 provider from upstream PR #6833 received simulated Kubernetes source records. With the same FQDN, IPv4 and publisher ID, the ownership TXT changed to the replacement source for both a Service-to-Service handoff and a Service-to-`DNSEndpoint` handoff. Disabling only the resource-label comparison reproduced the stale TXT for the Service replacement. This handoff is a release qualification gate. The selected supported Red Hat build must pass both BIND9 timings and the delayed replacement in the intended Infoblox view before the offering qualifies for same-name/same-IP replacement. [Tested upstream commit](https://github.com/kubernetes-sigs/external-dns/pull/6833/commits/a6d0e428edfca95fd6e4067ba12182eaa89e1eff)

### Drawbacks

On the evaluated build, runtime source withdrawal cannot confirm authoritative removal. Safely retiring the last writer for previously used domains requires the Cloud Infrastructure Admin to obtain authoritative DNS evidence and record it in OSAC.

## Alternatives (Not Implemented)

- A direct OSAC provider client would require DNS-provider networking and record-management logic in addition to the publisher.
- An address-based label follows the IPv4 into its next allocation. A workload-derived label changes the meaning of a movable reservation and can compete with an independently reserved name. Reusing the ExternalIP resource name keeps the full automatic identifier and lets tenants name manual reservations.
- An unreleased upstream controller adds a separate support dependency.
- Delegating a child zone to CoreDNS moves authoritative records away from Infoblox in the initial deployment.

## Open Questions

None for the 0.6 design. Release qualification is tracked in [Graduation Criteria](#graduation-criteria).

## Test Plan

The test runner queries DNS independently of the status available to tenants.

### Unit Tests

Unit suites cover label construction and eligibility, stale feedback and console rendering with a mock transport. [Suite and dependency matrix](testplan.md#execution-matrix)

### Integration Tests

Use PostgreSQL for concurrent allocation claims and infrastructure configuration changes. Run installed controllers for real Service-to-Fulfillment feedback and withdrawal. Envtest and Kind cover Service writes, admission and garbage collection. BIND9 CI must pass both replacement timings. On OpenShift, exercise subscription ownership, bootstrap, upgrade and guarded uninstall. Equivalent effective configurations may reuse qualification evidence. [Execution matrix](testplan.md#execution-matrix) · [Installer lifecycle](testplan.md#openshift-installer-lifecycle)

### E2E Tests

QE verifies credential rotation, the supported External DNS Operator’s publication for each allocation mode and replacement ownership in the intended Infoblox view. ExternalIP-only qualification has no CaaS dependency. TC-D3-03 separately qualifies disjoint permissions and both writers’ independent lifecycles in one Route 53 zone. [Coexistence cases](testplan.md#d3--coexistence-and-ownership) · [Infoblox qualification](testplan.md#d6--release-qualification-in-a-private-zone)

## Graduation Criteria

**Runtime status (D5).** Verify that all three interfaces show `Publication requested` after submission, including when DNS publication succeeds and when a provider-only failure is invisible to OSAC. Verify that an overlong or reserved label leaves the FQDN empty and exposes its specific reason and the IPv4. An actual OSAC-known conflict shows the proposed FQDN. Verify submission failures against their observed reasons.

**Release qualification (D6).** QE records the selected GA Operator and operand digests, the private Infoblox view and the permitted outside client’s resolver. With only ExternalIP naming enabled, verify the exact IPv4, ownership TXT, outside resolution and cleanup for a detached reservation and automatic VM and standalone bare-metal allocations. Record customer-visible status separately for each. Include the foreign-record controls in TC-D5-03. Verify that an ownership TXT left without an A record survives submission and release. Document the qualified configurations.

**Replacement ownership.** Exercise both handoff timings in BIND9 CI and the delayed replacement in the selected Infoblox view. Before restoring the publisher’s DNS access, QE verifies that the replacement is the only selected source for the reused name and that the authoritative TXT still identifies the retired Service. Record evidence that the first successful pass after access returns sees the replacement. An unverified timing blocks qualification. If any required ownership TXT is missing, still identifies the retired Service, or contains an unexpected ownership value at the deadline, the configuration fails the handoff even if the IPv4 is correct. Qualification under D4 requires a supported fix and a passing rerun for that configuration.

**Shared-pool rollout.** For pools that can reassign an IPv4 across tenants, the Cloud Provider Admin and Cloud Infrastructure Admin record the offering’s acceptance of both stale-answer windows before enabling naming. A passing same-name ownership handoff demonstrates eventual DNS correctness and leaves both windows possible. If the offering cannot accept cross-tenant reuse, use a verified pool or allocation policy that prevents it, or leave naming disabled for that offering. This decision introduces no change to Fabric allocation or release.

**0.6 release decision.** QE records the Operator and operand digests, provider configuration, view and results used for the offering. A failed, blocked or unrun handoff keeps ExternalIP naming disabled for that production configuration. If no supported combination qualifies, withhold ExternalIP naming from 0.6 production offerings. The rest of OSAC can ship. A narrower offering requires an explicit Feature-owner scope decision and qualification of the revised scope. The Cloud Infrastructure Admin opens the production registration after reviewing candidate qualification and site evidence. On enablement Fulfillment enforces that recorded decision, local admission and the current publisher rollout. The DNS team and QE perform authoritative checks independently. The subscription owner follows the [upgrade procedure](operations.md#upgrade-or-recover-a-publisher) before promoting a build.

## Upgrade / Downgrade Strategy

The Cloud Infrastructure Admin rolls out additive storage, the hub DNSBackend CRD and controller, protected credential projection, hub ExternalIP fields, admission and RBAC before the Cloud Provider Admin enables naming for tenants. Existing tenants start disabled. Enablement reconciles eligible existing allocations from their stored ExternalIP names. Before removing support, the Cloud Infrastructure Admin follows the domain retirement procedure in guard rail 5 while the last writer still has access.

### Changes to shared DNS configuration

Apply the [coexistence rule](#coexistence-with-caas) on install, upgrade, direct backend/domain administration and rollback. The Cloud Infrastructure Admin follows the [configuration and drift procedure](operations.md#configure-shared-dns-write-scopes) when credentials, provider rights, template settings, delegations or the DNS view change.

The subscription owner stages each Operator or operand change against the site’s qualification record. The subscription owner alerts the Cloud Infrastructure Admin to close affected registrations on an unexpected build or TXT convention. Keep the writer and cleanup access until its prior writes settle and every possible marker is verified. Reopen only on a qualified configuration. On a shared subscription, the OpenShift platform team owns the upgrade policy. [Planned upgrades and unexpected builds](operations.md#upgrade-or-recover-a-publisher)

A future Red Hat External DNS Operator release could support a `DNSEndpoint` source and expose the upstream status conditions on that object. Source support alone enables a different way to request publication. With status support, OSAC could also show whether the publisher accepted the request and whether its reconciliation succeeded, failed or filtered the name. Match the observation to the current allocation, source UID, observed generation and publisher. A failure can apply to a batch, so expose a tenant-safe reason. A current `Ready=True / Programmed` is the publisher’s result. Use `Published` only with the ownership, address and view evidence specified in D5. Before switching live Services, qualify the handoff in BIND9 and the intended Infoblox view. The final A record must match the allocation and the TXT must identify the new source. A supported OSAC backend controller upgrade would coordinate the source change for its managed publisher. Protect the new objects and allow one status writer per endpoint. Qualify migration and rollback with the same TXT owner ID and the active source identity. [Red Hat source request](https://redhat.atlassian.net/browse/RFE-8112) · [Upstream condition semantics](https://github.com/kubernetes-sigs/external-dns/blob/a18afed503e7770361d437251423619626e1217b/docs/sources/crd.md) · [Proposed ownership fix](https://github.com/kubernetes-sigs/external-dns/pull/6833)

A separate Operator request covers a supported record-type-aware TXT prefix and migration of existing ownership records. The evaluated operand can generate a single typed marker for a fresh A record with `external-dns-%{record_type}-`. Existing zones can contain legacy and typed markers. Relax the OSAC prefix rules only after qualifying the supported behavior and migration, including foreign ownership and rollback. [RFE-10257](https://redhat.atlassian.net/browse/RFE-10257)

## Version Skew Strategy

Enable publication only after Fulfillment and the hub controller support backend projection, condition feedback and the new ExternalIP fields. Older clients continue to read ordinary allocation data. New clients show DNS information as unavailable on older servers.

## Support Procedures

For a name that does not resolve, support traces the allocation to its Service, publisher, authoritative view and client resolver. [Name-resolution procedure](operations.md#investigate-a-name-that-does-not-resolve)

For a blocked domain move, the Cloud Provider Admin reads the tenant’s cleanup state. The Cloud Infrastructure Admin uses live and archived allocation history to identify the outstanding withdrawal or former writer. [Domain move diagnostics](operations.md#investigate-a-domain-move)

Before retirement, the Cloud Infrastructure Admin and DNS team establish terminal outcomes for old writes and verify final records in the intended view. Missing evidence keeps the writer and its access in place. [Infoblox evidence and escalation](operations.md#verify-infoblox-retirement)

Before deregistering the hub, drain tenant assignments, addresses and ExternalIP DNS writers while the hub is reachable. A permanently lost hub ExternalIP with an outstanding withdrawal blocks address release and planned decommission indefinitely. [Hub drain and escalation](operations.md#decommission-the-networking-hub)


## Infrastructure Needed

For release qualification, the Cloud Infrastructure Admin arranges an isolated Infoblox zone, restricted publisher credentials and an authorized external test client for QE. Version 1.3.12 uses the grid's default view. An OSAC domain registration cannot select a different view. QE verifies the actual view in the lab. The Cloud Infrastructure Admin verifies the intended view with the DNS team when onboarding the offering. [Named-view limitation](https://access.redhat.com/solutions/7148259)

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ cb8e5da9d
Final: revise @ design 0.17.0 - 88d2544, workspace main @ a0d2ed385

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"a0d2ed385","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":378,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","respond","revise","respond","revise","revise","respond","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","respond","revise","respond","respond","respond","respond","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
