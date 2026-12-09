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

OSAC proposes DNS names such as `build-07.ext-k4m7s.access.example.com` for external IPv4 reservations. The first label comes from the reservation name, or from the VM or standalone bare-metal instance name for an automatic allocation. The project token distinguishes tenants and projects. The Cloud Infrastructure Admin registers publication domains. The Cloud Provider Admin enables naming per tenant and chooses its suffix.

A name follows its reservation across detach and reattach. On enablement, the oldest eligible allocation gets first claim to a free name, with the immutable ID breaking ties. While naming is on, a later claimant keeps its IPv4 and waits. After disablement withdraws the sources, OSAC releases the claims.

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

[Transaction and withdrawal rules](#transaction-and-withdrawal-rules) · [Shared-authority enrollment](#shared-authority-enrollment)

### Workflow Description

The tenant setting covers eligible existing and new reservations, including detached, privately routed and internet-routable addresses. Fulfillment selects the name and stores the claim. The hub controller creates its Service and reports submission status. Users read that status through the UI, CLI or API. Release, disablement and domain changes withdraw the source. The infrastructure admin can trace attempts after the allocation leaves inventory.

#### Coexistence with CaaS

The CaaS installer settings (`DNS_CLASS` and `DNS_ZONE`) select the DNS driver and zone used by Ansible Automation Platform (AAP) jobs. For automatic endpoints, ClusterOrder owns `api.<cluster>.<base>` and `api-int.<cluster>.<base>` at the cluster API address, and `*.apps.<cluster>.<base>` at the ingress address. It holds the automatic endpoint attachment through required DNS cleanup. ExternalIP naming uses its registered domain and DNSBackend. Rotating a backend credential in OSAC updates only its ExternalIP publisher. CaaS retains its own installer/AAP settings and credentials for 0.6. Fulfillment identifies both automatic cluster allocations from system-set owner kind, owner ID and endpoint (`api` or `ingress`) and excludes them from ExternalIP publication. [CaaS DNS configuration](https://github.com/osac-project/osac/blob/faf6729fafd48e7111ed19647559aa9da47c45bb/osac-installer/docs/dns-backend.md) · [CaaS endpoint ownership and cleanup](../OSAC-2281-local-dns-backend-bind/design.md#endpoint-jobs-and-record-ownership)

**Two writers in one zone.** In the same `example.com` zone and view, ExternalIP can write `build-07.ext-k4m7s.access.example.com` while CaaS writes `api.dev.clusters.example.com` and `*.apps.dev.clusters.example.com`. All reservation addresses and ownership TXT names stay under `access.example.com`. All cluster names in this configuration stay under `clusters.example.com`. An ExternalIP suffix of `apps.dev.clusters.example.com` would put reservations inside the cluster’s ingress wildcard subtree and could change the answer clients receive. [DNS wildcard matching](https://www.rfc-editor.org/rfc/rfc4592#section-3.3.3)

Two in-tree templates, `ocp_4_20_small_nico` and `ocp_ci_small`, can write DNS from their Ansible external-access steps without asking ClusterOrder for a grant. Before sharing an authority, the Cloud Infrastructure Admin inventories all enabled template writers, their effective base domains and overrides with the DNS team. Their configuration or DNS permissions must confine future writes to the declared subtrees. An empty DNS lookup cannot establish those bounds. [Template callers](../OSAC-2281-local-dns-backend-bind/design.md#endpoint-jobs-and-record-ownership) · [NICo writes](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-aap/collections/ansible_collections/nico/steps/roles/external_access/tasks/create.yaml#L50-L69) · [CI template](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-aap/collections/ansible_collections/osac/templates/roles/ocp_ci_small/tasks/install.yaml#L10-L12)

For an enrolled hub the admin supplies the authority/view ID and the verified template subtrees through the installer (IC-8). Fulfillment stores the effective bounds per hub and authority/view and compares a registration’s normalized suffix with every such subtree at DNS label boundaries. Equal names or either suffix containing the other bar the registration from opening. Unknown bounds keep it closed. Sibling subtrees can share the zone. Opening a registration, changing the bounds or expanding a backend uses the same authority lock. Reject a conflicting change with `FailedPrecondition` and preserve the active configuration. New template bounds must also clear prior ExternalIP attempts under the retirement rules below. Narrowing declared bounds requires verified template cleanup. Apply this check on assignment and enablement as well. The admin coordinates other writers outside OSAC with their owners. Before changing a template or its permissions, follow the rollout sequence below. [CaaS DNS configuration](../OSAC-1050-dns-api/README.md)

**Overlap with ClusterOrder.** Both paths take the PostgreSQL authority/view lock, check the A and every expected ownership TXT against canonical CaaS names at label boundaries, then commit before unlocking. The first committed intent wins. The API pair is indivisible. Ingress covers the wildcard, subtree and its root. A losing allocation keeps its IP with `NameConflict`. A losing ClusterOrder reports the overlap, retries and starts no publish or cleanup job. Disjoint names proceed after commit.

After deriving the HostedCluster name and base domain, ClusterOrder requests a grant before arming cleanup or launching either AAP job. Serialize launch with cancellation and reread the order and versioned grant before each dispatch. Retain the grant while a job is running or its launch outcome is unknown. After restart or a lost reply, the same owner can reread it. Release only the matching UID, endpoint and revision after confirmed removal or proof that dispatch stopped before any launch. Apply former-writer retirement to previous ExternalIP attempts, including archives. Neither writer needs the other’s provider credentials. [API dispatch](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/osac-operator/internal/controller/clusterorder_networking.go#L414) · [Ingress dispatch](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/osac-operator/internal/controller/clusterorder_networking.go#L470)

A deleting Cluster rejects new grants and retains its finalizer while either endpoint grant exists. Serialize acquisition with the deletion check. Use a fresh Cluster version and retry stale updates on every finalization path, including missing orders or decommissioned hubs. Continue eligible cleanup while waiting. Missing objects or disabled provisioning cannot confirm DNS removal. Without a grant, deletion proceeds normally. [Cluster finalization](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/internal/controllers/cluster/cluster_reconciler_function.go#L618-L673)

### API Extensions

Public interfaces below use the REST prefix `/api/fulfillment/v1` and the corresponding gRPC services. IC-9 uses the private API. The assigned hub handles routine endpoint intent, and the restricted infrastructure recovery path handles stranded grants. The backend and domain resources use the Fulfillment envelope: server-assigned `string id`, shared `Metadata metadata`, a typed `spec` and an output-only typed `status`. Backend and domain records have system scope and no tenant or project owner. A domain references its backend by ID. Deletion follows the explicit retirement checks below.

| ID | Interface and behavior | Decision |
|---|---|---|
| IC-1 | Infrastructure-only `DNSBackends` and `DNSPublicationDomains` expose Create/Get/List/Update/Delete at `/dns_backends` and `/dns_publication_domains`. A backend owns a dedicated publisher. Its registrations bind zone and suffix. The existing Secrets API adds a DNS credential type and a private backend-scoped resolver. See the enrollment and retirement operations below. | D1, D3, D4, D6 |
| IC-2 | `Tenants` create/update sets `spec.dns.external_ip.enabled` and `dns_publication_domain_id`. Authorized reads include `status.dns.external_ip.assigned_suffix`, even without allocations. Settings editors also receive cleanup state and can use `Tenants/ListAssignableDNSDomains`. | D1, D4, D5 |
| IC-3 | `ExternalIPs/Get` and `List` expose optional `status.fqdn` and a typed `DNS_REQUESTED` condition. Completed disablement returns False/Disabled without an FQDN. InvalidDNSLabel and ReservedDNSPrefix also return False without an FQDN. Address and attachment remain readable. | D1–D6 |
| IC-4 | Extend existing hub ExternalIP spec, status and feedback. Its controller watches the DNS Services it manages. One allocation-specific Service carries the selected name and IPv4. | D1–D6 |
| IC-5 | Extend `ExternalIPs/List` and `Get` for infrastructure diagnostics, including released allocations and former destinations. History is stored with the allocation and copied to its existing archive. | D4, D5 |
| IC-6 | The CLI displays allocation status, edits tenant settings and manages backends, credentials and domains. The infrastructure admin operates enrollment. The diagnostics grant permits filtering live and archived history. | D1–D6 |
| IC-7 | Add names and status to External IPs, External IP DNS naming controls to tenant details, and backend and domain management and cleanup diagnostics to provider administration. | D1, D2, D4–D6 |
| IC-8 | Installer and Enclave Wizard offer optional Operator installation, first-install backend/domain seeds, the hub and dispatcher binding, and template subtrees. OSAC owns subsequent dedicated publisher configuration for either subscription owner. [Binding and admission](#shared-authority-enrollment) | D1, D3, D6 |
| IC-9 | The enrolled CaaS dispatcher uses private `Clusters/Update` and `Get` for endpoint intent on its assigned hub. Fulfillment checks enrollment and arbitrates with ExternalIP before dispatch. A fresh infrastructure recovery requires verified evidence and a deleting Cluster. Exact replays return the recorded result. [Enrollment](#shared-authority-enrollment) | D3, D4 |

**Domain picker.** `Tenants/ListAssignableDNSDomains` returns paginated open registrations with only `id` and `suffix`. Show IDs for repeated suffixes. Require tenant settings-edit permission or the requested tenant-creation scope. Recheck eligibility on Create/Update. A Tenant Admin can read the assigned suffix before the first allocation without permission to browse alternatives.

**Enablement.** Read settings through the authorized `Tenants/List` projection, or Get where granted. Malformed suffixes return `InvalidArgument`. On Create and Update, require an open registration, backend authorization for zone and suffix, enforced admission, a running Red Hat Operator and a completed publisher rollout. An unavailable check returns actionable `FailedPrecondition`. Later outages preserve intent, cleanup and IP use.

**Tenant updates.** Mask writable leaves individually. Honor field presence on maskless updates. Reject whole-block and output-only masks. Explicit false preserves the assigned domain. Once disabled with hub withdrawal acknowledged, masking an unset `spec.dns.external_ip.dns_publication_domain_id` clears the assignment and displayed suffix. Tenant deletion removes settings. Infrastructure diagnostics retain history by tenant/allocation ID and protect the last writer until verified retirement.

**Cleanup visibility.** On an authorized Tenant read, expose the optional, output-only `status.dns.external_ip.cleanup_state` only to callers with settings-edit access for that tenant. Include its live and archived attempts. Derive the value from the same revisions, claim releases and evidence used for moves and retirement.

| Tenant cleanup state | Evidence |
|---|---|
| `WAITING_FOR_WITHDRAWAL` | A required local withdrawal acknowledgement or claim release is outstanding. |
| `AWAITING_DNS_VERIFICATION` | Local withdrawal is complete. A former attempt still lacks current verification. This can persist after records disappear and a disjoint move succeeds. |
| `NO_OUTSTANDING_WORK` | No attempts await either step. A current acknowledgement on a closed, drained registration clears its entries before registration deletion. |

Clients treat missing or unreadable state as unknown. Only the closed registration’s retirement acknowledgement records verification in 0.6.

Update checks the requested destination. A writer that must retire first returns tenant-safe `FailedPrecondition/InfrastructureActionRequired`. Keep the assignment and direct the editor to the Cloud Infrastructure Admin. Only infrastructure diagnostics identify the writer, other tenants or individual archived records.

#### Proposed resource fields

| Resource | Fields and types | Ownership and validation |
|---|---|---|
| IC-1 · public `DNSBackend` | `DNSBackendSpec` contains immutable `string authority_view_id`, a typed provider configuration (oneof), `repeated DNSHostedZone zones` and optional `string credential_secret_id`. Each zone contains `string zone` and `string provider_zone_id`. Infoblox settings include `string grid_host`, `uint32 wapi_port` and `string wapi_version`. AWS uses its own provider variant. `DNSBackendStatus` exposes the derived `string writer_id`, `conditions` including `Available`, `int64 observed_generation` and `string applied_credential_revision` (opaque). | The Cloud Infrastructure Admin supplies 1–10 distinct authorized zones and a system credential ID when the provider requires one. Validate the selected provider and its required settings before projection. OSAC assigns a stable writer ID unique across installations sharing the zone/view. A change of authority or writer requires a new backend. |
| IC-1 · public `DNSPublicationDomain` | `DNSPublicationDomainSpec` requires immutable strings `backend_id`, `zone` and `suffix`. It also carries the closure and retirement fields below. `DNSPublicationDomainStatus` reports the cleanup revision. | The zone identifies a hosted or delegated zone permitted by the backend. The normalized suffix must equal or lie beneath it at a label boundary. Backends targeting the same DNS namespace share its authority/view ID. |
| IC-1 · retirement on the same resource | `spec.closed: optional bool` defaults to true on Create. Fulfillment persists the effective value. An explicit false opens the registration. An Update that omits this field preserves its value. A mask selecting this field without a value returns `InvalidArgument`. `spec.retirement_acknowledgement` contains `cleanup_revision: uint64` and `evidence_ref: string`. `status.cleanup_revision: uint64` identifies the domain’s current cleanup evidence. | The Cloud Infrastructure Admin may close a used registration and attest to its checked history. The service records the authenticated actor, time, evidence reference and verified revision as output-only evidence retrievable with the allocation history. See guard rail 5. |
| IC-4 · existing hub ExternalIP | Spec includes FQDN, IPv4, backend/destination and monotonically increasing `dns_intent_revision`. `DNSRequested` on the hub carries `observedGeneration`, reason and transition time. Feedback identifies the hub UID, observed DNS revision and source namespace/name/UID when known. | Match the current hub UID, projected generation and intent revision. A replacement can restart at generation one. Fulfillment applies feedback with an optimistic version check. |
| IC-5 · allocation history | Identify each destination attempt by allocation ID and publication revision. Snapshot tenant, domain and backend IDs, authority/view, zone, FQDN, emitted ownership TXT names, writer identity, expected Service namespace/name and observed UID when available, last requested and observed timestamps, withdrawal outcome and safe reason for each attempted destination. | `ExternalIPs/List` accepts an infrastructure-only `dns_history_filter` for backend ID, domain ID, tenant, zone and FQDN plus `include_archived`. `Get` may include an archived allocation by ID with the same authorization. Match all filters on the same history entry. Default tenant reads expose only ordinary live allocation fields. |
| IC-1 · hub DNSBackend | One new cluster-scoped OSAC CRD projects backend ID, desired configuration, credential reference and revision to the networking hub. A private Fulfillment read resolves that backend’s bound credential for its assigned hub. | Fulfillment owns projection and receives backend feedback. The OSAC backend controller maintains its Red Hat `ExternalDNS` and dedicated namespaced Secret. |
| IC-1/6 · shared-authority enrollment | The proposed infrastructure-only `DNSAuthorityEnrollment` service exposes `Begin`, `Get`, `Record` and `Resume`, keyed by the canonical `authority_view_id`. The corresponding CLI is `osac dns enrollment ACTION <authority-view-id>`. Fulfillment stores one system-scoped PostgreSQL record per authority/view with phase (`Paused` or `Active`), revision, optional hub and dispatcher identity binding, inventory by writer, and evidence references. `Get` returns current progress and the items blocking resume. | All four operations require the infrastructure enrollment grant. Authorize before looking up the authority or returning its inventory, evidence or blockers. Other callers receive `PermissionDenied`. On a configured shared authority, a missing binding or decision blocks new grants and dispatch. Authorized `Record` and `Resume` require a binding and the revision returned by `Get`. Fulfillment records the authenticated actor and time, rejects a stale revision with `Aborted`, and checks readiness under the authority lock. See [shared-authority enrollment](#shared-authority-enrollment). |
| IC-9 · private Cluster endpoint DNS intent | An endpoint-specific private update identifies the Cluster, order UID, endpoint (`api` or `ingress`), revision, HostedCluster name and base domain. For dispatcher reads, changes and releases of DNS grants, Fulfillment checks the order’s hub and the authority/view’s enrolled OAuth client. Validate the token issuer, Fulfillment audience and service-account identity, including its client ID, before exposing or mutating a grant. It derives the exact names or subtree and persists the grant in the same transaction as the versioned update. | Return the committed grant on success, `FailedPrecondition` on overlap, `Aborted` on a stale version and `PermissionDenied` for a different hub or client, including another client on the same hub. Ordinary private Cluster reads omit grant data for callers without grant access. Reread after an uncertain response. Mask updates to the relevant endpoint and preserve its durable revision through release. Other status feedback cannot grant or release names. On a deleting Cluster, a separately authorized infrastructure admin may submit a masked recovery update containing the held order UID, endpoint, grant revision, verified outcome (`NeverDispatched` or `RemovedAfterFencing`) and a nonempty evidence reference. Authorize the caller first. For an exact replay, return the recorded recovery result even after archival, before requiring a live Cluster or its current version. Match Cluster ID, held order UID, endpoint, grant revision, outcome and evidence reference. A fresh decision requires a live deleting Cluster and its current version. Atomically record the result, actor, time and reference with the grant release. A replay leaves later grants and the audit entry untouched. Exclude these fields from the public API. |
| IC-8 · Helm and Wizard | `externalDNS.enabled` defaults to false. When enabled, `externalDNS.channel` selects the subscription stream and the installer creates the subscription with manual InstallPlan approval. Optional `networking.dns.backends` and `networking.dns.domains` seed OSAC resources. For sharing, `networking.dns.caasAuthorityViewId` identifies the authority/view. The installer provisions or references a dedicated dispatcher OAuth client and wires a namespaced Secret reference, `networking.dns.caasDispatcherCredentialsSecretRef`, only into the enrolled ClusterOrder workload and its replicas. Require the reference when sharing. Keep secret values out of Helm and Wizard settings. Register its expected issuer, audience and client identity with the hub binding. [Enrollment rules](#shared-authority-enrollment) Alongside it, `networking.dns.caasTemplateDNSSubtrees` is an optional list of normalized DNS suffixes. Omitted means unverified. An explicit empty list attests that no enabled template writes directly there. Preserve that distinction from Wizard through Helm to Fulfillment. Apply binding and subtree changes on each upgrade, independently of first-install backend/domain seeding. | On an empty installation leave both seed lists empty. A staged first install can supply references to existing protected OSAC Secrets. Retry incomplete seeding idempotently. After completion, upgrades skip seeding, including objects deliberately deleted through OSAC. |

## UX Alignment

Read DNS publication independently of attachment state in the External IPs table and details. Use Fulfillment’s FQDN and tenant-safe status reason across the UI, CLI and API. For a conflict, identify the proposed name and offer the IPv4. For an invalid label or reserved prefix, leave the name empty and keep the IPv4 usable. For a reserved prefix, show “DNS name unavailable: reserved prefix” and identify the prefix. On an attached VM, label the field **External IP DNS name** to distinguish it from internal DNS.

Tenant Admins can see the assigned suffix before the first allocation and while naming is disabled. Cloud Provider Admins select from assignable domains, see the tenant cleanup summary and get an infrastructure contact for a blocked move or an empty picker. The infrastructure admin manages backends, credential references, registrations and filtered diagnostics. The UI uses its pinned generated public bindings. [UX handoff and acceptance criteria](https://github.com/osac-project/enhancement-proposals/blob/6c15f7005a0d7b76255a41bb72ad05fc7cddc5e0/enhancements/OSAC-6156-externalip-dns-networking/handoff.md#state-matrix) · [UX task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI task](https://redhat.atlassian.net/browse/OSAC-8573) · [Existing allocation hook](https://github.com/osac-project/osac/blob/cb8e5da9d/osac-ui/libs/ui-components/src/api/v1/external-ip-data.ts)

### Implementation Details/Notes/Constraints

| Change | Owning paths in the OSAC repository |
|---|---|
| DNSBackend and DNSPublicationDomain APIs, additive Tenant and ExternalIP fields, Project token, hub DNS intent and feedback, private Cluster endpoint intent | `proto/private/osac/private/v1/`, public contracts where applicable and generated bindings |
| Authorization, protected credential resolution, backend/domain/tenant settings, shared-authority ownership checks, Cluster finalizer and evidence-backed grant recovery, allocation index and history, archive and hub projection | `fulfillment-service/internal/servers/`, `internal/database/migrations/`, `internal/controllers/` |
| Backend CRD and controller, Secret projection, ExternalIP conditions, Service watch, ClusterOrder pre-dispatch check and RBAC | `osac-operator/api/v1alpha1/`, `internal/controller/`, `config/rbac/` |
| CLI commands and console views | `fulfillment-service/internal/cmd/cli/`, `osac-ui/libs/ui-components/src/api/v1/` and `osac-ui/libs/ui-components/src/components/` |
| Optional install, API bootstrap and admission | `osac-installer/charts/`, Helm defaults/schema and deployment docs. Track Enclave plugin schema uptake and Wizard rendering/validation after the installer task. |

**Assign the name.** Use the immutable reservation name or the trusted owning VM or bare-metal instance name. Persist it before its owner disappears. Backfill reads the current stored reservation or workload name and its trusted creator, owner and project metadata. Fulfillment migration 96 already normalizes invalid names on the live allocation and workload tables and resolves duplicates in their resource scopes. DNS uses the resulting name unchanged as input. [Name migration](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/fulfillment-service/internal/database/migrations/96_backfill_resource_names.up.sql#L228-L248) Exclude system NAT reservations and automatic cluster endpoints. Expose ambiguous legacy origins to the Cloud Infrastructure Admin in OSAC diagnostics. In 0.6 an automatic allocation keeps its resource name `auto-eip-<owner-id>`. Its DNS label comes from the instance name. A VM or standalone bare-metal instance and an independent ExternalIP reservation may share a name in the same project. Both can be created with naming on or off. When naming is enabled, D2 resolves competition for the FQDN. To use an existing reservation, create the VM or standalone bare-metal instance with automatic external allocation off. Attach the reservation separately after endpoint readiness. A detached eligible reservation can already publish.

Use `<readable>.ext-<scope>.<suffix>`. On first use, Fulfillment generates five random lowercase base32 characters and stores a system-assigned, read-only token on the corresponding Project, including the tenant’s root Project. Five characters give 33,554,432 possible tokens. Serialize first assignment on the Project and enforce deployment-wide uniqueness on assigned tokens. Concurrent allocations reuse the stored value. If another pair already has the candidate token, Fulfillment draws again before assigning any name. Every reservation in the pair reuses the stored token. For example, `build-07.ext-k4m7s.access.example.com` and `payments.ext-k4m7s.access.example.com` share a project. The provider selects the registered suffix. OSAC 0.6 assigns the `ext-<scope>` label automatically.

Because OSAC stores the tenant/project identity separately from the DNS label, a future release could let the Cloud Provider Admin choose a vanity subdomain under the registered suffix. The allocation saves each FQDN and destination it actually submitted, including after project deletion. A later change to a naming policy can use the domain-move procedure to publish a new name and withdraw the saved one.

Before shortening, validate the entire stored input against the existing OSAC rule. It must be 1–63 characters long, contain only lowercase ASCII letters, digits and hyphens, and start and end with a letter or digit. If unexpectedly invalid, leave the allocation and attachments usable by IP. With naming enabled report `False/InvalidDNSLabel`, omit the FQDN and create no claim, new publication attempt or Service for that input. Preserve cleanup for any earlier submission.

The 48-character limit applies to the readable first label. The longer ownership TXT form on 1.3.12 prepends `external-dns-a-` to that label, bringing a 48-character label to the DNS limit of 63. For longer resource names, take the first 37 characters and trim trailing hyphens. Append a hyphen and the first ten lowercase hexadecimal digits of SHA-256 over the full original resource name in UTF-8. Keep the original resource name. At domain registration, validate that the longest complete ownership TXT name fits the DNS wire limit with a 48-character readable label and the nine-character project label. [Operator naming limits](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#length-of-the-domain-name)

**Check the readable label.** With tenant naming enabled, compare the final lowercase first label against `a-`, `aaaa-`, `cname-`, `ns-` and `external-dns-` before claiming an FQDN or recording a publication attempt. Apply the same rule to existing and new reservations and to names derived from VMs or standalone bare-metal instances. A match leaves the allocation usable by IPv4 and reports `False/ReservedDNSPrefix` with the prefix. There is no FQDN, alternate spelling, claim or publisher Service. Releasing another name cannot make this label eligible. A prefix elsewhere in the name, project label or suffix has no effect.

**Claim the name.** Prefer a dedicated delegated suffix. For a shared suffix, the Cloud Infrastructure Admin and DNS team reserve the generated names and ownership TXT for this publisher. Other records can share the zone.

On enable or re-enable, order eligible ExternalIPs with an IPv4 by creation time and immutable allocation ID. Serialize selection with new claims and address assignments. Resume the same selection after a retry or restart. During normal operation the first committed claim wins. An older reservation that acquires an address later cannot displace its holder. A contender shows its proposed FQDN, keeps its IP and retries when the name becomes free. Completed disablement releases the claims and retains cleanup history.

**Why these five prefixes?** For the evaluated 1.3.12 Infoblox publisher, `web` has a legacy ownership TXT at `external-dns-web` and a typed TXT at `external-dns-a-web`. For `a-web`, the legacy TXT would also be `external-dns-a-web`. On readback the registry decodes that marker as `web/A` even if there is no `web` allocation. The same parser interprets `aaaa-`, `cname-` and `ns-` as record types. Reserving `external-dns-` keeps tenant address labels out of the publisher’s ownership namespace. Under this convention, eligible FQDNs have disjoint ownership names, so they need only the FQDN claim. Verify both emitted TXT records during qualification and cleanup. [Operator prefix](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/pod.go#L468-L490) · [TXT generation](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/registry/txt.go#L212-L241) · [Ownership decoding](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/registry/txt.go#L333-L379)

**Publish and recover.** Before projecting a publication, Fulfillment commits its revision, FQDN, IPv4, domain, publisher, expected TXT names and expected namespace and Service name derived from the immutable allocation ID on the allocation. Its publication revision is the `dns_intent_revision` at this attempt. Pending intent preserves cleanup information even when the outcome of a Kubernetes write is unknown. The hub’s successful hostname-and-target write establishes `Publication requested`. Feedback adds the observed Service UID and time. Release or a move preserves the attempt even if that first feedback never arrives.

Serialize Service writes by allocation. On create, write a protected, headless, selectorless Service with a controller owner reference to the same-namespace hub ExternalIP (including its UID), the reserved publisher label and no DNS annotations. The dedicated publisher has no hostname template, so this object supplies no DNS name. To publish or repair, read the Service, then read the current hub ExternalIP directly. Check the Service belongs to that allocation and the hub UID, intent revision, claim and deletion state still authorize publication. Use JSON Patch to test the Service UID and resource version in the same request that sets the annotations. Patching a missing Service fails. A delayed create can only produce an empty source. A delayed patch cannot restore a deleted or replaced source. On a failed precondition, reconcile from fresh state. Disable explicitly deletes the Service while its parent survives. On parent deletion, Kubernetes can garbage-collect the child. The Service watch removes empty leftovers after withdrawal. [Service source behavior](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/source/service.go)

The dedicated publisher uses `spec.source.type: Service`, `spec.source.service.serviceType: [ClusterIP]`, `spec.source.hostnameAnnotation: Allow` and an exact `spec.source.labelFilter.matchLabels` for `osac.openshift.io/dns-publisher=<publisher-id>`. Omit `fqdnTemplate`. The Operator configures sync and TXT ownership. The selected Service is headless and selectorless, with `external-dns.alpha.kubernetes.io/hostname` and `external-dns.alpha.kubernetes.io/target` set by OSAC. Use a stable publisher name unique among writers to the same zone and view, including other hubs. The Operator derives the TXT owner ID from this name. Register the actual hosted zone or delegated child even if the publication suffix is narrower. [Operator Service filter](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L517-L541)

#### Deployment

On a new hub the Cloud Infrastructure Admin can enable the OSAC installer’s Red Hat External DNS Operator subscription. On a shared hub the OpenShift platform team can retain its existing compatible subscription. In both cases the infrastructure admin creates and updates OSAC ExternalIP publishers through DNSBackend. Red Hat manages their Deployments. Other applications can continue to manage their own publishers.

A new registration starts closed. The Cloud Infrastructure Admin can register another suffix on an existing backend, extend its zones, or create a backend for a different account or authority. Direct assignment and picker selection both require an open registration. Existing assignments survive closure. For first-install seeding, see IC-8 above.

For Infoblox, register the hosted zone’s full WAPI reference in the grid’s effective default view. A narrower publication suffix can share that zone. One backend accepts 1–10 distinct zone IDs. Empty, duplicate or over-limit lists return `InvalidArgument`. On 1.3.12, reject nested hosted zones on the same backend because their publisher containers share one Service selector. Use separate backends and labels for delegated children. Check existing registrations before changing their authority.

Open a production suffix only after the DNS team verifies a write and withdrawal at the site and QE qualifies the effective build and configuration. Qualification covers decoding and disjointness of every ownership TXT and the longest generated name. [Zone and credential procedure](operations.md#onboard-a-zone-and-its-first-credential) · [Release criteria](#graduation-criteria)

**Credential management.** The Cloud Infrastructure Admin creates a system-scoped Secret with a new immutable type, `DNS_PUBLISHER_CREDENTIAL`, through the existing OSAC Secrets API. OSAC’s configured Vault-compatible store (including OpenBao) holds the source. Only a Cloud Infrastructure Admin with the credential-management grant can create or rotate this type. Fulfillment validates the caller’s infrastructure grant, scope, type and required provider keys on backend create or credential-reference change. Existing Opaque Secrets keep their type. An admin can create a typed credential and switch the reference through the rotation procedure.

The hub backend controller authenticates to a private Fulfillment credential resolver with a dedicated identity. It supplies a backend ID. Fulfillment checks the authenticated hub assignment, follows the current stored binding, rechecks the system scope and DNS type, and returns only the provider keys and their data revision from the same credential version. The caller cannot supply a Secret ID or use this identity for general Secrets/Get. The controller projects those keys into its dedicated Secret in the Red Hat Operator namespace. Backend configuration and Helm values contain references only. [OSAC secret-store configuration](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/docs/guides/installation/secrets-management-configuration.md)

Reconcile credential revisions even when the backend spec is unchanged. On store or projection failure preserve the last working Secret, expose the pending revision and retry. When replacing an account, stage a new protected credential and verify a write and withdrawal with the DNS team in each affected zone/view before revoking the old access. Prevent deletion of a source credential still in use. Only the Red Hat publisher connects to the provider for record management.

**Resource ownership.** The cluster-scoped hub DNSBackend records the assigned Fulfillment backend ID. It has no tenant annotation or Kubernetes owner reference to a Fulfillment object. The controller stamps its dedicated `ExternalDNS` and namespaced Secret with the backend ID and hub backend UID and verifies both before update or deletion. These infrastructure objects have no tenant owner. The allocation Service uses the same-namespace ExternalIP controller owner reference described above. Refuse to adopt a colliding object. Retire these resources explicitly after the drain in guard rail 5. The provider credential, domain or individual allocation cannot trigger deletion of another backend’s writer. Before removing a subscription or namespace, its owner checks for other applications, publishers and Secrets that still depend on it.

At registration and on backend changes, check zone coverage, overlapping publishers and the protected Service selector. Fulfillment retains former authority, zone and writer information even if the backend or domain is subsequently retired. Only a DNS-authorized administrator or the DNS team verifies authoritative records during onboarding, rotation and retirement.

**Publisher readiness on 1.3.12.** Read the selected ExternalDNS UID and require its `status.observedGeneration` to equal `metadata.generation`. Require `DeploymentAvailable=True`. Match the Deployment’s controller owner UID to that publisher and compare its Pod template’s effective Service source, reserved selector, hostname policy, and zone filters to the registration. Check that its controller has observed the current Deployment generation. At least one replica is desired, all desired replicas are updated and available, and no old publisher Pod is still running, including one terminating. Recheck the publisher and Deployment identities and generations before accepting enablement. If either changes, evaluate again. For credential-backed publishers, also require the credential check below before reporting Available. Apply the same checks for both subscription owners. The pinned Operator uses a Recreate Deployment and reports generation separately from availability. [Operator status implementation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L85) · [Pinned Deployment strategy](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L233-L235) · [Deployment rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#complete-deployment)

**Credential rollout on 1.3.12.** The Red Hat Operator copies the input Secret to an operand Secret and hashes the operand data onto its Pod template. For Infoblox the two projected WAPI keys are copied unchanged. From the desired key/value data, the OSAC backend controller computes the expected hash in memory using the pinned Operator algorithm. Compare it with `externaldns.olm.openshift.io/credentials-secret-hash` on the expected Deployment template and every active publisher Pod. Return the backend UID/generation, credential ID and data revision in hub feedback. Fulfillment compares them with its current binding and revision on a version-checked write, including after a controller restart. This uses the controller’s existing projected data and workload reads. A stale or missing marker keeps rotation pending even when the old Pod is healthy. Identical effective data can satisfy a new revision without a restart. Keep the digest and values out of OSAC status and logs. For another qualified provider or Operator version, verify how the projected keys translate into its effective rollout signal before enabling that configuration. [Operator Secret copy and provider handling](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/credentials-secret/credentials_secret.go#L100-L169) · [Pod template](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L211-L246) · [Digest calculation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L617-L635)

**Interpret feedback.** A successful Service write sets the public condition True/Requested. `False/InvalidDNSLabel` identifies an invalid stored resource name. `False/ReservedDNSPrefix` identifies a reserved publication prefix. False/Disabled, False/NameConflict, False/ServiceError and False/BackendUnavailable report disabled naming, a known conflict, a local write failure or a backend preventing submission. Unknown/Pending means work is in progress. Fulfillment combines its own claim result with current hub feedback. After submission, a later shared outage appears in backend diagnostics. A provider-only error may be invisible for that name. [Publisher permissions](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/config/rbac/operand_role.yaml) · [Operator status](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L63)

In 0.6, the UI, CLI and API keep `Publication requested` after successful submission, including when a test client has verified the record. The longer-term goal is to surface the supported publisher’s result for the current allocation and revision. Reserve `Published` for a result that confirms ownership and the expected address in the selected view. Report failures or drift when the publisher identifies them.

#### Transaction and withdrawal rules

**Claim and archive (1–2).** Insert the normalized FQDN claim and publication attempt, including expected TXT names, in one PostgreSQL transaction. The unique index spans the deployment, including different views. Record the allocation ID and owning revision. On conflict roll back both writes. The contender gets no Service. Stop new claims on disable, drain all committed intent including attempts with no first observation, and free each name only when its matching withdrawal and history commit. Wake eligible contenders after commit. Moving to another view releases and reacquires the name.

Preserve the previous destination before superseding it. Copy history to `archived_external_ips.data` in the release transaction. A late observation can fill an unknown Service UID on its own historical entry. It cannot update the current status. An allocation that never won a claim has no attempt to withdraw.

**Hub acknowledgement (3).** Stop issuing old intents. Project a newer withdrawal revision for each allocation that could have emitted a source. The hub serializes withdrawal with local writes, deletes the owned Service with UID and resource-version preconditions and checks absence by direct API read. Retry after restart or uncertain writes. Acknowledge `Withdrawn` with hub UID, observed generation, withdrawal revision and Service UID when observed.

Deliver withdrawal feedback even during deletion while the public finalizer is held. Every finalizer-removal path requires the matching acknowledgement for previous intent. A missing hub or hub ExternalIP holds the finalizer, claim and history and exposes the pending withdrawal in diagnostics. Persist acknowledgement and history before freeing the claim or asking Fabric to release the address. The hub finalizer also checks Service absence and attachment/NAT guards. Disablement keeps addresses and attachments. Release without prior publication intent follows the normal IP path. [Existing allocation deletion paths](https://github.com/osac-project/osac/blob/435bd4a20947aac9ba955910d81308979217afe0/fulfillment-service/internal/controllers/externalip/external_ip_reconciler_function.go#L259-L296)

**Domain moves (4).** Serialize disabling the tenant with publication intent issuance. Before clearing or changing the domain, or re-enabling, check matching acknowledgements and released claims for every affected attempt, including concurrent releases. Missing, unreadable or stale feedback returns `FailedPrecondition`. The assignment stays in place. No acknowledgement is due for a never-issued intent. Disjoint names can proceed after local withdrawal while the previous writer retains authorized access for DNS cleanup.

Before another writer can reuse any A or TXT name in the same view, delete the former registration after verified retirement. Compare proposed names with live and archived attempts at selection, enablement and again in the claim/intent transaction. On shared CaaS authorities take the authority/view lock first, then per-name locks in stable order, including names without existing rows. Scope changes and grant release use the same order. Reject a blocked selection. A later allocation keeps its IP with `NameConflict` and retries after retirement. Infrastructure diagnostics identify the blocking writer. If other tenants keep a registration active, retain its writer or choose a disjoint suffix.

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
| Readable label starts with a reserved prefix | Explain which prefix prevents ExternalIP DNS publication. | The Tenant User sees the reason and can use the allocation by IP. |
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

Count source submission and deletion failures and transitions into claim conflict. Report outstanding withdrawals and age from their original request time. In diagnostics distinguish failed local deletion, local withdrawal awaiting DNS verification, and a DNS check recorded by the Cloud Infrastructure Admin.

### Scale

Enabling a tenant considers its eligible IPv4 allocations. Shared-authority grant and claim decisions serialize on that authority/view. Retirement pages through the domain’s live and archived attempts and rechecks the cleanup revision. These boundaries identify where to measure contention and cleanup backlog.

### Risks and Mitigations

Old authoritative answers can direct clients to a reassigned address during an outage. Cached answers can persist until their TTL expires after deletion. Document both windows. Service removal precedes address release. An outage can extend the authoritative window beyond the publisher’s next reconciliation. With a pool shared across tenants, the retired name can therefore direct a client to a different tenant.

Recreating a VM with the same name in the same tenant, project and publication domain produces the same FQDN. An allocator that selects the first free address, such as Netris, can also return the just-released IPv4. Detaching and reattaching a surviving reservation keeps its existing Service. [Netris address selection](https://github.com/osac-project/osac/blob/cb8e5da9d3140762fab258f2ca4095f5c4443f69/osac-aap/collections/ansible_collections/osac/templates/roles/netris/tasks/create_external_ip.yaml#L2-L5)

The publisher in 1.3.12 polls every 60 seconds by default. If the old Service disappears and its replacement appears between polls, or while DNS writes are unavailable, the old records can survive the handoff. In a BIND9 check with the pinned publisher and the same FQDN and IPv4, the A record stayed correct while the ownership TXT still named the retired Service after three reconciliations. When the publisher removed the old records first, the TXT named the replacement. Qualify the final address and ownership together. [Publisher defaults](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L329-L332) · [Publisher update logic](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

In a local BIND9 check, the planner, TXT registry and RFC 2136 provider from upstream PR #6833 received simulated Kubernetes source records. With the same FQDN, IPv4 and publisher ID, the ownership TXT changed to the replacement source for both a Service-to-Service handoff and a Service-to-`DNSEndpoint` handoff. Disabling only the resource-label comparison reproduced the stale TXT for the Service replacement. This handoff is a release qualification gate. The selected supported Red Hat build must pass both BIND9 timings and the delayed replacement in the intended Infoblox view before the offering qualifies for same-name/same-IP replacement. [Tested upstream commit](https://github.com/kubernetes-sigs/external-dns/pull/6833/commits/a6d0e428edfca95fd6e4067ba12182eaa89e1eff)

### Drawbacks

On the evaluated build, runtime source withdrawal cannot confirm authoritative removal. Safely retiring the last writer for previously used domains requires the Cloud Infrastructure Admin to obtain authoritative DNS evidence and record it in OSAC.

## Alternatives (Not Implemented)

- A direct OSAC provider client would require DNS-provider networking and record-management logic in addition to the publisher.
- An unreleased upstream controller adds a separate support dependency.
- Delegating a child zone to CoreDNS moves authoritative records away from Infoblox in the initial deployment.

## Open Questions

None for the 0.6 design. Release qualification is tracked in [Graduation Criteria](#graduation-criteria).

## Test Plan

The test runner queries DNS independently of the status available to tenants.

### Unit Tests

Unit suites cover label construction and eligibility, stale feedback and console rendering with a mock transport. [Suite and dependency matrix](testplan.md#execution-matrix)

### Integration Tests

Use PostgreSQL for concurrent claims and grants. Run installed controllers for dispatch, feedback, authorization and finalization. Envtest and Kind cover Service writes, admission and garbage collection. BIND9 CI must pass both replacement timings. On OpenShift, exercise subscription ownership, bootstrap, upgrade and guarded uninstall. Equivalent effective configurations may reuse qualification evidence. [Execution matrix](testplan.md#execution-matrix) · [Installer lifecycle](testplan.md#openshift-installer-lifecycle)

### E2E Tests

QE verifies credential rotation through a real write and withdrawal, then qualifies allocation modes and replacement ownership in Infoblox. The CaaS coexistence case exercises disjoint and contested names with both real Route 53 writers and both orderings. Shared Infoblox requires a supported CaaS driver and the same checks in its intended view. Keep shared Infoblox closed until that case passes. Qualify ExternalIP independently there and record interruptions against D4. [Coexistence cases](testplan.md#d3--coexistence-and-ownership) · [Infoblox qualification](testplan.md#d6--release-qualification-in-a-private-zone) · [CaaS backends](https://github.com/osac-project/osac/blob/a0d2ed38585e2fa996e5decb113ef284c34f6d93/osac-installer/docs/dns-backend.md#L10-L22) · [Red Hat providers](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#L261-L265)

## Graduation Criteria

**Runtime status (D5).** Verify that all three interfaces show `Publication requested` after submission, including when DNS publication succeeds and when a provider-only failure is invisible to OSAC. Verify that a reserved prefix leaves the DNS name empty and identifies the prefix, while a temporary claim conflict shows the proposed FQDN. Verify submission failures against their observed reasons.

**Release qualification (D6).** QE records the selected GA Operator and operand digests, the private Infoblox view and the permitted outside client’s resolver. With only ExternalIP naming enabled, verify the exact IPv4, ownership TXT, outside resolution and cleanup for a detached reservation and automatic VM and standalone bare-metal allocations. Record customer-visible status separately for each. Include the foreign-record controls in TC-D5-03. Verify that an ownership TXT left without an A record survives submission and release. Document the qualified configurations.

**Replacement ownership.** Exercise both handoff timings in BIND9 CI and the delayed replacement in the selected Infoblox view. Before restoring the publisher’s DNS access, QE verifies that the replacement is the only selected source for the reused name and that the authoritative TXT still identifies the retired Service. Record evidence that the first successful pass after access returns sees the replacement. An unverified timing blocks qualification. If any required ownership TXT is missing, still identifies the retired Service, or contains an unexpected ownership value at the deadline, the configuration fails the handoff even if the IPv4 is correct. Qualification under D4 requires a supported fix and a passing rerun for that configuration.

**Shared-pool rollout.** For pools that can reassign an IPv4 across tenants, the Cloud Provider Admin and Cloud Infrastructure Admin record the offering’s acceptance of both stale-answer windows before enabling naming. A passing same-name ownership handoff demonstrates eventual DNS correctness and leaves both windows possible. If the offering cannot accept cross-tenant reuse, use a verified pool or allocation policy that prevents it, or leave naming disabled for that offering. This decision introduces no change to Fabric allocation or release.

**0.6 release decision.** QE records the Operator and operand digests, provider configuration, view and results used for the offering. A failed, blocked or unrun handoff keeps ExternalIP naming disabled for that production configuration. If no supported combination qualifies, withhold ExternalIP naming from 0.6 production offerings. The rest of OSAC can ship. A narrower offering requires an explicit Feature-owner scope decision and qualification of the revised scope. The Cloud Infrastructure Admin uses the release qualification results when rolling out or upgrading the offering. Fulfillment checks publisher readiness on tenant enablement without maintaining a hardcoded build list or querying the DNS provider. The subscription owner follows the [upgrade procedure](operations.md#upgrade-or-recover-a-publisher) before promoting a build.

## Upgrade / Downgrade Strategy

The Cloud Infrastructure Admin rolls out additive storage, the hub DNSBackend CRD and controller, protected credential projection, hub ExternalIP fields, admission and RBAC before the Cloud Provider Admin enables naming for tenants. Existing tenants start disabled. Enablement processes eligible existing allocations in deterministic order. Before removing support, the Cloud Infrastructure Admin follows the domain retirement procedure in guard rail 5 while the last writer still has access.

### Shared-authority enrollment

OSAC networking and CaaS share one control-object hub per deployment. One automatic CaaS dispatcher holds the binding for each shared authority/view. Its replicas authenticate as the same OAuth client across restart and credential rotation. Independent workloads require distinct clients because Fulfillment cannot distinguish callers that share a credential. ClusterOrder uses the dedicated client for private endpoint DNS calls, with a grant scoped to that purpose. Ordinary feedback uses its existing client. The infrastructure enrollment, recovery and provider-credential resolver permissions are separate. [Networking hub boundary](../OSAC-1433-unified-networking/design.md#networking-hub-support-boundary) · [CaaS networking](../OSAC-1436-caas-networking/design.md#proposal)

| Current phase | Request | Result for this authority/view |
|---|---|---|
| No enrollment | Authorized Begin or first authorized installer binding | Begin creates a paused, unbound record. Binding first creates a paused record with the configured hub and dispatcher. Neither starts dispatch. |
| Paused, unbound | Bind the configured hub and dispatcher | Save the first trusted binding on the existing record and advance the revision once. Preserve its history and keep it paused. Until then, Get reports “waiting for dispatcher binding” and Record or Resume at the current revision returns `FailedPrecondition`. |
| Paused or active | Repeat Begin or reapply the identical valid binding | Preserve phase, revision, inventory and grants. |
| Paused, bound | Record or Resume at the current revision | Record the bound writers’ inventory and evidence. Resume checks the current binding and all readiness criteria below in the same transaction. A stale revision returns `Aborted`. Missing evidence leaves dispatch paused. |
| Active, binding missing | Bind, request a grant or dispatch | Report an infrastructure error and block these operations. A late binding cannot adopt an active record. |
| Paused or active, already bound | Bind a different control hub or add an independent automatic CaaS dispatcher | Reject the configuration with `FailedPrecondition` under the same lock. Preserve the binding, revision and grants. Only the enrolled identity can receive a grant and launch. A dispatcher configured to share waits if its effective binding is missing, rejected or mismatched. |
| Active | Add an ExternalIP publisher or domain on the supported hub, or enable a direct-writing template | Use the existing backend/domain admission and qualification checks, or verify the template’s permitted subtree before enabling it. The automatic dispatcher keeps its enrollment. |

Fulfillment serializes binding, enrollment updates and grant decisions under the authority/view lock. The dispatcher rereads its grant as the enrolled client before every publish or cleanup launch, including after restart. The DNS team coordinates writers in independent installations. Their running jobs remain outside this deployment’s control.

Resume requires a verified inventory for every expected writer at the bound revision, fencing of old dispatchers and committed grants for all discovered endpoints and jobs. An explicit empty inventory counts only after the admin has checked the bound writer. Each old ExternalIP attempt requires current evidence of settlement and cleanup. Unknown or disputed entries keep the authority paused. The admin can inspect the blockers after restart. Already-running CaaS jobs can finish under imported grants. Protect their names until later writes are fenced, provider requests settle and endpoint cleanup permits release. A live endpoint keeps its grant.

Opening an ExternalIP registration separately requires an active enrollment, verified template bounds, a matching authority/view, settled prior writes and qualification of the provider pair. Coordination survives tenant disablement. Drain grants and records before changing or removing the binding. A CaaS-only deployment on an unshared destination retains its existing path. [Admin CLI and evidence procedure](operations.md#enroll-a-shared-caas-authority)

### Template and publisher changes

Register and verify larger template bounds before enabling wider writes. Narrow bounds only after old jobs and records have drained. An unverifiable bound keeps sharing closed. [Template writer procedure](operations.md#change-template-writer-scope)

The subscription owner stages each Operator or operand change against the site’s qualification record. An unexpected build or TXT convention closes affected registrations. Keep the writer and cleanup access until its prior writes settle and every possible marker is verified. Reopen only on a qualified configuration. On a shared subscription, the OpenShift platform team owns the upgrade policy. [Planned upgrades and unexpected builds](operations.md#upgrade-or-recover-a-publisher)

A future Red Hat External DNS Operator release could support a `DNSEndpoint` source and expose the upstream status conditions on that object. Source support alone enables a different way to request publication. With status support, OSAC could also show whether the publisher accepted the request and whether its reconciliation succeeded, failed or filtered the name. Match the observation to the current allocation, source UID, observed generation and publisher. A failure can apply to a batch, so expose a tenant-safe reason. A current `Ready=True / Programmed` is the publisher’s result. Use `Published` only with the ownership, address and view evidence specified in D5. Before switching live Services, qualify the handoff in BIND9 and the intended Infoblox view. The final A record must match the allocation and the TXT must identify the new source. A supported OSAC backend controller upgrade would coordinate the source change for its managed publisher. Protect the new objects and allow one status writer per endpoint. Qualify migration and rollback with the same TXT owner ID and the active source identity. [Red Hat source request](https://redhat.atlassian.net/browse/RFE-8112) · [Upstream condition semantics](https://github.com/kubernetes-sigs/external-dns/blob/a18afed503e7770361d437251423619626e1217b/docs/sources/crd.md) · [Proposed ownership fix](https://github.com/kubernetes-sigs/external-dns/pull/6833)

A separate Operator request covers a supported record-type-aware TXT prefix and migration of existing ownership records. The evaluated operand can generate a single typed marker for a fresh A record with `external-dns-%{record_type}-`. Existing zones can contain legacy and typed markers. Relax the OSAC prefix rules only after qualifying the supported behavior and migration, including foreign ownership and rollback. [RFE-10257](https://redhat.atlassian.net/browse/RFE-10257)

## Version Skew Strategy

Enable publication only after Fulfillment and the hub controller support backend projection, condition feedback and the new ExternalIP fields. Older clients continue to read ordinary allocation data. New clients show DNS information as unavailable on older servers.

## Support Procedures

For a blocked domain move, the Cloud Provider Admin reads the tenant’s cleanup state. The Cloud Infrastructure Admin uses live and archived allocation history to identify the outstanding withdrawal or former writer. [Domain move diagnostics](operations.md#investigate-a-domain-move)

Before retirement, the Cloud Infrastructure Admin and DNS team establish terminal outcomes for old writes and verify final records in the intended view. Missing evidence keeps the writer and its access in place. [Infoblox evidence and escalation](operations.md#verify-infoblox-retirement)

Before deregistering the hub, drain tenant assignments, addresses, DNS writers and held Cluster grants while the hub is reachable. A permanently lost hub ExternalIP with an outstanding withdrawal blocks address release and planned decommission indefinitely. [Hub drain and escalation](operations.md#decommission-the-networking-hub)

A deleting Cluster keeps its finalizer until all endpoint grants clear. A Cloud Infrastructure Admin may use the restricted IC-9 recovery update only with verified `NeverDispatched` or `RemovedAfterFencing` evidence. Uncertain job disposition, unsettled provider requests or incomplete removal keep the grant held. [Recovery evidence and procedure](operations.md#recover-a-stranded-cluster-endpoint-grant)

## Infrastructure Needed

For release qualification, the Cloud Infrastructure Admin arranges an isolated Infoblox zone, restricted publisher credentials and an authorized external test client for QE. Version 1.3.12 uses the grid's default view. An OSAC domain registration cannot select a different view. QE verifies the actual view in the lab. The Cloud Infrastructure Admin verifies the intended view with the DNS team when onboarding the offering. [Named-view limitation](https://access.redhat.com/solutions/7148259)

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ cb8e5da9d
Final: respond @ design 0.17.0 - 49da173, workspace main @ a0d2ed385

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"49da173","source_repo":"a0d2ed385","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":378,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","respond","revise","respond","revise","revise","respond","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","respond","revise","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
