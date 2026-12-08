---
title: managed-dns-names-for-externalip-allocations
authors:
  - tohughes@redhat.com
creation-date: 2026-12-01
last-updated: 2026-12-08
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

The Cloud Infrastructure Admin creates DNS backends and registers the publication domains available to the OSAC cluster. For each tenant, the Cloud Provider Admin can enable ExternalIP naming and select one registered domain. Tenants can share a domain, use different suffixes within one zone, or use separate DNS zones.

Naming covers existing and new IPv4 reservations, including detached reservations, and automatic ExternalIPs for VMs and standalone bare-metal instances. OSAC supplies the hostname and reserved address to the generally available Red Hat OpenShift External DNS Operator. Its publisher reconciles the record with the configured DNS provider. Tenant Users see the assigned name and publication status on their authorized allocations. The Cloud Infrastructure Admin can investigate conflicts and outstanding cleanup in OSAC.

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

Fulfillment persists naming intent on the allocation. The OSAC ExternalIP controller maintains its Service and returns DNS observations through the existing ExternalIP feedback path. The Red Hat publisher reconciles the Service against its DNS provider.

### Workflow Description

1. The Cloud Infrastructure Admin creates a protected OSAC Secret for the restricted DNS account and a DNSBackend referencing it. OSAC maintains one dedicated Red Hat publisher per backend. The admin registers each authoritative zone and suffix against a backend. Multiple domains and tenants may share one backend.
2. In tenant settings, the Cloud Provider Admin lists assignable suffixes, selects one and enables naming. Fulfillment checks current hub readiness for that domain. The Tenant Admin can read the setting and assigned suffix even before the first allocation.
3. Fulfillment assigns a name to each eligible allocation. Both privately routed and internet-routable addresses use the selected domain.
4. Tenant Users can use the OSAC UI, CLI or API to see the allocation’s assigned name and the publication state supported by current evidence. DNS failures leave provisioning, attachment and use by IP independent.
5. Release, disablement or a domain move withdraws the source. The Cloud Infrastructure Admin can search OSAC history for every previously submitted destination after the allocation leaves inventory.

A **claim** is the exclusive right of an OSAC allocation to submit a normalized FQDN. **Publication** requests that name and IPv4 at a particular DNS authority and view. A persisted Project token distinguishes each tenant and full project path. The allocation and its archive retain its former destinations for cleanup.

The **source** is the Kubernetes object that supplies the name and IPv4 to the Red Hat ExternalDNS **publisher**. In OSAC 0.6, the OSAC operator creates an annotated Service for this purpose.

**Coexistence with CaaS.** The CaaS installer settings (`DNS_CLASS` and `DNS_ZONE`) select the DNS driver and zone used by Ansible Automation Platform (AAP) jobs. ClusterOrder owns `api.<cluster>.<base>` and `api-int.<cluster>.<base>` at the cluster API address, and `*.apps.<cluster>.<base>` at the ingress address. It holds the automatic endpoint attachment through required DNS cleanup. ExternalIP naming uses its registered domain and DNSBackend. Rotating a backend credential in OSAC updates only its ExternalIP publisher. CaaS retains its own installer/AAP settings and credentials for 0.6. Fulfillment identifies both automatic cluster allocations from system-set owner kind, owner ID and endpoint (`api` or `ingress`) and excludes them from ExternalIP publication. [CaaS DNS configuration](https://github.com/osac-project/osac/blob/faf6729fafd48e7111ed19647559aa9da47c45bb/osac-installer/docs/dns-backend.md) · [CaaS endpoint ownership and cleanup](../OSAC-2281-local-dns-backend-bind/design.md#endpoint-jobs-and-record-ownership)

When both paths write to the same DNS zone and view, the Cloud Infrastructure Admin chooses disjoint names and reviews them when either domain configuration changes. For example, `access.example.com` for reservations and `clusters.example.com` for cluster base domains can share the `example.com` zone. Keep reservation names clear of the cluster API names and outside each cluster’s `apps` subtree, where a more specific DNS name can change wildcard answers. If their managed names overlap, choose a different reservation suffix before enabling publication. OSAC compares the proposed hostname and its ownership TXT name against known CaaS API names and application wildcard subtrees at registration, before either path writes, and when either inventory or a backend’s zone scope changes. OSAC reports a known overlap and withholds the conflicting write. If an overlap appears later, OSAC preserves disputed records and alerts the Cloud Infrastructure Admin. Before sharing configuration with CaaS in a later release, map compatible drivers and credential rotation on both paths and qualify CaaS’s confirmed cleanup requirement. The admin coordinates concurrent or independent writers with the teams responsible for those records. [CaaS DNS design](../OSAC-1050-dns-api/README.md) · [CaaS RFC 2136 backend](../OSAC-2281-local-dns-backend-bind/design.md) · [DNS wildcard matching](https://www.rfc-editor.org/rfc/rfc4592#section-3.3.3)

### API Extensions

Proposed interfaces below use the public REST prefix `/api/fulfillment/v1` and the corresponding gRPC services.

| ID | Interface and behavior | Decision |
|---|---|---|
| IC-1 | Infrastructure-only `DNSBackends` and `DNSPublicationDomains` expose Create/Get/List/Update/Delete at `/dns_backends` and `/dns_publication_domains`. A backend configures a dedicated publisher. A registration binds its suffix and authoritative zone to that backend. Update can close a domain or attest to its cleanup. The existing Secrets API gains the immutable DNS publisher credential type and the hub uses a backend-scoped private resolver. | D1, D4, D6 |
| IC-2 | Existing `Tenants` create/update accepts `spec.dns.external_ip.enabled` and `spec.dns.external_ip.dns_publication_domain_id`. The proposed read-only `Tenants/ListAssignableDNSDomains` returns domain choices to an authorized settings editor. The tenant-scoped read exposes both fields and `status.dns.external_ip.assigned_suffix`. It works with naming off and no allocations. | D1, D4, D5 |
| IC-3 | `ExternalIPs` Get/List add an output-only `status.fqdn` and a typed `DNS_REQUESTED` condition in `status.conditions`. The IP lifecycle remains independently readable. | D1–D6 |
| IC-4 | Extend existing hub ExternalIP spec, status and feedback. Its controller watches the DNS Services it manages. One allocation-specific Service carries the selected name and IPv4. | D1–D6 |
| IC-5 | Extend `ExternalIPs/List` and `Get` for infrastructure diagnostics, including released allocations and former destinations. History is stored with the allocation and copied to its existing archive. | D4, D5 |
| IC-6 | The CLI reads allocation DNS status, edits tenant settings and manages backends, credential references and domain registrations. The Cloud Infrastructure Admin can filter live and archived allocation history with the diagnostics permission. | D1, D2, D4–D6 |
| IC-7 | Add names and status to External IPs, External IP DNS naming controls to tenant details, and backend and domain management and cleanup diagnostics to provider administration. | D1, D2, D4–D6 |
| IC-8 | Installer and Enclave Wizard expose optional Operator installation and first-install seeding of backends/domains through OSAC. The OSAC API owns ongoing publisher configuration for either subscription owner. | D1, D3, D6 |

The console and CLI use `Tenants/ListAssignableDNSDomains` to populate the domain picker. For an existing tenant, require the same authority to edit its DNS settings. For tenant creation, authorize the caller for the requested tenant creation scope. Return a paginated list of open registrations available for assignment, with only `id` and `suffix` per item. The picker works before the first assignment and shows the IDs when suffixes repeat. Tenant creation and updates recheck the registration and reject a selection closed since the list was read. A Tenant Admin can read the existing assignment without permission to browse alternatives.

Tenant Admins read their settings through the authorized `Tenants/List` projection. Roles granted `Tenants/Get` can also use Get. Malformed suffixes return `InvalidArgument`. To enable naming, Fulfillment checks that the registration is open, its zone and suffix are authorized by the selected available backend, admission is enforced, the Red Hat Operator is running, and the selected publisher has completed rollout. If any check fails or cannot be read, return an actionable `FailedPrecondition`. An outage after enablement preserves intent, cleanup and address use.

Tenant updates mask only the writable leaves the caller changes. Explicit false disables naming while preserving the assigned domain. Once the tenant is disabled and its hub withdrawals are acknowledged, a masked update of `spec.dns.external_ip.dns_publication_domain_id` with the value unset clears the assignment and its displayed suffix. Honor field presence on maskless updates. Reject masks that select the whole DNS block or output-only fields. Apply the same enablement checks to Tenant creation and updates. Tenant deletion removes its settings and preserves required cleanup history.

#### Proposed resource fields

| Resource | Fields and types | Ownership and validation |
|---|---|---|
| IC-1 · public `DNSBackend` | Provider type and connection settings, immutable `authority_view_id`, an explicit list of authorized hosted zones and their provider zone IDs, and a protected OSAC Secret reference when required. `status.conditions[Available]` identifies the observed backend generation and applied credential revision for the current binding. | Infrastructure admins configure each backend. OSAC derives a stable writer ID per backend, unique across installations writing the same zone/view. A change of authority or writer requires a new backend. |
| IC-1 · public `DNSPublicationDomain` | Required immutable `backend_id`, `zone` and `suffix`. | The zone identifies a hosted or delegated zone permitted by the backend. The normalized suffix must equal or lie beneath it at a label boundary. Backends targeting the same DNS namespace share its authority/view ID. |
| IC-1 · retirement on the same resource | `spec.closed: bool` defaults to false. `spec.retirement_acknowledgement` contains `cleanup_revision: uint64` and `evidence_ref: string`. `status.cleanup_revision: uint64` identifies the domain’s current cleanup evidence. | The Cloud Infrastructure Admin may close a used registration and attest to its checked history. The service records the authenticated actor, time, evidence reference and verified revision as output-only evidence retrievable with the allocation history. See guard rail 5. |
| IC-4 · existing hub ExternalIP | Spec includes FQDN, IPv4, backend/destination and monotonically increasing `dns_intent_revision`. `DNSRequested` on the hub carries `observedGeneration`, reason and transition time. Feedback identifies the hub UID, observed DNS revision and source namespace/name/UID when known. | Match the current hub UID, projected generation and intent revision. A replacement can restart at generation one. Fulfillment applies feedback with an optimistic version check. |
| IC-5 · allocation history | Identify each destination attempt by allocation ID and publication revision. Snapshot tenant, domain and backend IDs, authority/view, zone, FQDN, writer identity, expected Service namespace/name and observed UID when available, last requested and observed timestamps, withdrawal outcome and safe reason for each attempted destination. | `ExternalIPs/List` accepts an infrastructure-only `dns_history_filter` for backend ID, domain ID, tenant, zone and FQDN plus `include_archived`. `Get` may include an archived allocation by ID with the same authorization. Match all filters on the same history entry. Default tenant reads expose only ordinary live allocation fields. |
| IC-1 · hub DNSBackend | One new cluster-scoped OSAC CRD projects backend ID, desired configuration, credential reference and revision to the networking hub. A private Fulfillment read resolves that backend’s bound credential for its assigned hub. | Fulfillment owns projection and receives backend feedback. The OSAC backend controller maintains its Red Hat `ExternalDNS` and dedicated namespaced Secret. |
| IC-8 · Helm and Wizard | `externalDNS.enabled` defaults to false. When enabled, `externalDNS.channel` selects the subscription stream and the installer creates the subscription with manual InstallPlan approval. Optional `networking.dns.backends` and `networking.dns.domains` seed OSAC resources. | Supply only protected OSAC Secret references. A first-install hook calls OSAC after its API becomes available. Retry incomplete bootstrap idempotently. After completion, upgrades skip seeding, including objects deliberately deleted through OSAC. |

## UX Alignment

The existing External IPs table and details page read allocation data independently of attachment data. Label the field **External IP DNS name** wherever an attached VM and its reservation appear together. Use the same status labels and reasons across interfaces. [UX specification task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI design task](https://redhat.atlassian.net/browse/OSAC-8573)

| UI field | Proposed proto field | Rendering |
|---|---|---|
| DNS name | `ExternalIPStatus.fqdn` | Show the assigned or proposed FQDN, including while waiting for a claim. |
| DNS status | `ExternalIPStatus.conditions[DNS_REQUESTED]` | Map the condition and its tenant-safe reason to the same text in the console and CLI. |
| Tenant DNS settings | `spec.dns.external_ip.enabled`, `status.dns.external_ip.assigned_suffix` (IC-2) | Label the fields **External IP DNS naming** and **External IP DNS suffix** in tenant details and CLI output. Show the suffix while disabled and before the first allocation. Show “No domain assigned” when the suffix is absent. |
| Provider diagnostics | IC-5 | Search current and archived reservations by backend, domain, tenant, zone and FQDN. Each matching destination shows local source state, time and reason. |

The Cloud Provider Admin selects an assignable suffix in tenant settings. Show an empty picker when none are available and identify the Cloud Infrastructure Admin as the contact for registration. The Tenant Admin reads them for their own tenant. The Cloud Infrastructure Admin uses the provider administration pages to manage backend configuration, credential references, domain registrations and cleanup diagnostics. The UI consumes generated public bindings through its pinned API baseline. [Existing allocation hook](https://github.com/osac-project/osac/blob/cb8e5da9d/osac-ui/libs/ui-components/src/api/v1/external-ip-data.ts)

### Implementation Details/Notes/Constraints

| Change | Owning paths in the OSAC repository |
|---|---|
| DNSBackend and DNSPublicationDomain APIs, additive Tenant and ExternalIP fields, Project token, hub DNS intent and existing feedback | `proto/private/osac/private/v1/` and generated public contracts and bindings |
| Authorization, protected credential resolution, backend/domain/tenant settings, allocation index and history, archive and hub projection | `fulfillment-service/internal/servers/`, `internal/database/migrations/`, `internal/controllers/` |
| Backend CRD and controller, Secret projection, ExternalIP conditions, Service watch and RBAC | `osac-operator/api/v1alpha1/`, `internal/controller/`, `config/rbac/` |
| CLI commands and console views | `fulfillment-service/internal/cmd/cli/`, `osac-ui/libs/ui-components/src/api/v1/` and `osac-ui/libs/ui-components/src/components/` |
| Optional install, API bootstrap and admission | `osac-installer/charts/`, Helm defaults/schema and deployment docs. Track Enclave plugin schema uptake and Wizard rendering/validation after the installer task. |

**Assign the name.** Use the immutable reservation name or the trusted owning VM or bare-metal instance name. Persist it before its owner disappears. Backfill existing allocations from stored creator, owner and project metadata. Exclude system NAT reservations and automatic cluster endpoints. Expose ambiguous legacy origins to the Cloud Infrastructure Admin in OSAC diagnostics. The automatic allocation keeps its existing resource name `auto-eip-<owner-id>`. To use an existing reservation, create the VM or standalone bare-metal instance with automatic external allocation off. Attach the reservation separately after endpoint readiness. A detached eligible reservation can already publish.

Use `<readable>.ext-<scope>.<suffix>`. On first use, Fulfillment generates five random lowercase base32 characters and stores a system-assigned, read-only token on the corresponding Project, including the tenant’s root Project. Five characters give 33,554,432 possible tokens. Serialize first assignment on the Project and enforce deployment-wide uniqueness on assigned tokens. Concurrent allocations reuse the stored value. If another pair already has the candidate token, Fulfillment draws again before assigning any name. Every reservation in the pair reuses the stored token. For example, `build-07.ext-k4m7s.access.example.com` and `payments.ext-k4m7s.access.example.com` share a project. The provider selects the registered suffix. OSAC 0.6 assigns the `ext-<scope>` label automatically.

Because OSAC stores the tenant/project identity separately from the DNS label, a future release could let the Cloud Provider Admin choose a vanity subdomain under the registered suffix. The allocation saves each FQDN and destination it actually submitted, including after project deletion. A later change to a naming policy can use the domain-move procedure to publish a new name and withdraw the saved one.

The 48-character limit applies to the readable first label. The Operator prepends `external-dns-a-` to that label for its ownership TXT record, bringing a 48-character label to the DNS limit of 63. For longer resource names, take the first 37 characters and trim trailing hyphens. Append a hyphen and the first ten lowercase hexadecimal digits of SHA-256 over the full original resource name in UTF-8. Keep the original resource name. At domain registration, validate that the complete ownership TXT name fits the DNS wire limit with a 48-character readable label and the nine-character project label. [Operator naming limits](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#length-of-the-domain-name)

**Claim the name.** Recommend a dedicated delegated suffix. For a shared suffix, the Cloud Infrastructure Admin arranges with the authoritative DNS team to reserve the generated names and ownership TXT records for this publisher. Other records can share the zone. At tenant enablement restore surviving claims for the same FQDN first. For an unclaimed FQDN, choose among existing eligible allocations by ExternalIP creation time, then lowest immutable allocation ID. Include allocated IPv4s regardless of attachment. Pending addresses compete when allocated. Serialize this initial selection with new claim attempts. Persist the winner before emitting a source. After enablement the first successful claim of a free name wins. Later VM, bare-metal and manual allocations cannot displace a holder. An allocation in conflict displays its proposed name, retains its IP and retries when the claim becomes free.

**Publish and recover.** Before projecting a publication, Fulfillment commits its revision, FQDN, IPv4, domain, publisher and expected namespace and Service name derived from the immutable allocation ID on the allocation. Its publication revision is the `dns_intent_revision` at this attempt. Pending intent preserves cleanup information even when the outcome of a Kubernetes write is unknown. The hub’s successful hostname-and-target write establishes `Publication requested`. Feedback adds the observed Service UID and time. Release or a move preserves the attempt even if that first feedback never arrives.

Serialize Service writes by allocation. On create, write a protected, headless, selectorless Service with a controller owner reference to the same-namespace hub ExternalIP (including its UID), the reserved publisher label and no DNS annotations. The dedicated publisher has no hostname template, so this object supplies no DNS name. To publish or repair, read the Service, then read the current hub ExternalIP directly. Check the Service belongs to that allocation and the hub UID, intent revision, claim and deletion state still authorize publication. Use JSON Patch to test the Service UID and resource version in the same request that sets the annotations. Patching a missing Service fails. A delayed create can only produce an empty source. A delayed patch cannot restore a deleted or replaced source. On a failed precondition, reconcile from fresh state. Disable explicitly deletes the Service while its parent survives. On parent deletion, Kubernetes can garbage-collect the child. The Service watch removes empty leftovers after withdrawal. [Service source behavior](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/source/service.go)

The dedicated publisher uses `spec.source.type: Service`, `spec.source.service.serviceType: [ClusterIP]`, `spec.source.hostnameAnnotation: Allow` and an exact `spec.source.labelFilter.matchLabels` for `osac.openshift.io/dns-publisher=<publisher-id>`. Omit `fqdnTemplate`. The Operator configures sync and TXT ownership. The selected Service is headless and selectorless, with `external-dns.alpha.kubernetes.io/hostname` and `external-dns.alpha.kubernetes.io/target` set by OSAC. Use a stable publisher name unique among writers to the same zone and view, including other hubs. The Operator derives the TXT owner ID from this name. Register the actual hosted zone or delegated child even if the publication suffix is narrower. [Operator Service filter](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L517-L541)

**Installation and publisher ownership.** On a new hub the Cloud Infrastructure Admin can enable the OSAC installer’s Red Hat External DNS Operator subscription. On a shared hub the OpenShift platform team can retain its existing compatible subscription. In both cases the infrastructure admin creates and updates OSAC ExternalIP publishers through DNSBackend. Red Hat manages their Deployments. Other applications can continue to manage their own publishers.

**Onboard another zone after installation.** The infrastructure admin arranges the zone/delegation and restricted account with the authoritative DNS team. For a suffix already covered, create a domain registration. For a new zone, extend the backend’s authorized zones and filters, preserving the existing ones. For a different account or authority, create a new backend. Register the new domain against that backend, verify write and withdrawal in the intended view, then have the Cloud Provider Admin assign it to the tenant. Existing tenant assignments keep their domains.

Each authorized zone entry pairs a normalized hosted-zone name with the provider’s zone identifier. The Red Hat publisher accepts one to ten explicit, distinct zone IDs per backend in this design. Reject empty or duplicate entries and over-limit lists with `InvalidArgument`. On Infoblox, the authoritative DNS team supplies the full WAPI zone reference for the hosted zone in the grid’s effective default view. For example, register `access.example.com` as the tenant suffix under `example.com` and use the reference for `example.com` in `ExternalDNS.spec.zones`. Any publisher domain filter must admit the hosted parent. A missing zone match can leave the Deployment healthy. Before offering a registration to production tenants, the infrastructure admin and DNS team use a test allocation to verify the A and ownership TXT in the intended view and their withdrawal. A mismatched reference fails onboarding. [Red Hat zone-ID API](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L87-L103) · [Infoblox zone matching](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/provider/infoblox/infoblox.go#L424-L442)

**Credential management.** The Cloud Infrastructure Admin creates a system-scoped Secret with a new immutable type, `DNS_PUBLISHER_CREDENTIAL`, through the existing OSAC Secrets API. OSAC’s configured Vault-compatible store (including OpenBao) holds the source. Only a Cloud Infrastructure Admin with the credential-management grant can create or rotate this type. Fulfillment validates the caller’s infrastructure grant, scope, type and required provider keys on backend create or credential-reference change. Existing Opaque Secrets keep their type. An admin can create a typed credential and switch the reference through the rotation procedure.

The hub backend controller authenticates to a private Fulfillment credential resolver with a dedicated identity. It supplies a backend ID. Fulfillment checks the authenticated hub assignment, follows the current stored binding, rechecks the system scope and DNS type, and returns only the provider keys and their data revision from the same credential version. The caller cannot supply a Secret ID or use this identity for general Secrets/Get. The controller projects those keys into its dedicated Secret in the Red Hat Operator namespace. Backend configuration and Helm values contain references only. [OSAC secret-store configuration](https://github.com/osac-project/osac/blob/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/docs/guides/installation/secrets-management-configuration.md)

Reconcile credential revisions even when the backend spec is unchanged. On store or projection failure preserve the last working Secret, expose the pending revision and retry. When replacing an account, stage a new protected credential and verify a write and withdrawal with the DNS team in each affected zone/view before revoking the old access. Prevent deletion of a source credential still in use. Only the Red Hat publisher connects to the provider for record management.

**Resource ownership.** The controller identifies its `ExternalDNS` and hub Secret by trusted backend identity and UID. Refuse to adopt a colliding object. Retire these resources explicitly after the drain in guard rail 5. The provider credential, domain or individual allocation cannot trigger deletion of another backend’s writer. Before removing a subscription or namespace, its owner checks for other applications, publishers and Secrets that still depend on it.

At registration and on backend changes, check zone coverage, overlapping publishers and the protected Service selector. Fulfillment retains former authority, zone and writer information even if the backend or domain is subsequently retired. Only a DNS-authorized administrator or the DNS team verifies authoritative records during onboarding, rotation and retirement.

**Publisher readiness on 1.3.12.** Read the selected ExternalDNS UID and require its `status.observedGeneration` to equal `metadata.generation`. Require `DeploymentAvailable=True`. Match the Deployment’s controller owner UID to that publisher and compare its Pod template’s effective Service source, reserved selector, hostname policy, and zone filters to the registration. Check that its controller has observed the current Deployment generation. At least one replica is desired, all desired replicas are updated and available, and no old publisher Pod is still running, including one terminating. Recheck the publisher and Deployment identities and generations before accepting enablement. If either changes, evaluate again. For credential-backed publishers, also require the credential check below before reporting Available. Apply the same checks for both subscription owners. The pinned Operator uses a Recreate Deployment and reports generation separately from availability. [Operator status implementation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L85) · [Pinned Deployment strategy](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L233-L235) · [Deployment rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#complete-deployment)

**Credential rollout on 1.3.12.** The Red Hat Operator copies the input Secret to an operand Secret and hashes the operand data onto its Pod template. For Infoblox the two projected WAPI keys are copied unchanged. From the desired key/value data, the OSAC backend controller computes the expected hash in memory using the pinned Operator algorithm. Compare it with `externaldns.olm.openshift.io/credentials-secret-hash` on the expected Deployment template and every active publisher Pod. Return the backend UID/generation, credential ID and data revision in hub feedback. Fulfillment compares them with its current binding and revision on a version-checked write, including after a controller restart. This uses the controller’s existing projected data and workload reads. A stale or missing marker keeps rotation pending even when the old Pod is healthy. Identical effective data can satisfy a new revision without a restart. Keep the digest and values out of OSAC status and logs. For another qualified provider or Operator version, verify how the projected keys translate into its effective rollout signal before enabling that configuration. [Operator Secret copy and provider handling](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/credentials-secret/credentials_secret.go#L100-L169) · [Pod template](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L211-L246) · [Digest calculation](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/deployment.go#L617-L635)

**Interpret feedback.** A successful Service write sets the public condition True/Requested. False/Disabled, False/NameConflict, False/ServiceError and False/BackendUnavailable report disabled naming, a known conflict, a local write failure or a backend preventing submission. Unknown/Pending means work is in progress. Fulfillment combines its own claim result with current hub feedback. After submission, a later shared outage appears in backend diagnostics. A provider-only error may be invisible for that name. [Publisher permissions](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/config/rbac/operand_role.yaml) · [Operator status](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L63)

In 0.6, the UI, CLI and API keep `Publication requested` after successful submission, including when a test client has verified the record. The longer-term goal is to surface the supported publisher’s result for the current allocation and revision. Reserve `Published` for a result that confirms ownership and the expected address in the selected view. Report failures or drift when the publisher identifies them.

**Guard rails.**

1. Use a unique PostgreSQL index on the normalized FQDN of winning live allocations. Waiting allocations may carry the same proposed name. The constraint spans registrations and views. Keep the same owner on a view move with unchanged FQDN.
2. Preserve the pending or submitted destination before superseding it. Copy history to `archived_external_ips.data` in the release transaction. A missing first observation leaves the UID unknown. A later observation for the old revision may complete its own history entry and cannot change the current status. A reservation that never acquired a claim has no publication attempt to withdraw.
3. On disable or release, stop issuing old publish intents. Project a newer withdrawal revision for every allocation that could have emitted a source. On the hub, serialize withdrawal with local writes, delete the owned Service using UID and resource-version preconditions, then confirm absence with a direct API read. Only then does the hub ExternalIP controller acknowledge `Withdrawn` on the existing ExternalIP feedback path with the hub UID, observed generation and withdrawal revision. Reconcile again after a restart or uncertain write outcome. Record the Service UID on withdrawal when observed. For a release with prior publication intent, deliver the withdrawal through the existing feedback path while the public finalizer is held, including when ordinary lifecycle feedback is suppressed during deletion. The hub finalizer verifies Service absence and attachment/NAT guards before asking Fabric to release the address. Persist the acknowledgement and history before freeing the claim or initiating Fabric address release. Releases without prior publication intent use the normal IP path. Existing attachment and NAT guards still apply.
   Fulfillment checks the saved publication attempt and matching acknowledgement before every deletion path that can remove the allocation finalizer. If Fulfillment cannot find the hub or its ExternalIP object and withdrawal is outstanding, it retains the finalizer, FQDN claim and cleanup history. The Cloud Infrastructure Admin can see the outstanding withdrawal in OSAC diagnostics. [Existing allocation deletion paths](https://github.com/osac-project/osac/blob/435bd4a20947aac9ba955910d81308979217afe0/fulfillment-service/internal/controllers/externalip/external_ip_reconciler_function.go#L259-L296)
4. Serialize tenant disablement with issuance of publication intents so the set to drain includes every prior destination attempt. To change or clear a domain, or re-enable after disablement, require the matching hub acknowledgement for every affected attempt. No acknowledgement is needed for an allocation that never received publication intent. Missing, stale or unreadable feedback returns `FailedPrecondition` and preserves the selection while background cleanup continues. Retry checks durable feedback, including for a concurrently released allocation. The old publisher retains access for asynchronous DNS cleanup. Switching writers for the same name and zone/view also requires the old owner to relinquish ownership or a qualified transfer.
5. To retire a used domain, the Cloud Infrastructure Admin closes the registration to new assignments in OSAC. The Cloud Provider Admin disables naming for the affected tenants. After the hub acknowledges withdrawal, the Cloud Provider Admin can clear or change those tenant selections in OSAC. The Cloud Infrastructure Admin reads `status.cleanup_revision` and lists that domain’s outstanding live and archived entries by domain ID. For each entry, the admin verifies directly or obtains evidence from the DNS team that the former allocation no longer owns the name in the intended view, including where a successor owns it. The admin submits the checked revision and evidence reference in a version-locked OSAC domain Update. In one transaction, Fulfillment compares the registration version and cleanup revision, verifies the references are drained, and stamps the exact checked entries with the authenticated actor, time and evidence. Return `Aborted` for a stale version and `FailedPrecondition` for outstanding use. No partial acknowledgement succeeds.
   Serialize domain deletion and every change to membership or ownership evidence under the same domain lock. Each material change advances the cleanup revision, including changes to an archived allocation. Carry verification across archival for an unchanged entry. A changed entry needs fresh evidence. Re-read the domain after paging. After a lost Update response, read the stored acknowledgement before retrying. Delete a used domain only while closed, drained and fully verified. An unused, unreferenced registration may be deleted directly. Fulfillment rejects backend deletion while any domain refers to it. Treat replacing a hosted zone’s provider ID as removing the old destination. Serialize that change, zone removals and backend retirement with registration and cleanup checks. Reject changes that would strand active domains or unverified former attempts, including archived allocations. Only after verified cleanup or handoff may OSAC delete the hub backend, its publisher and projected Secret and the infrastructure admin authorize revocation of last access. This applies even when another publisher serves the same zone and view under a different TXT owner ID.
6. Match feedback to the current hub ExternalIP UID, generation and DNS intent revision and compare the allocation version on write. If the observed UID changes, feedback for the old UID is stale even at the same generation. Compare intent revisions on hub writes and use resource-version preconditions. On a conflict or UID change, reread the durable allocation intent. A delayed withdrawal cannot mutate a successor’s claim or Service.

### Security Considerations

The installer enforces admission on the reserved publisher label across all namespaces watched, before activation. Restrict writes to selected Services to the trusted OSAC controller. Admission also permits the authenticated garbage collector to delete its owned child on parent deletion. Check old and new labels on update. Inventory preexisting matches against trusted allocations before activating or widening a publisher. Derive protected labels and annotations from system intent. Identify other hub publishers that could select these sources and block new enablement until the overlap is resolved. If another publisher selects OSAC Services, the Cloud Infrastructure Admin works with the team managing that publisher on OpenShift to exclude the reserved label with `DoesNotExist`. OSAC alerts the admin on later drift. The admin coordinates writers outside the hub inventory with the responsible DNS teams.

### Failure Handling and Recovery

| Failure | Recovery | Visible outcome |
|---|---|---|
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

### Risks and Mitigations

Old authoritative answers can direct clients to a reassigned address during an outage. Cached answers can persist until their TTL expires after deletion. Document both windows. Service removal precedes address release. An outage can extend the authoritative window beyond the publisher’s next reconciliation.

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

The 0.6 runtime-status question was resolved on December 2. Should automatic ExternalIP resources take their instance’s name and reject a second create in that project even when DNS is off? The current design preserves the existing allocation behavior and the approved D2 collision rule pending that discussion. Release qualification remains outstanding under [D4–D6](clarifications.md#decision-d4).

## Test Plan

The test runner queries DNS independently of the status available to tenants.

### Unit Tests

Check name shortening, scope separation, eligibility and feedback precedence. Exercise console rendering with a mock transport.

### Integration Tests

Exercise competing claims with PostgreSQL, controller writes with Envtest, owner-reference garbage collection with production admission on Kind, and controller permissions on Kind. Routine CI reads the reserved IPv4 and allocation-specific TXT from authoritative BIND9. Exercise same-name and same-IP reuse both with and without a publisher pass between Services. Both timings require the replacement's address and ownership. On disposable OpenShift, deployment QE exercises both subscription cases, including API bootstrap, permission boundaries, adding a backend, rotation and guarded removal. Verify that upgrade and uninstall preserve other consumers of the shared Operator. With equivalent effective configurations, one complete Infoblox qualification suffices. Repeat affected checks if build, destination or provider configuration differs.

### E2E Tests

QE runs manual release qualification in the Infoblox lab for detached reservations and automatic VM and bare-metal allocations. QE can script DNS lookups and cleanup checks. Resolve each name from a permitted outside client. Compare final ownership and address after delayed cleanup, including same-name and IP reuse. Record any observed interruption against D4.

## Graduation Criteria

**Runtime status (D5).** Verify that all three interfaces show `Publication requested` after submission, including when DNS publication succeeds and when a provider-only failure is invisible to OSAC. Verify OSAC claim conflicts and submission failures against their observed reasons.

**Release qualification (D6).** QE records the selected GA Operator and operand digests, the private Infoblox view and the permitted outside client’s resolver. With only ExternalIP naming enabled, verify the exact IPv4, ownership TXT, outside resolution and cleanup for a detached reservation and automatic VM and standalone bare-metal allocations. Record customer-visible status separately for each. Document the qualified configurations.

**Replacement ownership.** Exercise both handoff timings in BIND9 CI and the delayed replacement in the selected Infoblox view. If the ownership TXT still identifies the retired Service at the test deadline, the configuration fails the handoff even if the IPv4 is correct. Qualification under D4 requires a supported fix and a passing rerun for that configuration.

**0.6 release decision.** QE records the Operator and operand digests, provider configuration, view and results used for the offering. A failed, blocked or unrun handoff keeps ExternalIP naming disabled for that production configuration. If no supported combination qualifies, withhold ExternalIP naming from 0.6 production offerings. The rest of OSAC can ship. A narrower offering requires an explicit Feature-owner scope decision and qualification of the revised scope. The Cloud Infrastructure Admin uses the release qualification results when rolling out or upgrading the offering. Fulfillment checks publisher readiness on tenant enablement without maintaining a hardcoded build list or querying the DNS provider. The subscription owner follows the upgrade procedure below before promoting a build.

## Upgrade / Downgrade Strategy

The Cloud Infrastructure Admin rolls out additive storage, the hub DNSBackend CRD and controller, protected credential projection, hub ExternalIP fields, admission and RBAC before the Cloud Provider Admin enables naming for tenants. Existing tenants start disabled. Enablement processes eligible existing allocations in deterministic order. Before removing support, the Cloud Infrastructure Admin follows the domain retirement procedure in guard rail 5 while the last writer still has access.

**Operator upgrades.** For an installer-created production subscription the Cloud Infrastructure Admin approves the initial InstallPlan and subsequent plans after checking the target Operator and operand digests against QE’s qualification for the site. On a shared hub the OpenShift platform team retains its subscription policy and stages upgrades through its own approval or catalog promotion process. Agree on that process and its owner before enabling production naming. OSAC does not change a shared subscription.

The subscription owner monitors the running Operator and operand image digests against the site’s qualification record and alerts the Cloud Infrastructure Admin on divergence. If an unexpected build lacks qualification, the infrastructure admin closes affected domain registrations to new assignments and enablements. The Cloud Provider Admin disables naming for affected tenants through the existing withdrawal procedure. Keep the writer and credentials available for cleanup. The subscription owner restores a supported qualified configuration or obtains fresh QE qualification. The infrastructure admin then reopens verified domains and the provider admin can re-enable tenants. Numeric IP use continues throughout.

A future Red Hat External DNS Operator release could support a `DNSEndpoint` source and expose the upstream status conditions on that object. Source support alone enables a different way to request publication. With status support, OSAC could also show whether the publisher accepted the request and whether its reconciliation succeeded, failed or filtered the name. Match the observation to the current allocation, source UID, observed generation and publisher. A failure can apply to a batch, so expose a tenant-safe reason. A current `Ready=True / Programmed` is the publisher’s result. Use `Published` only with the ownership, address and view evidence specified in D5. Before switching live Services, qualify the handoff in BIND9 and the intended Infoblox view. The final A record must match the allocation and the TXT must identify the new source. A supported OSAC backend controller upgrade would coordinate the source change for its managed publisher. Protect the new objects and allow one status writer per endpoint. Qualify migration and rollback with the same TXT owner ID and the active source identity. [Red Hat source request](https://redhat.atlassian.net/browse/RFE-8112) · [Upstream condition semantics](https://github.com/kubernetes-sigs/external-dns/blob/a18afed503e7770361d437251423619626e1217b/docs/sources/crd.md) · [Proposed ownership fix](https://github.com/kubernetes-sigs/external-dns/pull/6833)

## Version Skew Strategy

Enable publication only after Fulfillment and the hub controller support backend projection, condition feedback and the new ExternalIP fields. Older clients continue to read ordinary allocation data. New clients show DNS information as unavailable on older servers.

## Support Procedures

The Cloud Provider Admin checks the tenant’s DNS setting in OSAC. The Cloud Infrastructure Admin searches live and archived allocations by backend, tenant, zone and FQDN in OSAC and inspects the Service and publisher on OpenShift. For a domain move blocked on local withdrawal, the Cloud Infrastructure Admin compares each allocation’s expected withdrawal revision with the last hub acknowledgement and local error. Before retiring the last writer, the admin obtains evidence of the A and TXT records in the intended view and records it in OSAC as described in guard rail 5.

For a planned hub decommission, the Cloud Infrastructure Admin drains the hub while it is reachable.

1. The Cloud Infrastructure Admin closes the hub’s publication domains in OSAC. The Cloud Provider Admin disables naming for the affected tenants and keeps it disabled through decommission. The Cloud Infrastructure Admin checks OSAC diagnostics for a persisted withdrawal acknowledgement matching each outstanding publication attempt on the hub. Disabling naming preserves reservations and attachments.
2. The Cloud Infrastructure Admin coordinates normal ExternalIP release with the tenants or controllers that own the allocations. Wait for Fabric address release to finish and for each corresponding hub ExternalIP object to disappear through normal deletion. If an address is still in use or release stalls, keep the hub registered and resolve the attachment, NAT dependency or cleanup failure before continuing.
3. The Cloud Infrastructure Admin keeps each departing publisher and its credentials available until the admin has obtained authoritative DNS evidence and recorded it in OSAC under guard rail 5. Each former record must be gone or owned by a qualified successor. Other publishers may keep serving their own records in that zone. After verified domain retirement, the admin removes the drained backends through OSAC, confirms their dedicated publishers and projected Secrets are gone, and preserves shared credentials and subscriptions still in use. Deregister the hub after both the address drain and DNS retirement are complete.

If the hub ExternalIP is permanently lost before acknowledging withdrawal, stop the drain. The Cloud Infrastructure Admin preserves the allocation and publisher configuration and escalates to networking support with the allocation ID and outstanding withdrawal revision. An authoritative DNS lookup alone cannot establish that the old Service can no longer publish or that Fabric released the address. Recovery of a lost hub networking object is outside the [Unified Networking support boundary](../OSAC-1433-unified-networking/design.md#non-goals).

## Infrastructure Needed

For release qualification, the Cloud Infrastructure Admin arranges an isolated Infoblox zone, restricted publisher credentials and an authorized external test client for QE. Version 1.3.12 uses the grid's default view. An OSAC domain registration cannot select a different view. QE verifies the actual view in the lab. The Cloud Infrastructure Admin verifies the intended view with the DNS team when onboarding the offering. [Named-view limitation](https://access.redhat.com/solutions/7148259)

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ cb8e5da9d
Final: revise @ design 0.16.0 - 5e62d34, workspace main @ 26d4c2b9c

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.16.0","ai_workflows":"5e62d34","source_repo":"26d4c2b9c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":280,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","respond","revise","respond","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
