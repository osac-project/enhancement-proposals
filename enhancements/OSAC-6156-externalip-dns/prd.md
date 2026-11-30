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
- Choosing a DNS label independently of the VM or reservation name, tenant-written DNS records, custom aliases, and operation of authoritative DNS servers or zones by OSAC.
- IPv6 records, names for other resource types, and migration of existing CaaS endpoint records.

## User Stories

### Tenant User

- As a Tenant User, I want a DNS name that belongs to my ExternalIP allocation so that I can keep sharing it when I move a reservation to another VM. Once published, the name resolves to the reserved IPv4 address even before the first attachment. Detaching the reservation or moving it to another VM leaves both the name and its answer unchanged. Releasing the allocation triggers deletion of its DNS record. An automatic allocation is released with its VM. [Clarify: R2.Q1]
- As a Tenant User, I want a readable name under the provider’s chosen DNS suffix so that colleagues can recognize the address I share. For a VM named `build-07` with automatic external access, OSAC uses `build-07` as the default first label of the allocation’s fully qualified domain name (FQDN). For an independently reserved ExternalIP named `payments`, OSAC uses `payments` as the readable part of its DNS name. The VM-created allocation might be published as `build-07.dev.north.access.corp.example`. If a valid VM or reservation name exceeds the DNS integration’s label limit, OSAC uses a documented convention to shorten the DNS label. The allocation gets a stable, unique DNS name and the original resource name stays intact. [Clarify: R1.Q2] [User]
- As a Tenant User, I want each allocation to have its own FQDN so that another tenant or project can reuse the same short name without affecting my record. Names stay distinct across tenants sharing a zone, across nested projects with the same leaf name, and when an automatic allocation and a reservation in one project share a readable name. OSAC leaves DNS records owned by others untouched during publication and cleanup. This includes a corporate DNS record that already exists at the proposed FQDN. [Clarify: R1.Q2] [Clarify: R2.Q1] [User]
- As a Tenant User, I want to see the assigned FQDN and publication status on each allocation I can view in the External IPs UI, CLI, and API so that I know when to share the name, even while the allocation is detached. All three interfaces show when publication is pending. OSAC shows Published once it has confirmation that the allocation’s managed record maps the FQDN to its IPv4 address in the selected zone. If OSAC learns that the record is missing or no longer maps that name to the allocated address, it stops showing Published until it confirms the mapping again. [Clarify: R2.Q2] [User]
- As a Tenant User, I want to know why DNS publication failed so that I can decide whether to wait for service to return or ask a DNS administrator to clear a name conflict. The UI, CLI, and API distinguish these failures. In either case, VM provisioning and address allocation can proceed, and I can use an otherwise reachable IP. After an outage, OSAC resumes publication for the same allocation. If another owner holds the assigned FQDN, the allocation keeps its name and shows Failed with the reason. Once the conflicting record is removed and DNS is available, OSAC publishes the same allocation under that FQDN if naming remains enabled. [Clarify: R2.Q2] [User]
- As a Tenant User, I want to share the allocation’s published name with colleagues outside the tenant VirtualNetwork so that they can look up its current IPv4 address. The provider’s DNS configuration determines which networks can resolve the name. For example, a colleague on the corporate VPN queries DNS from a laptop and gets the allocated IPv4 address, even if the VM itself has no DNS access. [Clarify: R2.Q1]

### Tenant Admin

- As a Tenant Admin, I want to find my tenant’s assigned DNS domain in the UI, CLI, and API so that I can tell colleagues which domain their network needs to resolve, even before we allocate our first address. [Clarify: R2.Q2]

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to choose the DNS zone for a tenant’s ExternalIP records so that users on the intended networks can resolve them. The provider can use public or private DNS. With naming enabled, OSAC publishes records for both privately routed and internet-routable allocations in the selected zone. [Clarify: R1.Q1] [Clarify: R2.Q1]
- As a Cloud Provider Admin, I want to move a tenant’s records so that users can resolve its allocations in the new zone even while the former zone is unavailable. Changing the zone or suffix starts publication at the new destination and cleanup of obsolete records OSAC owns. A suffix change assigns new FQDNs to surviving allocations, including when both suffixes use the same zone. I can see which new records are published and which old names still need removal. If a change to OSAC’s DNS settings would remove its only configured way to clean up records it still owns, OSAC rejects the change and identifies the affected zone and records. [Clarify: R2.Q1] [User]
- As a Cloud Provider Admin, I want to remove or restore a tenant’s managed ExternalIP records so that I can change DNS publication without disrupting its allocations or attachments. Disabling naming deletes only that tenant’s managed ExternalIP records. Re-enabling with the same suffix restores the original FQDNs for surviving allocations and publishes names for other eligible addresses, including those acquired while naming was off. [Clarify: R2.Q1]
- As a Cloud Provider Admin, I want existing ExternalIP names to keep their spelling, IPv4 answer, and DNS visibility when internal VM naming is introduced so that users can keep using the names they already share. [Clarify: R1.Q3]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to find failed publications and see the tenant, zone, and FQDN for pending or failed cleanup in the UI, CLI, and API so that I can investigate a stale record even after the allocation leaves inventory or the tenant changes zones. [Clarify: R2.Q2] [User]
- As a Cloud Infrastructure Admin, I want OSAC to finish cleanup in authoritative DNS after an outage so that a stale record does not keep directing clients to the next holder of a released address. The provider’s IP pool policy governs when a released address can be reused. OSAC retains unfinished cleanup and retries when DNS access returns. It removes only obsolete records it still owns for that allocation, preserving a replacement’s record even when its name and address match. A resolver may still serve a cached answer after authoritative cleanup completes. [Clarify: R2.Q1] [User]

## Dependencies

The initial target is Infoblox through the Red Hat OpenShift External DNS Operator. For this integration, OSAC follows Red Hat’s documented DNS provider support for the Operator version OSAC supports. OSAC evaluates the ExternalIP workflow in the intended private Infoblox zone and documents which behaviors passed and any gaps, even if another supported integration qualifies the release. [Clarify: R2.Q3]

The same naming, publication status, and cleanup requirements apply to every external DNS integration OSAC supports for ExternalIP records. [User]

To qualify 0.6, at least one supported integration must demonstrate the outside lookup and cleanup outcomes in the user stories with only ExternalIP naming enabled. If naming is disabled and re-enabled under the same suffix during a DNS outage, surviving allocations must resolve under their original names after recovery. Delayed cleanup must remove stale records and preserve a replacement’s record even when it reuses the released allocation’s name and address. [Clarify: R2.Q3]

---

## Provenance

Authored: respond @ prd 0.11.5 - 760cf64, workspace prd/OSAC-6158-externalip-dns @ cac80c4b1
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"760cf64","source_repo":"cac80c4b1","source_repo_branch":"prd/OSAC-6158-externalip-dns","commits_behind_main":0,"commits_ahead_main":222,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
