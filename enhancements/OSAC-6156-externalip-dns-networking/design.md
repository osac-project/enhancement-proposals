---
title: managed-dns-names-for-externalip-allocations
authors:
  - tohughes@redhat.com
creation-date: 2026-12-01
last-updated: 2026-12-07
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

The Cloud Infrastructure Admin registers the DNS domains available to the OSAC cluster. For each tenant, the Cloud Provider Admin can enable ExternalIP naming and select one registered domain. Tenants can share a domain, use different suffixes within one zone, or use separate DNS zones.

Naming covers existing and new IPv4 reservations, including detached reservations, and automatic ExternalIPs for VMs and standalone bare-metal instances. OSAC supplies the hostname and reserved address to the generally available Red Hat OpenShift External DNS Operator. Its publisher reconciles the record with the configured DNS provider. Tenants see the assigned name and publication status. Administrators can investigate conflicts and outstanding cleanup.

Design for [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156). See the [PRD](prd.md).

## Motivation

An ExternalIP can exist before any workload uses it. DNS must follow the reservation across attachment changes and across failures of the DNS service.

### Goals

Use one Kubernetes publication interface across supported provider configurations. Keep DNS provider credentials with the Red Hat publisher. Qualify direct storage of records in Infoblox for the initial private-zone deployment.

### Non-Goals

This feature covers names owned by ExternalIP allocations. Guest DNS configuration, CaaS endpoints, custom aliases, IPv6 and tenant-managed records are outside its scope.

## Proposal

```mermaid
flowchart LR
  A["Tenant settings and ExternalIPs"] --> F["Fulfillment: Project token, claims and allocation history"]
  F --> H["Existing hub ExternalIP controller and its DNS Services"]
  H --> P["Red Hat ExternalDNS publisher"]
  P --> D["Provider authoritative DNS"]
  H -->|source and publisher observations| F
```

Fulfillment persists naming intent on the allocation. The OSAC ExternalIP controller maintains its Service and returns DNS observations through the existing ExternalIP feedback path. The Red Hat publisher reconciles the Service against its DNS provider.

### Workflow Description

1. The Cloud Infrastructure Admin registers each allowed suffix, authoritative destination and publisher in OSAC. One hub Operator can run multiple dedicated publishers. A domain selects one publisher. Several domains or tenants can share it when their zone permissions allow.
2. The Cloud Provider Admin selects a registered domain on Tenant and enables naming. Fulfillment checks current hub readiness for that domain. The Tenant Admin can read the setting and assigned suffix even before the first allocation.
3. Fulfillment assigns a name to each eligible allocation. Both privately routed and internet-routable addresses use the selected domain.
4. The UI, CLI and API show the allocation’s assigned name and the publication state supported by current evidence. DNS failures leave provisioning, attachment and use by IP independent.
5. Release, disablement or a domain move withdraws the source. Infrastructure admins can find every previously submitted destination after the allocation leaves inventory.

A **claim** is the exclusive right of an OSAC allocation to submit a normalized FQDN. **Publication** requests that name and IPv4 at a particular DNS authority and view. A persisted Project token distinguishes each tenant and full project path. The allocation and its archive retain its former destinations for cleanup.

The **source** is the Kubernetes object that supplies the name and IPv4 to the Red Hat ExternalDNS **publisher**. In OSAC 0.6, the OSAC operator creates an annotated Service for this purpose.

**Coexistence with CaaS.** The CaaS installer settings (`DNS_CLASS` and `DNS_ZONE`) select the DNS driver and zone used by Ansible Automation Platform (AAP) jobs. ClusterOrder owns `api.<cluster>.<base>` and `api-int.<cluster>.<base>` at the cluster API address, and `*.apps.<cluster>.<base>` at the ingress address. It holds the automatic endpoint attachment through required DNS cleanup. ExternalIP naming uses the tenant’s registered publication domain and its Red Hat publisher. Fulfillment identifies both automatic cluster allocations from system-set owner kind, owner ID and endpoint (`api` or `ingress`) and excludes them from ExternalIP publication. [CaaS DNS configuration](https://github.com/osac-project/osac/blob/faf6729fafd48e7111ed19647559aa9da47c45bb/osac-installer/docs/dns-backend.md) · [CaaS endpoint ownership and cleanup](../OSAC-2281-local-dns-backend-bind/design.md#endpoint-jobs-and-record-ownership)

When both paths write to the same DNS zone and view, the Cloud Infrastructure Admin chooses disjoint names and reviews them when either domain configuration changes. For example, `access.example.com` for reservations and `clusters.example.com` for cluster base domains can share the `example.com` zone. Keep reservation names clear of the cluster API names and outside each cluster’s `apps` subtree, where a more specific DNS name can change wildcard answers. If their managed names overlap, choose a different reservation suffix before enabling publication. Compare the proposed hostname and its ownership TXT name against known CaaS API names and application wildcard subtrees before either path writes. Recheck when either destination changes. Report a known overlap and withhold the conflicting write. Preserve disputed records and alert the infrastructure admin if an overlap appears later. OSAC checks its own inventory. Sites must coordinate concurrent or independent writers. [DNS wildcard matching](https://www.rfc-editor.org/rfc/rfc4592#section-3.3.3)

### API Extensions

Proposed interfaces below use the public REST prefix `/api/fulfillment/v1` and the corresponding gRPC services.

| ID | Interface and behavior | Decision |
|---|---|---|
| IC-1 | `DNSPublicationDomains` Create/Get/List/Update/Delete at `/dns_publication_domains`. The infrastructure admin registers even the first domain here. Destination and publisher are immutable. Update closes a registration to new assignments and records verified retirement evidence. | D1, D4, D6 |
| IC-2 | Existing `Tenants` create/update accepts `spec.dns.external_ip.enabled` and `spec.dns.external_ip.dns_publication_domain_id`. The tenant-scoped read exposes both fields and `status.dns.external_ip.assigned_suffix`. It works with naming off and no allocations. | D1, D4, D5 |
| IC-3 | `ExternalIPs` Get/List add output-only `status.dns` with `fqdn`, `state` and `reason`. Allocation state and address retain their existing meanings. | D1–D6 |
| IC-4 | Extend existing hub ExternalIP spec, status and feedback. Its controller watches the DNS Services it manages. One allocation-specific Service carries the selected name and IPv4. | D1–D6 |
| IC-5 | Extend `ExternalIPs/List` and `Get` for infrastructure diagnostics, including released allocations and former destinations. History is stored with the allocation and copied to its existing archive. | D4, D5 |
| IC-6 | The CLI reads allocation DNS status, edits tenant settings and manages domain registrations. Authorized admins can filter live and archived allocation history. | D1, D2, D4–D6 |
| IC-7 | Add names and status to External IPs, External IP DNS naming controls to tenant details, and domain management and cleanup diagnostics to provider administration. | D1, D2, D4–D6 |
| IC-8 | Installer Helm values and Enclave Wizard inputs optionally install the Operator or create named publishers. Site-managed publishers may also be registered by reference. | D1, D3, D6 |

The default own-tenant read uses the authorized `Tenants/List` projection. `Tenants/Get` remains available to roles granted that method. Malformed suffixes return `InvalidArgument`. An enable request requires a registered, open domain, running Red Hat Operator, and publisher available for its current generation. Validate its source, selector, admitted Services and actual zone scope. A stale `Available` condition or merely installed CRD is insufficient. If checks fail or cannot run, reject enablement with an actionable `FailedPrecondition`. Later outages preserve enabled intent, cleanup and address use.

Tenant updates mask only the writable leaves the caller changes. Explicit false disables naming while preserving the assigned domain. Once the tenant is disabled and its old Services are gone, a masked update of `spec.dns.external_ip.dns_publication_domain_id` with the value unset clears the assignment and its displayed suffix. Honor field presence on maskless updates. Reject masks that select the whole DNS block or output-only fields. Apply the same enablement checks to Tenant creation and updates. Tenant deletion removes its settings and preserves required cleanup history.

#### Proposed resource fields

| Resource | Fields and types | Ownership and validation |
|---|---|---|
| IC-1 · public `DNSPublicationDomain` | `id: string`, `metadata: Metadata`. The required string fields in the spec are `authority_view_id`, `zone`, `suffix`, `publisher_ref`. | An infrastructure admin supplies the immutable spec on Create. The authority/view ID identifies the same DNS namespace across registrations that can write the same records. The zone and suffix are normalized DNS names. The suffix must equal or lie beneath the zone at a label boundary. In 0.6, `publisher_ref` names the configured Red Hat `ExternalDNS` resource on the networking hub. Credentials stay with that publisher. |
| IC-4 · existing hub ExternalIP | DNS intent contains the FQDN, allocated IPv4, destination and publisher reference, derived from trusted allocation metadata. Feedback includes ExternalIP UID, observed generation, source namespace/name/UID, submission or withdrawal outcome, reason and observation time. | Match current object identity, generation and intent. Update only allocation DNS fields using an optimistic version check. |
| IC-5 · allocation history | Store allocation and tenant identity, domain, authority/view, zone, FQDN, publisher, source namespace/name/UID, last requested and observed timestamps, withdrawal outcome and safe reason for every submitted destination. | `ExternalIPs/List` accepts an infrastructure-only `dns_history_filter` for tenant, zone and FQDN plus `include_archived`. `Get` may include an archived allocation by ID with the same authorization. Match all filters on the same history entry. Default tenant reads expose only ordinary live allocation fields. |
| IC-8 · proposed Helm values | `externalDNS.installOperator` defaults to `false`. `externalDNS.publishers` defaults to `[]`. Each entry has a stable `name`, provider config, authorized `zones` and credential `secretRef` where the provider requires it. | `osac-deps` can subscribe the Operator. The publisher phase waits for approval, CRD, running Operator and webhook before creating resources. In reference-only mode the site owns the existing publisher. Helm refuses adoption by name. |

## UX Alignment

The existing External IPs table and details page read allocation data independently of attachment data. Label the field **External IP DNS name** wherever an attached VM and its reservation appear together. Use the same status labels and reasons across interfaces. [UX specification task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI design task](https://redhat.atlassian.net/browse/OSAC-8573)

| UI field | Proposed proto field | Rendering |
|---|---|---|
| `status.dns.fqdn` | `ExternalIPStatus.dns.fqdn` | Show the assigned name while waiting or in conflict. |
| `status.dns.state`, `reason` | `ExternalIPStatus.dns.state`, `reason` | Keep DNS status separate from Allocated and Attached. |
| Tenant DNS settings | `spec.dns.external_ip.enabled`, `status.dns.external_ip.assigned_suffix` (IC-2) | Label the fields **External IP DNS naming** and **External IP DNS suffix** in tenant details and CLI output. Show the suffix while disabled and before the first allocation. Show “No domain assigned” when the suffix is absent. |
| Provider diagnostics | IC-5 | Search current and archived reservations by tenant, zone and FQDN. Each matching destination shows local source state, time and reason. |

The UI consumes generated public bindings through its pinned API baseline. [Existing allocation hook](https://github.com/osac-project/osac/blob/cb8e5da9d/osac-ui/libs/ui-components/src/api/v1/external-ip-data.ts)

### Implementation Details/Notes/Constraints

| Change | Owning paths in the OSAC repository |
|---|---|
| Additive Tenant and ExternalIP fields, Project token, hub DNS intent and existing feedback | `proto/private/osac/private/v1/` and generated public contracts and bindings |
| Authorization, domain/tenant settings, allocation index and history, archive and hub projection | `fulfillment-service/internal/servers/`, `internal/database/migrations/`, `internal/controllers/` |
| ExternalIP controller and feedback, Service watch and RBAC | `osac-operator/api/v1alpha1/`, `internal/controller/`, `config/rbac/` |
| CLI commands and console views | `fulfillment-service/internal/cmd/cli/`, `osac-ui/libs/ui-components/src/api/v1/` and `osac-ui/libs/ui-components/src/components/` |
| Optional install, publisher defaults and admission | `osac-installer/charts/`, Helm defaults/schema and deployment docs. Track Enclave plugin schema uptake and Wizard rendering/validation after the installer task. |

**Assign the name.** Use the immutable reservation name or the trusted owning VM or bare-metal instance name. Persist it before its owner disappears. Backfill existing allocations from stored creator, owner and project metadata. Exclude system NAT reservations and automatic cluster endpoints. Leave ambiguous legacy origins visible to administrators for investigation. The automatic allocation keeps its existing resource name `auto-eip-<owner-id>`. To use an existing reservation, create the VM or standalone bare-metal instance with automatic external allocation off. Attach the reservation separately after endpoint readiness. A detached eligible reservation can already publish.

Use `<readable>.ext-<scope>.<suffix>`. On first use, Fulfillment generates five random lowercase base32 characters and stores a system-assigned, read-only token on the corresponding Project, including the tenant’s root Project. Five characters give 33,554,432 possible tokens. Serialize first assignment on the Project and enforce deployment-wide uniqueness on assigned tokens. Concurrent allocations reuse the stored value. If another pair already has the candidate token, Fulfillment draws again before assigning any name. Every reservation in the pair reuses the stored token. For example, `build-07.ext-k4m7s.access.example.com` and `payments.ext-k4m7s.access.example.com` share a project. The provider selects the registered suffix. OSAC 0.6 assigns the `ext-<scope>` label automatically.

Because OSAC stores the tenant/project identity separately from the DNS label, a future release could let the Cloud Provider Admin choose a vanity subdomain under the registered suffix. The allocation saves each FQDN and destination it actually submitted, including after project deletion. A later change to a naming policy can use the domain-move procedure to publish a new name and withdraw the saved one.

The 48-character limit applies to the readable first label. The Operator prepends `external-dns-a-` to that label for its ownership TXT record, bringing a 48-character label to the DNS limit of 63. For longer resource names, take the first 37 characters and trim trailing hyphens. Append a hyphen and the first ten lowercase hexadecimal digits of SHA-256 over the full original resource name in UTF-8. Keep the original resource name. At domain registration, validate that the complete ownership TXT name fits the DNS wire limit with a 48-character readable label and the nine-character project label. [Operator naming limits](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#length-of-the-domain-name)

**Claim the name.** At tenant enablement restore surviving claims for the same FQDN first. For an unclaimed FQDN, choose among existing eligible allocations by ExternalIP creation time, then lowest immutable allocation ID. Include allocated IPv4s regardless of attachment. Pending addresses compete when allocated. Serialize this initial selection with new claim attempts. Persist the winner before emitting a source. After enablement the first successful claim of a free name wins. Later VM, bare-metal and manual allocations cannot displace a holder. An allocation in conflict displays its proposed name, retains its IP and retries when the claim becomes free.

**Publish and recover.** Name the Service from the immutable allocation ID. Watch OSAC-managed DNS Services, including deletion events. Re-read current allocation intent before repair. Restore a missing or drifted source for a live claimant without reprovisioning its address. After disable or release leave it absent. A delayed delete uses the UID and resource version actually read. Distinct allocation IDs give replacements distinct sources even when both FQDN and IP repeat.

The dedicated publisher uses `spec.source.type: Service`, `spec.source.service.serviceType: [ClusterIP]`, `spec.source.hostnameAnnotation: Allow` and an exact `spec.source.labelFilter.matchLabels` for `osac.openshift.io/dns-publisher=<publisher-id>`. Omit `fqdnTemplate`. The Operator configures sync and TXT ownership. The selected Service is headless and selectorless, with `external-dns.alpha.kubernetes.io/hostname` and `external-dns.alpha.kubernetes.io/target` set by OSAC. Use a stable publisher name unique among writers to the same zone and view, including other hubs. The Operator derives the TXT owner ID from this name. Register the actual hosted zone or delegated child even if the publication suffix is narrower. [Operator Service filter](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L517-L541)

The Cloud Infrastructure Admin can opt into installing the Operator and named publishers, create publishers on an existing Operator, or reference existing compatible site-owned publishers. The site provisions and rotates provider Secrets in the Operator namespace. The Operator watches its Secret and rolls the publisher. At registration or configuration change, OSAC checks the selected publisher’s hub configuration and reports mismatches. The DNS admin verifies a write and withdrawal in the intended view on onboarding, destination changes and credential rotation, before retiring old access. Fulfillment requires no provider Secret or DNS reachability. Helm or site GitOps owns each publisher. Coordinate explicit ownership transfers and retain shared Operator resources while any consumer needs them.

**Interpret feedback.** Report Disabled, Pending, Publication requested, or Failed with an evidenced reason. An OSAC claim collision identifies a conflict. A shared outage appears as publisher diagnostics when the Operator reports it. A successful Service write establishes submission. Version 1.3.12 grants its publisher read-only Service access and exposes publisher-level health. Record-level provider failures and foreign ownership can remain invisible to OSAC. [Publisher permissions](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/config/rbac/operand_role.yaml) · [Operator status](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L63)

In 0.6, the UI, CLI and API keep `Publication requested` after successful submission, including when a test client has verified the record. The longer-term goal is to surface the supported publisher’s result for the current allocation and revision. Reserve `Published` for a result that confirms ownership and the expected address in the selected view. Report failures or drift when the publisher identifies them.

**Guard rails.**

1. Use a unique PostgreSQL index on the normalized FQDN of winning live allocations. Waiting allocations may carry the same proposed name. The constraint spans registrations and views. Keep the same owner on a view move with unchanged FQDN.
2. Save the old destination and source identity before changing intent. Copy history to `archived_external_ips.data` transactionally on release. Retain each former destination through outages and repeated moves.
3. On release the existing ExternalIP finalizer waits for the source Service to disappear before freeing the claim or asking Fabric to release the IPv4. Existing attachment and NAT guards still apply. DNS withdrawal continues asynchronously.
4. To move domains, disable tenant naming, withdraw its old Services in the background, select the new domain and re-enable. A domain switch while naming is on or while old Services remain returns `FailedPrecondition`. Every retry checks current state. The UI and CLI explain a pending withdrawal. The old publisher retains access for cleanup. Changing writers for the same name in the same zone/view requires the old owner to relinquish ownership or a qualified transfer.
5. To retire a registration, close it, clear tenant selections and drain live references. For outstanding withdrawals the DNS admin verifies the former allocation no longer owns each name in the intended view. A replacement may own it. The infrastructure admin acknowledges the checked entries and evidence reference using a version-checked domain update. Record actor and time, recheck for intervening use, then allow deletion. Drain all dependent domains before removing a shared writer, its last credential or the feature on downgrade.
6. Match feedback to current hub UID, generation and DNS intent and compare the allocation version on write. After recreation an old UID is stale even at the same generation. A delayed withdrawal cannot mutate a successor’s claim or Service.

### Security Considerations

The installer enforces admission on the reserved publisher label across all namespaces watched, before activation. Restrict create, update and delete of selected Services to the trusted OSAC controller. Check old and new labels on update. Inventory preexisting matches against trusted allocations before activating or widening a publisher. Derive protected labels and annotations from system intent. Identify other hub publishers that could select these sources and block new enablement until the overlap is resolved. A site publisher can exclude the reserved label with `DoesNotExist`. Alert on later drift. DNS admins coordinate writers outside the hub inventory.

### Failure Handling and Recovery

| Failure | Recovery | Visible outcome |
|---|---|---|
| Local claim conflict or Service submission failure | Retry when the claim or hub becomes available. | Tenant sees the proposed name and DNS failure reason. The IP remains usable. Infrastructure admins see the hub cause. |
| Publisher or domain configuration becomes unavailable, or the DNS provider rejects a submitted name | Preserve source intent and cleanup. Infrastructure or DNS admin restores the registered configuration or investigates a foreign record. | Report shared hub health to authorized admins. A submitted allocation can remain at Publication requested. |
| Source deletion or former-zone access fails | Retry local deletion, retain old destination and writer. | Admin sees the failed step. Local removal gates IP release and domain changes. Authoritative cleanup may outlast both. |
| Claim holder releases | Withdraw its source and recheck contenders. | A waiting allocation retries its original FQDN. |

### RBAC / Tenancy

Enforce tenant scope on resource reads before filtering. Tenant Users see their authorized allocations. Tenant Admins read their own tenant’s setting and suffix through an authorized tenant-scoped read without broad `Tenants/Get`. The Cloud Provider Admin edits Tenant. The Cloud Infrastructure Admin registers and retires domains and searches DNS history. Provider-only reasons, former owners and archived entries stay off tenant-facing results. Stamp hub objects with trusted tenant and owner-reference annotations.

### Observability and Monitoring

Correlate allocation ID, hub UID/generation, publisher and Service identity in structured logs. Expose which local step failed and its observation time. Keep provider credentials and raw provider errors out of tenant results.

Count source submission and deletion failures and transitions into claim conflict. Report outstanding withdrawals and age from their original request time. In diagnostics distinguish failed local deletion, local withdrawal awaiting DNS verification, and an audited site verification.

### Risks and Mitigations

Old authoritative answers can direct clients to a reassigned address during an outage. Cached answers can persist until their TTL expires after deletion. Document both windows. Service removal precedes address release. An outage can extend the authoritative window beyond the publisher’s next reconciliation.

Recreating a VM with the same name in the same tenant, project and publication domain produces the same FQDN. An allocator that selects the first free address, such as Netris, can also return the just-released IPv4. Detaching and reattaching a surviving reservation keeps its existing Service. [Netris address selection](https://github.com/osac-project/osac/blob/cb8e5da9d3140762fab258f2ca4095f5c4443f69/osac-aap/collections/ansible_collections/osac/templates/roles/netris/tasks/create_external_ip.yaml#L2-L5)

The publisher in 1.3.12 polls every 60 seconds by default. If the old Service disappears and its replacement appears between polls, or while DNS writes are unavailable, the old records can survive the handoff. In a BIND9 check with the pinned publisher and the same FQDN and IPv4, the A record stayed correct while the ownership TXT still named the retired Service after three reconciliations. When the publisher removed the old records first, the TXT named the replacement. Qualify the final address and ownership together. [Publisher defaults](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L329-L332) · [Publisher update logic](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

In a local BIND9 check, the planner, TXT registry and RFC 2136 provider from upstream PR #6833 received simulated Kubernetes source records. With the same FQDN, IPv4 and publisher ID, the ownership TXT changed to the replacement source for both a Service-to-Service handoff and a Service-to-`DNSEndpoint` handoff. Disabling only the resource-label comparison reproduced the stale TXT for the Service replacement. This handoff is a release qualification gate. The selected supported Red Hat build must pass both BIND9 timings and the delayed replacement in the intended Infoblox view before the offering qualifies for same-name/same-IP replacement. [Tested upstream commit](https://github.com/kubernetes-sigs/external-dns/pull/6833/commits/a6d0e428edfca95fd6e4067ba12182eaa89e1eff)

### Drawbacks

On the evaluated build, runtime source withdrawal cannot confirm authoritative removal. Safely retiring the last writer for previously used domains requires DNS-admin verification.

## Alternatives (Not Implemented)

- A provider-specific OSAC client duplicates credential handling and assumes access to the provider network.
- An unreleased upstream controller adds a separate support dependency.
- Delegating a child zone to CoreDNS moves authoritative records away from Infoblox in the initial deployment.

## Open Questions

The 0.6 runtime-status question was resolved on December 2. The remaining work is release qualification under [D4–D6](clarifications.md#decision-d4).

## Test Plan

The test runner queries DNS independently of the status available to tenants.

### Unit Tests

Check name shortening, scope separation, eligibility and feedback precedence. Exercise console rendering with a mock transport.

### Integration Tests

Exercise competing claims with PostgreSQL, Service ownership with Envtest, and controller permissions on Kind. Routine CI reads the reserved IPv4 and allocation-specific TXT from authoritative BIND9. Exercise same-name and same-IP reuse both with and without a publisher pass between Services. Both timings require the replacement's address and ownership. Exercise all three install/reference choices and site-owned resources across upgrade and uninstall on disposable OpenShift. With equivalent effective configurations, one complete Infoblox qualification suffices. Repeat affected checks if build, destination or provider configuration differs.

### E2E Tests

QE runs manual release qualification in the Infoblox lab for detached reservations and automatic VM and bare-metal allocations. QE can script DNS lookups and cleanup checks. Resolve each name from a permitted outside client. Compare final ownership and address after delayed cleanup, including same-name and IP reuse. Record any observed interruption against D4.

## Graduation Criteria

**Runtime status (D5).** Verify that all three interfaces show `Publication requested` after submission, including when DNS publication succeeds and when a provider-only failure is invisible to OSAC. Verify OSAC claim conflicts and submission failures against their observed reasons.

**Release qualification (D6).** Record the selected GA Operator and operand digests, the private Infoblox view and the permitted outside client’s resolver. With only ExternalIP naming enabled, verify the exact IPv4, ownership TXT, outside resolution and cleanup for a detached reservation and automatic VM and standalone bare-metal allocations. Record customer-visible status separately for each. Document the qualified configurations.

**Replacement ownership.** Exercise both handoff timings in BIND9 CI and the delayed replacement in the selected Infoblox view. If the ownership TXT still identifies the retired Service at the test deadline, the configuration fails the handoff even if the IPv4 is correct. Qualification under D4 requires a supported fix and a passing rerun for that configuration.

## Upgrade / Downgrade Strategy

Roll out additive storage, hub ExternalIP fields, admission and RBAC before enabling naming. Existing tenants start disabled. Enablement processes eligible existing allocations in deterministic order. Before removing support, close affected registrations, drain references, verify outstanding ownership and record the acknowledgements while the last writer still has access.

A future Red Hat release could support a `DNSEndpoint` source and expose the upstream status conditions on that object. Source support alone enables a different way to request publication. With status support, OSAC could also show whether the publisher accepted the request and whether its reconciliation succeeded, failed or filtered the name. Match the observation to the current allocation, source generation and publisher. A failure can apply to a batch, so expose a tenant-safe reason. A current `Ready=True / Programmed` is the publisher’s result. Use `Published` only with the ownership, address and view evidence specified in D5. Before switching live Services, qualify the handoff in BIND9 and the intended Infoblox view. The final A record must match the allocation and the TXT must identify the new source. The Helm or GitOps owner would change the source. Protect the new objects and allow one status writer per endpoint. Qualify migration and rollback with the same TXT owner ID and the active source identity. [Red Hat source request](https://redhat.atlassian.net/browse/RFE-8112) · [Upstream condition semantics](https://github.com/kubernetes-sigs/external-dns/blob/a18afed503e7770361d437251423619626e1217b/docs/sources/crd.md) · [Proposed ownership fix](https://github.com/kubernetes-sigs/external-dns/pull/6833)

## Version Skew Strategy

Enable publication only after Fulfillment and the hub controller support the new ExternalIP fields. Older clients continue to read ordinary allocation data. New clients show DNS information as unavailable on older servers.

## Support Procedures

Check the tenant setting, current Service and publisher health. Infrastructure admins search the allocation and archive by tenant, zone and FQDN. For a domain move blocked on local withdrawal, inspect the saved Service deletion outcome. DNS admins verify address and TXT ownership from the intended view, particularly before last-writer retirement.

## Infrastructure Needed

Provide an isolated Infoblox zone, restricted publisher credentials and a permitted external test client. Version 1.3.12 uses the grid's default view. An OSAC domain registration cannot select a different view. Confirm the site's actual view before enabling the offering. [Named-view limitation](https://access.redhat.com/solutions/7148259)

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ cb8e5da9d
Final: respond @ design 0.16.0 - 5e62d34, workspace main @ 26d4c2b9c

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.16.0","ai_workflows":"5e62d34","source_repo":"26d4c2b9c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":280,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
