# Managed DNS names for ExternalIP allocations

| Field | Value |
|---|---|
| Jira | [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156) |
| Date | 2026-11-30 |

## Problem Statement

A colleague on the corporate VPN needs a DNS name to reach a VM without tracking its IP address. Today, a Tenant User can request external access when creating a VM or reserve an ExternalIP separately, but someone must maintain the DNS record by hand. If the record survives release, the name can point to the next holder of the address.

## In Scope

In OSAC 0.6, one provider-controlled setting per tenant enables naming for existing and new IPv4 ExternalIPs requested at VM creation or reserved independently. Reservations are eligible even before attachment. [Clarify: R1.Q1]

## Out of Scope

- The internal VM naming feature owns the internal name format, how it relates to the hostname inside the VM, how OSAC publishes internal records, and delivery of resolver settings to VMs. [OSAC-8255](https://redhat.atlassian.net/browse/OSAC-8255)
- Tenant-written DNS records, custom aliases, and operation of authoritative DNS servers or zones by OSAC.
- IPv6 records, names for other resource types, and migration of existing CaaS endpoint records.

## User Stories

### Tenant User

- As a Tenant User, I want a DNS name that belongs to my ExternalIP allocation so that I can keep sharing it when I move a reservation to another VM. Once published, the name resolves to the reserved IPv4 address even before the first attachment. Detaching the reservation or moving it to another VM leaves both the name and its answer unchanged. Releasing the allocation triggers deletion of its DNS record. An automatic allocation is released with its VM. [Clarify: R2.Q1]
- As a Tenant User, I want a readable name under the provider’s chosen DNS suffix so that colleagues can recognize the address I share. For a VM named `build-07` with automatic external access, OSAC uses `build-07` as the default first label of the allocation’s fully qualified domain name (FQDN). For an independently reserved ExternalIP named `payments`, OSAC uses `payments` as the readable part of its DNS name. The VM-created allocation might be published as `build-07.dev.north.access.corp.example`. If the VM name exceeds the integration’s label limit, OSAC uses a documented convention to derive a stable, unique name from it. [Clarify: R1.Q2] [User]
- As a Tenant User, I want each allocation to have its own FQDN so that another tenant or project can reuse the same short name without affecting my record. Names stay distinct across tenants sharing a zone, across nested projects with the same leaf name, and when an automatic allocation and a reservation in one project share a readable name. OSAC leaves DNS records owned by others untouched during publication and cleanup. This includes a corporate DNS record that already exists at the proposed FQDN. [Clarify: R1.Q2] [Clarify: R2.Q1] [User]
- As a Tenant User, I want to see the assigned FQDN and publication status on each allocation I can view so that I know when to share the name. OSAC shows Published once it has confirmation that the allocation’s managed record maps its FQDN to its IPv4 address in the selected zone. If an ownership conflict blocks publication, the allocation shows Failed. The External IPs UI, CLI, and API distinguish published, pending, and failed outcomes and show the assigned name even while the allocation is detached. [Clarify: R2.Q2] [User]
- As a Tenant User, I want to share the allocation’s published name with colleagues outside the tenant VirtualNetwork so that they can look up its current IPv4 address. The provider’s DNS configuration determines which networks can resolve the name. For example, a colleague on the corporate VPN queries DNS from a laptop and gets the allocated IPv4 address, even if the VM itself has no DNS access. [Clarify: R2.Q1]

### Tenant Admin

- As a Tenant Admin, I want to find my tenant’s assigned DNS domain in the UI, CLI, and API so that I can tell colleagues which domain their network needs to resolve, even before we allocate our first address. [Clarify: R2.Q2]

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to choose a public or private DNS zone for a tenant’s ExternalIP records so that users on the intended networks can resolve the names. With naming enabled, OSAC publishes each eligible allocation’s record in the zone I select, whether the address is privately routed or internet-routable. The provider’s DNS configuration determines which clients can resolve the name. [Clarify: R1.Q1] [Clarify: R2.Q1]
- As a Cloud Provider Admin, I want to remove or restore a tenant’s managed ExternalIP records so that I can change DNS publication without disrupting its allocations or attachments. Disabling naming deletes only that tenant’s managed ExternalIP records. Re-enabling restores the original FQDNs for surviving allocations and publishes names for other eligible addresses, including those acquired while naming was off. [Clarify: R2.Q1]
- As a Cloud Provider Admin, I want existing ExternalIP names to keep their spelling, IPv4 answer, and DNS visibility when internal VM naming is introduced so that users can keep using the names they already share. [Clarify: R1.Q3]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to find failed publications and see the affected name for pending or failed cleanup in the UI, CLI, and API so that I can investigate a stale record even after the allocation leaves inventory. [Clarify: R2.Q2]
- As a Cloud Infrastructure Admin, I want OSAC to finish cleanup after a DNS outage so that a released address does not leave a stale record in authoritative DNS. OSAC retries deletion of the released allocation’s record and leaves unrelated records untouched, including a replacement allocation’s record with the same name and address. [Clarify: R2.Q1]

## Dependencies

The initial target is Infoblox through the Red Hat OpenShift External DNS Operator. For this integration, OSAC follows Red Hat’s documented DNS provider support for the Operator version OSAC supports. OSAC evaluates the ExternalIP workflow in the intended private Infoblox zone and documents which behaviors passed and any gaps, even if another supported integration qualifies the release. [Clarify: R2.Q3]

The same naming, publication status, and cleanup requirements apply to every external DNS integration OSAC supports for ExternalIP records. [User]

For 0.6, at least one supported integration must demonstrate the following outcomes with only ExternalIP naming enabled. [Clarify: R2.Q3]

- A client outside the tenant VirtualNetwork resolves a published reservation to its allocated IPv4 address before attachment. The same lookup succeeds when the reservation is attached to a VM that has no DNS access.
- Releasing an allocation deletes its managed record. Disabling naming deletes that tenant’s managed ExternalIP records and preserves its allocations and attachments.
- After naming is disabled and re-enabled during a DNS outage, surviving allocations resolve under their original names. Delayed cleanup removes stale records still owned by released allocations and preserves any record now owned by a replacement, even when its name and address match.

---

## Provenance

Authored: revise @ prd 0.11.5 - 760cf64, workspace prd/OSAC-6158-externalip-dns @ cac80c4b1
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"760cf64","source_repo":"cac80c4b1","source_repo_branch":"prd/OSAC-6158-externalip-dns","commits_behind_main":0,"commits_ahead_main":222,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
