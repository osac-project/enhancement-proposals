# Managed DNS names for ExternalIP allocations

| Field | Value |
|---|---|
| Jira | [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156) |
| Date | 2026-11-30 |

## Problem Statement

A colleague on the corporate VPN needs a DNS name to reach a VM without tracking its IP address. Today, a Tenant User can request external access when creating a VM or reserve an ExternalIP separately, but someone must maintain the DNS record by hand. If the record survives release, the name can point to the next holder of the address.

## In Scope

In OSAC 0.6, one provider-controlled setting per tenant enables naming for existing and new IPv4 ExternalIPs. It covers automatic external access for VMs (VMaaS) and standalone bare-metal instances (BMaaS), as well as independently reserved addresses, even before attachment. ExternalIP naming works with internal VM naming disabled.[^scope]

## Out of Scope

- The internal VM naming feature owns the internal name format, how it relates to the hostname inside the VM, how OSAC publishes internal records, and delivery of resolver settings to VMs. [OSAC-8255](https://redhat.atlassian.net/browse/OSAC-8255)
- Choosing a DNS label independently of the instance or reservation name, tenant-written DNS records, custom aliases, and operation of authoritative DNS servers or zones by OSAC.
- IPv6 records and names for other resource types. CaaS continues to manage its own cluster API and application endpoint names.

## User Stories

### Tenant User

- As a Tenant User, I want a DNS name I can recognize and share. Under the provider’s chosen domain, the name starts with the VM or bare-metal instance name for automatic access or the reservation name for a separately reserved address. For example, a reservation named `payments` gets a name starting with `payments`. OSAC shortens long names predictably and keeps the original resource name.[^name]
- As a Tenant User, I want the DNS name to belong to the ExternalIP allocation so that colleagues can keep using a reservation’s name when I move it to another VM. Once published, the same name resolves to the reserved IPv4 address before the first attachment, while detached, and after a move.[^lifecycle]
- As a Tenant User, I want other teams to be able to reuse a resource name without changing where my DNS name points. Allocations in different tenants or projects receive distinct fully qualified domain names (FQDNs), even when tenants share a DNS zone or projects such as `engineering/dev` and `finance/dev` share the name `dev`. By default, OSAC keeps tenant and project names out of the part it generates to distinguish allocations. Anyone who can query the zone can see the readable resource name and the provider’s chosen suffix. Within one project, a VM with automatic external access and a separate IP reservation can both be named `build-07`. If both allocations would use the same FQDN, the first allocation to claim it keeps the name. The other shows the proposed FQDN and a DNS conflict, and I can still use its IP address. OSAC preserves records owned by others during publication and cleanup, including existing corporate DNS records.[^ownership]
- As a Tenant User, I want to see the DNS status of each allocation I can view in the External IPs UI, CLI, and API so that I know when to share its name. Even on a detached allocation, I can tell whether naming is disabled for my tenant or publication is pending. With naming enabled, I can see the assigned FQDN before it is published. Published means this allocation’s own managed DNS record points to its address in the chosen domain. If OSAC learns the record is missing, points elsewhere, or belongs to someone else, I see that it is no longer Published.[^visibility]
- As a Tenant User, I want the UI, CLI, and API to explain a DNS publication failure so that I know whether to wait for service to return or follow up on a name that is already in use. I can still provision the instance and use an otherwise reachable address. Once the problem clears, OSAC publishes the DNS record under the same FQDN if naming is still enabled.[^visibility]
- As a Tenant User, I want to share the allocation’s published name with colleagues outside the tenant VirtualNetwork so that they can look up its current IPv4 address. The provider’s DNS configuration determines which networks can resolve the name. A colleague on the corporate VPN can look up the allocation’s name from their laptop. The VM itself does not need DNS access for that lookup.[^lifecycle]

### Tenant Admin

- As a Tenant Admin, I want to see in the UI, CLI, and API whether ExternalIP naming is enabled for my tenant and which DNS domain the provider has assigned. Before our first allocation, I can tell colleagues whether to expect a DNS name and which domain their network needs to resolve.[^visibility]

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to choose the DNS zone for a tenant’s ExternalIP records so that users on the intended networks can resolve them. The provider can use public or private DNS. With naming enabled, OSAC publishes records for both privately routed and internet-routable allocations in the selected zone.[^zone]
- As a Cloud Provider Admin, I want to change a tenant’s DNS zone or suffix so users can keep their ExternalIPs and attachments when our DNS configuration changes. With naming enabled, OSAC publishes names for eligible allocations under the new domain and removes its obsolete records, including when both suffixes use the same zone. I can see publication status and unfinished cleanup. Lookups for the affected names may be interrupted during the change. If a change to OSAC’s DNS settings would leave it unable to clean up records it still owns, OSAC rejects the change and lists the affected zone and names.[^cleanup]
- As a Cloud Provider Admin, I want to turn a tenant’s DNS naming off and back on so that I can suspend publication without releasing addresses or detaching them from instances. Disabling naming starts removal of only that tenant’s managed ExternalIP records. While naming is off, I can choose a different zone or suffix without publishing records. When I re-enable naming, OSAC resumes publication in the selected zone for all eligible allocations, including those acquired while naming was off. Surviving allocations that held a name regain their original FQDNs if the suffix is the same. If the suffix changes, OSAC derives new FQDNs and reports conflicts in the new domain.[^cleanup]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to connect OSAC to the provider’s DNS service so that OSAC can publish and remove ExternalIP names in the zones we authorize.[^setup]
- As a Cloud Infrastructure Admin, I want to find failed publications and see the tenant, zone, and FQDN for pending or failed cleanup in the UI, CLI, and API so that I can investigate a stale record even after the allocation leaves inventory or the tenant changes zones.[^visibility]
- As a Cloud Infrastructure Admin, I want OSAC to remove released allocations’ records from authoritative DNS so that new queries there stop returning the released addresses. Cleanup starts on release, including when deleting a VM or standalone bare-metal instance releases its automatic allocation. OSAC retries when DNS access returns and preserves a replacement’s record even if it reuses the name and address. The provider’s IP pool policy governs address reuse. If an address is reassigned while cleanup is pending or while a resolver still has a cached answer, clients using the retired name can reach the next holder.[^cleanup]

## Dependencies

OSAC needs a DNS service where it can publish and remove records in the zone the Cloud Provider Admin selects. The initial deployment needs a private zone that colleagues can resolve from the corporate network. The same naming, publication status, and cleanup requirements apply to every supported external DNS integration. [Private-zone release qualification](clarifications.md#r2q3--integration-and-release-evidence)

[^scope]: [Tenant enablement](clarifications.md#decision-d1) and [release scope](clarifications.md#decision-d6).
[^setup]: [DNS integration and provider setup](clarifications.md#r2q3--integration-and-release-evidence).
[^lifecycle]: [Outside lookup and the allocation lifecycle](clarifications.md#r2q1--outside-lookup-and-allocation-lifecycle).
[^name]: The [name assignment decision](clarifications.md#r1q2--name-assignment) records the agreed naming and shortening conventions.
[^ownership]: See the agreed [name assignment and conflicts](clarifications.md#decision-d2) and [record ownership](clarifications.md#decision-d4) rules.
[^visibility]: The [visibility decision](clarifications.md#r2q2--visibility-in-the-ui-cli-and-api) records what each role can see and what confirms publication.
[^zone]: [Tenant enablement](clarifications.md#decision-d1) and [publication in the selected zone](clarifications.md#r2q1--outside-lookup-and-allocation-lifecycle).
[^cleanup]: The [allocation lifecycle decision](clarifications.md#decision-d4) records the agreed rules for zone changes, cleanup, and address reuse.

---

## Provenance

Authored: respond @ prd 0.11.5 - 760cf64, workspace prd/OSAC-6158-externalip-dns @ cac80c4b1
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, respond, revise, revise, revise, revise, revise, revise, respond, revise, revise, revise, revise, revise, revise, revise, revise, respond, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"760cf64","source_repo":"cac80c4b1","source_repo_branch":"prd/OSAC-6158-externalip-dns","commits_behind_main":0,"commits_ahead_main":222,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
