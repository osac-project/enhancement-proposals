# Managed DNS names for ExternalIP allocations

| Field | Value |
|---|---|
| Jira | [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156) |
| Date | 2026-11-30 |

## Problem Statement

A colleague on the corporate VPN needs a DNS name to reach a VM without tracking its IP address. Today, a Tenant User can request external access when creating a VM or reserve an ExternalIP separately, but someone must maintain the DNS record by hand. If nobody removes the DNS record when the address is released, colleagues using the old name can reach whoever receives the address next.

## In Scope

In OSAC 0.6, one provider-controlled setting per tenant enables naming for existing and new IPv4 ExternalIPs with eligible DNS labels. It covers automatic external access for VMs (VMaaS) and standalone bare-metal instances (BMaaS), as well as independently reserved addresses, even before attachment. ExternalIP naming works with internal VM naming disabled.[^scope]

## Out of Scope

- The internal VM naming feature owns the internal name format, how it relates to the hostname inside the VM, how OSAC publishes internal records, and delivery of resolver settings to VMs. [OSAC-8255](https://redhat.atlassian.net/browse/OSAC-8255)
- Choosing a DNS label independently of the ExternalIP name, tenant-written DNS records, custom aliases, and operation of authoritative DNS servers or zones by OSAC.
- IPv6 records and names for other resource types. CaaS manages its own cluster API and ingress names. The services may share a zone and view where the DNS provider enforces separate write scopes. Multiple tenants can use the same ExternalIP publication domain.

## User Stories

### Tenant User

- As a Tenant User, I want the DNS name to start with my ExternalIP’s exact resource name so I can identify the allocation. Before reserving an IP, I can see the 48-character limit and reserved prefixes for managed DNS, even if naming is currently off. I can still reserve the IP with a longer valid resource name. A reservation named `payments` starts with `payments`. An automatic ExternalIP uses its existing `auto-eip-` name and full workload UUID. Recreating the VM or standalone bare-metal instance changes its automatic DNS name. I can use an independent reservation when I need a name to survive workload replacement. When an otherwise valid reservation name exceeds 48 characters or starts with a reserved prefix (`a-`, `aaaa-`, `cname-`, `ns-` or `external-dns-`), the UI, CLI and API explain why it has no DNS name. I can still create the reservation and use its IPv4.[^name]
- As a Tenant User, I want the DNS name to belong to the ExternalIP allocation so that colleagues can keep using a reservation’s name when I move it to another VM. Once published, the same name resolves to the reserved IPv4 address before the first attachment, while detached, and after a move.[^lifecycle]
- As a Tenant User, I want other teams to be able to reuse a resource name without changing where my DNS name points. Eligible allocations in different tenants or projects receive distinct fully qualified domain names (FQDNs), even when tenants share a DNS zone or projects such as `engineering/dev` and `finance/dev` share the name `dev`. By default, OSAC keeps tenant and project names out of the part it generates to distinguish allocations. Anyone who can query the zone can see the readable resource name and the provider’s chosen suffix.[^ownership]
- As a Tenant User, I can reserve an IP named `payments` and create a VM or standalone bare-metal instance with the same name and automatic external access. Both allocations can publish their distinct names. If OSAC detects an actual conflict with a protected name, I see the proposed FQDN and can use the IPv4 while publication waits. Publication and cleanup preserve other owners’ records.[^ownership]
- As a Tenant User, I want to see whether OSAC has requested publication of my allocation’s DNS name. In 0.6, the External IPs UI, CLI, and API show the assigned FQDN and `Publication requested` once OSAC submits it, including for a detached reservation. Before submission I can see whether naming is disabled or pending. Once withdrawal completes after naming is turned off, I see `Disabled` and the reservation no longer displays its former DNS name.[^visibility]
- As a Tenant User, I want to see a reason when OSAC detects a name claim conflict or fails to submit my request. I can still provision the instance and use an otherwise reachable IP. When the problem clears, publication resumes under the same FQDN. A failure visible only inside the DNS provider can leave the status at `Publication requested`.[^visibility]
- As a Tenant User, I want to share the allocation’s published name with colleagues outside the tenant VirtualNetwork so that they can look up its current IPv4 address. The provider’s DNS configuration determines which networks can resolve the name. A colleague on the corporate VPN can look up the allocation’s name from their laptop. The VM itself does not need DNS access for that lookup.[^lifecycle]

### Tenant Admin

- As a Tenant Admin, I want to see in the UI, CLI, and API whether ExternalIP naming is enabled for my tenant and which DNS domain the provider has assigned. Before our first allocation, I can tell colleagues whether to expect a DNS name and which domain their network needs to resolve.[^visibility]

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to choose the DNS zone for a tenant’s ExternalIP records so that users on the intended networks can resolve them. The same registered public or private domain can serve multiple tenants. Each enabled tenant uses one domain. With naming enabled, OSAC publishes records for both privately routed and internet-routable allocations in the selected zone.[^zone]
- As a Cloud Provider Admin, I want to suspend DNS publication without releasing addresses or detaching them from instances. Before I save, I want to see that turning naming off withdraws this tenant’s managed names and may disrupt clients that use them as records are removed and cached answers expire. Once withdrawal completes, the tenant holds no DNS name claims. When I turn naming back on, OSAC considers all currently eligible allocations, including those created while naming was off. Under the same suffix a reservation gets the same name if the FQDN is available.[^cleanup]
- As a Cloud Provider Admin, I want to change an existing tenant’s DNS zone or suffix while keeping its ExternalIPs and attachments. OSAC publishes names for eligible allocations in the selected domain, reports any name conflicts, and removes the obsolete records it owns. I can see each allocation’s publication status and why unfinished withdrawal or writer retirement blocks my move. Once the move succeeds, old-zone cleanup may continue. Infrastructure staff can trace its progress. DNS lookups may be interrupted during the change.[^cleanup]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to connect OSAC to the provider’s DNS service so that OSAC can publish and remove ExternalIP names in the zones we authorize.[^setup]
- As a Cloud Infrastructure Admin, I want to find failed publications and see the tenant, zone, and FQDN for pending or failed cleanup in the UI, CLI, and API so that I can investigate a stale record even after the allocation leaves inventory or after a change to the tenant’s domain. If a change to OSAC’s DNS settings would prevent cleanup of records it still owns, OSAC rejects the change and identifies the affected records.[^visibility][^cleanup]
- As a Cloud Infrastructure Admin, I want OSAC to remove released allocations’ records from authoritative DNS so that new queries there stop returning the released addresses. Cleanup starts on release, including when deleting a VM or standalone bare-metal instance releases its automatic allocation. OSAC retries when DNS access returns and preserves a replacement’s record even if it reuses the name and address. If the address is reassigned, clients using the retired name can reach the next holder while cleanup is pending or until a cached DNS answer expires.[^cleanup]

## Dependencies

OSAC needs a DNS service where it can publish and remove records in the selected zone. For 0.6 qualification, each of the three allocation paths must demonstrate ownership, the correct address, outside-client resolution, and cleanup in a private zone. Longer term, users should be able to see the DNS integration’s result for each allocation, including confirmation of publication and reported failures or drift, when a supported integration supplies that evidence. [Private-zone release qualification](clarifications.md#decision-d6)

[^scope]: [Tenant enablement](clarifications.md#decision-d1) and [release scope](clarifications.md#decision-d6).
[^setup]: [DNS integration and provider setup](clarifications.md#r2q3--integration-and-release-evidence).
[^lifecycle]: [Outside lookup and the allocation lifecycle](clarifications.md#r2q1--outside-lookup-and-allocation-lifecycle).
[^name]: The [name assignment decision](clarifications.md#r1q2--name-assignment) records the agreed naming and length rules.
[^ownership]: See the agreed [name assignment and conflicts](clarifications.md#decision-d2) and [record ownership](clarifications.md#decision-d4) rules.
[^visibility]: The [visibility decision](clarifications.md#r2q2--visibility-in-the-ui-cli-and-api) records what each role can see and what confirms publication.
[^zone]: [Tenant enablement](clarifications.md#decision-d1) and [publication in the selected zone](clarifications.md#r2q1--outside-lookup-and-allocation-lifecycle).
[^cleanup]: The [allocation lifecycle decision](clarifications.md#decision-d4) records the agreed rules for zone changes, cleanup, and address reuse.

---

## Provenance

Authored: revise @ prd 0.11.5 - 760cf64, workspace prd/OSAC-6158-externalip-dns @ cac80c4b1
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, respond, revise, revise, revise, revise, revise, revise, respond, revise, revise, revise, revise, revise, revise, revise, revise, respond, respond, respond, respond, revise, revise, revise, respond, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"760cf64","source_repo":"cac80c4b1","source_repo_branch":"prd/OSAC-6158-externalip-dns","commits_behind_main":0,"commits_ahead_main":222,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","revise","revise","revise","respond","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
