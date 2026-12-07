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
  A["OSAC UI, CLI and API"] --> F["Fulfillment: new DNS settings, claims and work records"]
  F --> H["Networking hub: new DNS work controller and Services"]
  H --> P["Red Hat ExternalDNS publisher"]
  P --> D["Provider authoritative DNS"]
  H -->|source and publisher observations| F
```

Fulfillment owns assignment and persists unfinished work. The OSAC operator manages publication Services. Red Hat's publisher compares those Services with provider records and applies changes.

### Workflow Description

1. The Cloud Infrastructure Admin installs the GA Operator and registers each allowed domain with its configured publisher. One `ExternalDNS` publisher can serve several zones when its provider credentials allow writes to each. For zones that require different credentials, the admin configures separate publishers with their own provider Secrets. [Operator provider and zone settings](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L53-L103) · [Supported provider configuration](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html-single/networking_operators/index)
2. The Cloud Provider Admin selects a registered domain in the tenant's DNS settings and enables naming. The Tenant Admin can read both settings before the first allocation and while naming is off.
3. Fulfillment assigns a name to each eligible allocation. Both privately routed and internet-routable addresses use the selected domain.
4. The UI, CLI and API show the allocation’s assigned name and the publication state supported by current evidence. DNS failures leave provisioning, attachment and use by IP independent.
5. Release, disablement or a domain change starts cleanup. The Cloud Infrastructure Admin can find the work after the original allocation leaves inventory.

A **name claim** reserves a normalized FQDN for one owner across the OSAC cluster. A **publication** places that name and its address in a specific DNS authority and view. In 0.6 the owner is an ExternalIP allocation. Its name contains a **scope token** shared by allocations in the same tenant and full project path. Fulfillment stores the **work** needed to publish or withdraw the record. Its immutable **work ID** identifies one publication lifetime. Its **revision** increases when desired state changes and stays the same on retry.

The **source** is the Kubernetes object that supplies the name and IPv4 to the Red Hat ExternalDNS **publisher**. In OSAC 0.6, the OSAC operator creates an annotated Service for this purpose.

**Coexistence with CaaS.** The CaaS installer settings (`DNS_CLASS` and `DNS_ZONE`) select the DNS driver and zone used by Ansible Automation Platform (AAP) jobs. ClusterOrder owns `api.<cluster>.<base>` and `api-int.<cluster>.<base>` at the cluster API address, and `*.apps.<cluster>.<base>` at the ingress address. It holds the automatic endpoint attachment through required DNS cleanup. ExternalIP naming uses the tenant’s registered publication domain and its Red Hat publisher. Fulfillment identifies both automatic cluster allocations from system-set owner kind, owner ID and endpoint (`api` or `ingress`) and excludes them from ExternalIP publication. [CaaS DNS configuration](https://github.com/osac-project/osac/blob/faf6729fafd48e7111ed19647559aa9da47c45bb/osac-installer/docs/dns-backend.md) · [CaaS endpoint ownership and cleanup](../OSAC-2281-local-dns-backend-bind/design.md#endpoint-jobs-and-record-ownership)

When both paths write to the same DNS zone and view, the Cloud Infrastructure Admin chooses disjoint names and reviews them when either domain configuration changes. For example, `access.example.com` for reservations and `clusters.example.com` for cluster base domains can share the `example.com` zone. Keep reservation names clear of the cluster API names and outside each cluster’s `apps` subtree, where a more specific DNS name can change wildcard answers. If their managed names overlap, choose a different reservation suffix before enabling publication. The OSAC allocation claim only arbitrates between reservations. [DNS wildcard matching](https://www.rfc-editor.org/rfc/rfc4592#section-3.3.3)

### API Extensions

Proposed interfaces below use the public REST prefix `/api/fulfillment/v1` and the corresponding gRPC services.

| ID | Interface and behavior | Decision |
|---|---|---|
| IC-1 | `DNSPublicationDomains` Create/Get/List/Delete at `/dns_publication_domains`. Each immutable entry identifies the DNS destination by canonical authority/view, zone and suffix, and selects the publisher for ExternalIP records there. | D1, D4, D6 |
| IC-2 | `TenantDNSSettings` Get/Update at `/tenant_dns_settings/{id}`, one resource per tenant. The provider sets `spec.external_ip.enabled` (bool, defaults to false) and `spec.external_ip.domain_id` (string). Get returns the registered domain’s `spec.suffix` in the output-only `status.external_ip.assigned_suffix` (optional string). Disabling ExternalIP naming retains the domain and suffix. Get omits the suffix until a domain is assigned. | D1, D4, D5 |
| IC-3 | `ExternalIPs` Get/List add output-only `status.dns` with `fqdn`, `state` and `reason`. Allocation state and address retain their existing meanings. | D1–D6 |
| IC-4 | Fulfillment requests publication or withdrawal. The hub operator reconciles one source per publication lifetime and returns feedback for the work ID and revision. | D1–D6 |
| IC-5 | Provider-authorized `ExternalIPDNSOperations` Get/List at `/external_ip_dns_operations`. Filter by tenant, zone, FQDN and outcome. Include former domain, allocation ID, reason and observation time. | D4, D5 |
| IC-6 | Extend `osac get externalips` and `osac describe externalip`. Tenant DNS settings commands show External IP DNS naming and its suffix and let authorized callers edit its enablement and domain. Add get for operations and create/get/delete for domains. | D1, D2, D4–D6 |
| IC-7 | Add names and status to External IPs, External IP DNS naming controls to tenant details, and domain management and cleanup diagnostics to provider administration. | D1, D2, D4–D6 |

Reject invalid suffixes with `InvalidArgument`. Enabling requires a registered domain. Reject removal of a referenced domain with `FailedPrecondition` and identify the affected records for authorized callers.

Each tenant DNS capability has its own settings. The CLI and console send an update mask naming only the writable leaves the admin edited. For example, disabling ExternalIP naming sets `spec.external_ip.enabled` to false and masks only that path. Fulfillment preserves the domain assignment and all other settings. For maskless updates, both writable fields track presence so Fulfillment applies only supplied leaves, including an explicit false. An explicit mask that selects an entire settings block or an output-only field returns `InvalidArgument`.

#### Proposed resource fields

| Resource | Fields and types | Ownership and validation |
|---|---|---|
| IC-1 · public `DNSPublicationDomain` | `id: string`, `metadata: Metadata`. The required string fields in the spec are `authority_view_id`, `zone`, `suffix`, `publisher_ref`. | An infrastructure admin supplies the immutable spec on Create. The authority/view ID identifies the same DNS namespace across registrations that can write the same records. The zone and suffix are normalized DNS names. The suffix must equal or lie beneath the zone at a label boundary. In 0.6, `publisher_ref` names the configured Red Hat `ExternalDNS` resource on the networking hub. Credentials stay with that publisher. |
| IC-4 · private work and hub `DNSPublication.spec` | `work_id`, `domain_id`, `publisher_ref`, `fqdn` and `ipv4` are required strings. The required `owner` reference has string fields `kind` and `id`. `revision: int64` starts at 1. `desired_presence` is an enum with values Present and Absent. The namespaced CRD uses the corresponding camelCase JSON fields. | Fulfillment writes desired state from the claim and the saved domain. IDs are nonempty, the FQDN is within the registered suffix, and the address is the allocation's IPv4. The work ID and owner reference are immutable. Fulfillment sets the owner from the trusted allocation (`kind: ExternalIP` and its immutable ID). Withdrawal uses the saved FQDN, domain and publisher even after the tenant moves. |
| IC-4 · hub `status` and private feedback | The operator reports `observedRevision: int64`, `sourceOutcome` (Applied, Withdrawn or Failed), `reason: string` and `observedAt: metav1.Time` through the CRD status subresource. Private feedback carries the work ID, matching revision, outcome, reason and a protobuf `Timestamp`. | The operator owns observations. Fulfillment accepts feedback only for the current work ID and revision and updates DNS fields only. An absent observation leaves work pending. Applied and Withdrawn describe the Service operation. |
| IC-5 · public `ExternalIPDNSOperation` | The work ID is the resource `id: string`. Each read returns saved `tenant_id`, `allocation_id`, `domain_id`, `zone` and `fqdn` strings, `revision: int64`, the desired-presence enum, and an outcome enum (Pending, SourceSubmitted, SourceFailed, CleanupAwaitingConfirmation or CleanupConfirmed). A successful Service withdrawal yields CleanupAwaitingConfirmation. CleanupConfirmed requires evidence of authoritative removal for that publication. `reason: string` and `observed_at: google.protobuf.Timestamp` describe the latest observation when present. | Fulfillment derives this output-only view from persisted work and feedback. Get and List enforce the provider's scope before applying filters. The saved domain, zone and FQDN remain readable after allocation release or a domain move. |

## UX Alignment

The existing External IPs table and details page read allocation data independently of attachment data. Label the field **External IP DNS name** wherever an attached VM and its reservation appear together. Use the same status labels and reasons across interfaces. [UX specification task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI design task](https://redhat.atlassian.net/browse/OSAC-8573)

| UI field | Proposed proto field | Rendering |
|---|---|---|
| `status.dns.fqdn` | `ExternalIPStatus.dns.fqdn` | Show the assigned name while waiting or in conflict. |
| `status.dns.state`, `reason` | `ExternalIPStatus.dns.state`, `reason` | Keep DNS status separate from Allocated and Attached. |
| Tenant DNS settings | `spec.external_ip.enabled`, `status.external_ip.assigned_suffix` (IC-2) | Label the fields **External IP DNS naming** and **External IP DNS suffix** in tenant details and CLI output. Show the suffix while disabled and before the first allocation. Show “No domain assigned” when the suffix is absent. |
| Provider diagnostics | IC-5 | Gate actions and reads by permission. |

The UI consumes generated public bindings through its pinned API baseline. [Existing allocation hook](https://github.com/osac-project/osac/blob/cb8e5da9d/osac-ui/libs/ui-components/src/api/v1/external-ip-data.ts)

### Implementation Details/Notes/Constraints

| Change | Owning paths in the OSAC repository |
|---|---|
| Public domain, operation and allocation contracts and private work and feedback contracts | `proto/public/osac/public/v1/` and `proto/private/osac/private/v1/` |
| API authorization, claims, persisted work and projection to the hub | `fulfillment-service/internal/servers/`, `fulfillment-service/internal/database/migrations/` and `fulfillment-service/internal/controllers/` |
| Hub work CRD, Service reconciliation, feedback and controller permissions | `osac-operator/api/v1alpha1/`, `osac-operator/internal/controller/` and `osac-operator/config/rbac/` |
| CLI commands and console views | `fulfillment-service/internal/cmd/cli/`, `osac-ui/libs/ui-components/src/api/v1/` and `osac-ui/libs/ui-components/src/components/` |

**Assign the name.** Use the immutable reservation name or the trusted owning VM or bare-metal instance name. Persist it before its owner disappears. Backfill existing allocations from stored creator, owner and project metadata. Exclude system NAT reservations and automatic cluster endpoints. Leave ambiguous legacy origins visible to administrators for investigation.

Use `<readable>.ext-<scope>.<suffix>`. On first use, Fulfillment generates five random lowercase base32 characters and stores the token for the tenant and full project path. Five characters give 33,554,432 possible tokens. PostgreSQL enforces uniqueness on the tenant/path pair and separately on the token. Concurrent assignments for one pair reuse the winning row. If another pair already has the candidate token, Fulfillment draws again before assigning any name. Every reservation in the pair reuses the stored token. For example, `build-07.ext-k4m7s.access.example.com` and `payments.ext-k4m7s.access.example.com` share a project. The provider selects the registered suffix. OSAC 0.6 assigns the `ext-<scope>` label automatically.

Because OSAC stores the tenant/project identity separately from the DNS label, a future release could let the Cloud Provider Admin choose a vanity subdomain under the registered suffix. Each publication saves its assigned FQDN for the entire lifetime of that work. A later change to a naming policy can use the domain-move procedure to publish a new name and withdraw the saved one.

The 48-character limit applies to the readable first label. The Operator prepends `external-dns-a-` to that label for its ownership TXT record, bringing a 48-character label to the DNS limit of 63. For longer resource names, take the first 37 characters and trim trailing hyphens. Append a hyphen and the first ten lowercase hexadecimal digits of SHA-256 over the full original resource name in UTF-8. Keep the original resource name. At domain registration, validate that the complete ownership TXT name fits the DNS wire limit with a 48-character readable label and the nine-character project label. [Operator naming limits](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/README.md#length-of-the-domain-name)

**Request publication.** ExternalIP reconciliation determines eligibility, formats the FQDN, and supplies the reserved IPv4 and immutable owner reference. Fulfillment validates the name against the registered domain, acquires the private `DNSNameClaim`, and projects one `DNSPublication` to the hub per work ID. The publication controller consumes the supplied FQDN and address and reports the observed revision and source outcome. Fulfillment uses the saved owner to route the result to the allocation.

The normalized name claim, typed owner, work ID and revision checks are independent of how a publisher writes DNS records. Another capability can reuse them with its own name format, address source and publisher. For ExternalIP, the hub controller uses the saved Red Hat publisher reference to select the Service configuration. Its Applied and Withdrawn outcomes describe those Service changes.

The Cloud Infrastructure Admin configures the publisher's `spec.source.service.serviceType: [ClusterIP]`, selects OSAC's label and allows hostname annotations. The 1.3.12 Service filter defaults to `LoadBalancer`. The OSAC operator creates a labeled, selectorless headless Service. It sets `external-dns.alpha.kubernetes.io/hostname` to the FQDN and `external-dns.alpha.kubernetes.io/target` to the allocated IPv4. The Service survives moves and detachment. [Operator Service filter](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/api/v1beta1/externaldns_types.go#L517-L541) · [Service source](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/source/service.go#L456-L505)

**Interpret feedback.** Report Disabled, Pending, Publication requested, or Failed with an evidenced reason. An OSAC claim collision identifies a conflict. A shared outage appears as publisher diagnostics when the Operator reports it. A successful Service write establishes submission. Version 1.3.12 grants its publisher read-only Service access and exposes publisher-level health. Record-level provider failures and foreign ownership can remain invisible to OSAC. [Publisher permissions](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/config/rbac/operand_role.yaml) · [Operator status](https://github.com/openshift/external-dns-operator/blob/e04ebcb341cd0c4bb47e30b657cf2979846e0e9f/pkg/operator/controller/externaldns/status.go#L33-L63)

In 0.6, the UI, CLI and API keep `Publication requested` after successful submission, including when a test client has verified the record. The longer-term goal is to surface the supported publisher’s result for the current allocation and revision. Reserve `Published` for a result that confirms ownership and the expected address in the selected view. Report failures or drift when the publisher identifies them.

**Guard rails.**

1. Enforce one active `DNSNameClaim` per normalized FQDN cluster-wide with an atomic PostgreSQL uniqueness constraint. Registrations in different authorities or views compete for the same FQDN. A losing owner retains its proposed name and retries. If the same owner moves that FQDN between distinct views, retain its claim and track publication and withdrawal against their respective views. Equivalent registrations for the same destination reuse the existing publication when the publisher is unchanged.
2. Persist work and the desired revision transactionally with each claim transition. Commit retirement before deleting allocation state. Keep the old domain and publisher reachable for retries.
3. Derive Service names from immutable publication IDs. Make retries idempotent. Use Kubernetes UID preconditions for deletion and discard feedback for an obsolete revision.
4. Withdraw the old Service before handing the claim to a successor with its own Service name. Replay persisted work after restart. Service deletion confirms submission of cleanup. Authoritative completion needs separate evidence.
5. Preserve scope tokens, naming inputs and surviving claim priority across disable/re-enable. Reconcile survivors before admitting new contenders for their names. A domain move retains old cleanup independently.
6. Apply private feedback with a DNS-only field mask and compare the work revision. An obsolete observation cannot overwrite the current allocation or its networking status.

### Security Considerations

Restrict writes to selected Services to the OSAC controller. Where other identities can create Services, use hub admission to reserve the selection label across watched namespaces. Give each publisher a distinct selector and TXT owner. Tenants cannot set publisher annotations through OSAC.

### Failure Handling and Recovery

| Failure | Recovery | Visible outcome |
|---|---|---|
| Source write or deletion fails | Retry the same publication ID. | Pending or Failed with a source error. |
| DNS access fails after submission | Keep the desired source or its withdrawal in effect. Red Hat retries reconciliation. | Last evidenced state and available publisher health. |
| Access to the old zone fails | Retain the work, zone reference and publisher. Resume on recovery. | Cleanup remains discoverable after release or migration. |
| Claim owner releases the name | Reconcile waiting claims after source withdrawal. | The next claimant retries its original name. |

### RBAC / Tenancy

Enforce isolation server-side on Get, List and Update. Tenant Users need allocation read permission. Tenant Admins need only their own tenant's settings read permission to see its assigned suffix. Provider roles receive separate grants for settings, domain administration and diagnostics. Reject unauthorized writes with `PermissionDenied`. Scope lists before filtering. Stamp hub work with `osac.openshift.io/tenant` and `osac.openshift.io/owner-reference` from trusted allocation metadata.

### Observability and Monitoring

Correlate work ID, revision and publisher in structured logs. Show the last observed reason in diagnostics. Keep Secrets and raw provider errors out of tenant responses.

Count failed Service writes and withdrawals by operation. Count claim conflicts when an allocation enters conflict so each retry does not count as a new incident. From persisted work, report the number of pending cleanups and the age of the oldest, measured from the original withdrawal request. These measurements remain available after allocation release. An administrator can use the work ID in diagnostics to distinguish a failed Service deletion from a successful withdrawal still awaiting authoritative evidence.

### Risks and Mitigations

Old authoritative answers can direct clients to a reassigned address during an outage. Cached answers can persist until their TTL expires after deletion. Document both windows.

Recreating a VM with the same name in the same tenant, project and publication domain produces the same FQDN. An allocator that selects the first free address, such as Netris, can also return the just-released IPv4. Detaching and reattaching a surviving reservation keeps its existing Service. [Netris address selection](https://github.com/osac-project/osac/blob/cb8e5da9d3140762fab258f2ca4095f5c4443f69/osac-aap/collections/ansible_collections/osac/templates/roles/netris/tasks/create_external_ip.yaml#L2-L5)

The publisher in 1.3.12 polls every 60 seconds by default. If the old Service disappears and its replacement appears between polls, or while DNS writes are unavailable, the old records can survive the handoff. In a BIND9 check with the pinned publisher and the same FQDN and IPv4, the A record stayed correct while the ownership TXT still named the retired Service after three reconciliations. When the publisher removed the old records first, the TXT named the replacement. Qualify the final address and ownership together. [Publisher defaults](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/pkg/apis/externaldns/types.go#L329-L332) · [Publisher update logic](https://github.com/openshift/external-dns/blob/dcf21fb2300736122b156d0977d34cf4ec7f9779/plan/plan.go#L219-L229)

In a local BIND9 check, the planner, TXT registry and RFC 2136 provider from upstream PR #6833 received simulated Kubernetes source records. With the same FQDN, IPv4 and publisher ID, the ownership TXT changed to the replacement source for both a Service-to-Service handoff and a Service-to-`DNSEndpoint` handoff. Disabling only the resource-label comparison reproduced the stale TXT for the Service replacement. Qualification still requires the selected Red Hat build and the intended Infoblox view. [Tested upstream commit](https://github.com/kubernetes-sigs/external-dns/pull/6833/commits/a6d0e428edfca95fd6e4067ba12182eaa89e1eff)

### Drawbacks

OSAC can retain unconfirmed cleanup indefinitely with the inspected release. This can prevent removal of the former domain configuration.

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

Exercise competing claims with PostgreSQL, Service ownership with Envtest, and controller permissions on Kind. Routine CI reads the reserved IPv4 and allocation-specific TXT from authoritative BIND9. Exercise same-name and same-IP reuse both with and without a publisher pass between Services. Both timings require the replacement's address and ownership.

### E2E Tests

QE runs manual release qualification in the Infoblox lab for detached reservations and automatic VM and bare-metal allocations. QE can script DNS lookups and cleanup checks. Resolve each name from a permitted outside client. Compare final ownership and address after delayed cleanup, including same-name and IP reuse. Record any observed interruption against D4.

## Graduation Criteria

**Runtime status (D5).** Verify that all three interfaces show `Publication requested` after submission, including when DNS publication succeeds and when a provider-only failure is invisible to OSAC. Verify OSAC claim conflicts and submission failures against their observed reasons.

**Release qualification (D6).** Record the selected GA Operator and operand digests, the private Infoblox view and the permitted outside client’s resolver. With only ExternalIP naming enabled, verify the exact IPv4, ownership TXT, outside resolution and cleanup for a detached reservation and automatic VM and standalone bare-metal allocations. Record customer-visible status separately for each. Document the qualified configurations.

**Replacement ownership.** Exercise both handoff timings in BIND9 CI and the delayed replacement in the selected Infoblox view. If the ownership TXT still identifies the retired Service at the test deadline, the configuration fails the handoff even if the IPv4 is correct. Qualification under D4 requires a supported fix and a passing rerun for that configuration.

## Upgrade / Downgrade Strategy

Migrate storage and install RBAC before enabling naming. Existing tenants start disabled. Enabling enumerates existing allocations. Before downgrade, disable publication and drain outstanding work while the writer retains zone access. Retain work and configuration if cleanup remains unconfirmed.

A future Red Hat release could support a `DNSEndpoint` source and expose the upstream status conditions on that object. Source support alone enables a different way to request publication. With status support, OSAC could also show whether the publisher accepted the request and whether its reconciliation succeeded, failed or filtered the name. Match the observation to the current allocation, source generation and publisher. A failure can apply to a batch, so expose a tenant-safe reason. A current `Ready=True / Programmed` is the publisher’s result. Use `Published` only with the ownership, address and view evidence specified in D5. Before switching live Services, qualify the handoff in BIND9 and the intended Infoblox view. The final A record must match the allocation and the TXT must identify the new source. [Red Hat source request](https://redhat.atlassian.net/browse/RFE-8112) · [Upstream condition semantics](https://github.com/kubernetes-sigs/external-dns/blob/a18afed503e7770361d437251423619626e1217b/docs/sources/crd.md) · [Proposed ownership fix](https://github.com/kubernetes-sigs/external-dns/pull/6833)

## Version Skew Strategy

Roll out additive APIs before new controllers and clients. Old clients ignore DNS fields. New clients show unavailable on older servers. Enable publication after the server and hub controller agree on the work format.

## Support Procedures

Inspect the tenant setting, source Service and publisher health. Infrastructure admins can trace a work ID to the former zone. During qualification, DNS administrators check the A and ownership TXT in the intended view. A permitted outside client separately checks resolution.

## Infrastructure Needed

Provide an isolated Infoblox zone, restricted publisher credentials and a permitted external test client. Version 1.3.12 uses the grid's default view. An OSAC domain registration cannot select a different view. Confirm the site's actual view before enabling the offering. [Named-view limitation](https://access.redhat.com/solutions/7148259)

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ cb8e5da9d
Final: revise @ design 0.16.0 - 5e62d34, workspace main @ 26d4c2b9c

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.16.0","ai_workflows":"5e62d34","source_repo":"26d4c2b9c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":280,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
