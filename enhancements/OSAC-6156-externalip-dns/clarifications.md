# Clarification Log — OSAC-6158

## Status

The November 30, 2026 discussion established six decisions for the 0.6 PRD. The December 1 revisions cover same-project name conflicts, address-reuse risk, confirmation of record ownership, release evidence for both allocation paths, and the scope of tenant domain changes. Open product gaps: zero. Clarification exit criteria are met. The release still requires evidence from a deployed integration. [PRD task](https://redhat.atlassian.net/browse/OSAC-6158) · [Feature rewritten November 25](https://redhat.atlassian.net/browse/OSAC-6156)

## Round 1 — What receives a DNS name?

### R1.Q1 — Tenant enablement

Should the provider configure automatic VM ExternalIPs and separately reserved ExternalIPs independently?

#### Answer

The Feature owner chose one ExternalIP DNS setting per tenant. The Cloud Provider Admin enables naming and selects the publication zone. OSAC manages the records. Tenant Users can choose a reservation’s resource name and read its assigned DNS name.

#### Impact

With tenant naming enabled, automatic ExternalIPs for VMs and standalone bare-metal instances and independently reserved ExternalIPs are eligible for DNS publication. A reservation can be published before its first attachment. CaaS keeps its existing cluster API and application names. [Bare-metal automatic external access](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1437-bmaas-networking/design.md#automatic-external-access)

#### Decision (D1)

One tenant-level setting covers existing and new eligible ExternalIP allocations in both modes. On December 1, 2026, the Feature owner confirmed that automatic naming includes standalone BMaaS alongside VMaaS. Only OSAC writes their managed DNS records. Tenant-controlled DNS aliases and arbitrary record writes are outside the 0.6 scope.

---

### R1.Q2 — Name assignment

What can a tenant rely on when creating a VM named `build-07` with automatic external access or reserving an ExternalIP named `payments`?

#### Answer

The requester chooses the OSAC name of the VM or standalone bare-metal instance at creation. For automatic external access, OSAC uses that name as the default first label of the allocation’s DNS name. For a reservation named `payments`, the readable part of the allocation’s DNS name comes from `payments`. In both cases OSAC derives a fully qualified domain name (FQDN) under the provider’s chosen suffix. Users and automation can read that name and its publication status. [OSAC resource naming decision](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1061-resource-names/design.md#proposal)

#### Impact

For both allocation modes, the same resource name in different tenants or projects produces distinct FQDNs, including in nested projects such as `engineering/dev` and `finance/dev`. The provider may serve these names from a shared zone or use separate zones. Design determines the name format and documents how OSAC shortens a valid instance or reservation name that exceeds the integration’s label limit. The resource keeps its original name. Choosing a separate DNS label would be a different feature. [User]

#### Decision (D2)

By default, the part OSAC generates to distinguish tenants and projects does not include their literal names. The chosen resource name and the provider’s DNS suffix remain visible in the zone. The allocation that first claims an FQDN keeps it while its suffix stays the same. A deliberate suffix change uses the new domain as described in D4. If two eligible allocations in the same project would use the same FQDN, OSAC reports a publication conflict on the second allocation. It remains usable by IP and shows the proposed FQDN. OSAC publishes for that allocation only when the name becomes available, using the same FQDN. The December 1, 2026 decision supersedes the November 30 decision to give these two allocations distinct FQDNs. [User]

---

### R1.Q3 — Future internal VM names

What happens if an administrator later enables both ExternalIP DNS and internal VM DNS under the same suffix?

#### Answer

Both names must coexist. The ExternalIP name resolves to the allocation’s IPv4 address. A future internal VM name resolves to the VM’s primary tenant-network IPv4 address. Distinct FQDNs prevent the two records from colliding in a shared zone.

#### Impact

For example, `build-07.r7q.access.corp.example` and `build-07.r7q.vm.corp.example` share the corporate suffix `corp.example` and identify different addresses. The illustrative `r7q` does not disclose a tenant or project name. The provider may also use separate zones. The internal VM naming feature owns the internal name format, its relationship to the guest hostname, publication, and guest resolver settings. [Internal VM naming Feature](https://redhat.atlassian.net/browse/OSAC-8255)

#### Decision (D3)

The 0.6 ExternalIP naming design leaves room for a distinct internal VM name under the same suffix. ExternalIP publication and cleanup preserve records owned by others. The internal VM naming Feature owns the reciprocal acceptance check. With the external allocation and its DNS configuration unchanged, enabling, disabling, or cleaning up internal VM DNS preserves the published ExternalIP FQDN, its IPv4 answer, and the networks from which it can be resolved. [OSAC-8255](https://redhat.atlassian.net/browse/OSAC-8255)

## Round 2 — What must users and administrators be able to observe?

### R2.Q1 — Outside lookup and allocation lifecycle

Who needs to resolve the name, and what happens to the DNS record as the address moves or is released?

#### Answer

The Cloud Provider Admin selects the publication zone. OSAC manages the allocation’s record there and reports its publication status. The provider’s DNS administrators control which networks can resolve the name. For example, they can make a private zone available over the corporate VPN. Once the record is published, a colleague on the VPN can look up the ExternalIP from a laptop outside the tenant VirtualNetwork, even if the VM has no DNS access.

If a tenant has both privately routed and internet-routable ExternalIPs, OSAC publishes DNS records for both in the selected zone. For example, a provider can choose private DNS for corporate VPN users or a public zone for public lookup. Network routing determines whether the client can then reach the address. [Feature acceptance criteria](https://redhat.atlassian.net/browse/OSAC-6156)

#### Impact

Publication can finish before the first attachment. Once published, the reservation’s FQDN and IPv4 answer stay the same when the tenant detaches it from VM A and later attaches it to VM B. Deleting a VM or standalone bare-metal instance releases its automatic allocation. OSAC resource permissions govern who can view the allocation in the UI, CLI, and API. [Allocation and attachment design](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)

#### Decision (D4)

Release triggers deletion of the allocation’s record. OSAC retains unfinished cleanup, retries when access returns, and preserves records owned by others, including replacements. [Feature acceptance criteria](https://redhat.atlassian.net/browse/OSAC-6156) · [November 25 recovery scenario](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d8)

The provider’s IP pool policy determines when a released address can be reassigned, including to another tenant. For 0.6, the feature accepts the risk that traffic using the retired name can reach the next holder while authoritative DNS cleanup is pending or a resolver still has a cached answer. During a DNS outage, even a fresh query can return the retired address until authoritative cleanup succeeds. After that, resolvers can still serve a cached answer until it expires. Operator guidance will explain both windows and show infrastructure admins where to find pending cleanup. [User]

Disabling naming starts removal of only that tenant’s managed ExternalIP records. Its allocations and attachments survive. Re-enabling under the same suffix restores the original FQDNs for surviving allocations and publishes names for eligible allocations acquired while naming was off. [User]

Changing a tenant’s zone or suffix preserves its allocations and attachments, including when both suffixes use the same zone. OSAC publishes names for eligible allocations under the ownership and conflict rules in D2 and removes the obsolete records it owns. Lookups may be interrupted. If DNS access fails, unfinished cleanup remains visible and OSAC retries when access returns. OSAC rejects changes to its DNS settings that would discard its only way to clean up records it still owns. The December 1 scope decision supersedes the November 30 requirement to change domains while naming stays enabled. Design determines the admin workflow and the order of publication and cleanup. A planned move with both zones available is sufficient for 0.6 qualification. [Review discussion](https://github.com/osac-project/enhancement-proposals/pull/572#discussion_r4757048974) · [Earlier cleanup safeguard](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d10) [User]

---

### R2.Q2 — Visibility in the UI, CLI and API

Where can each persona find the information they need, including when there is no allocation to inspect?

#### Answer

The Feature owner confirmed the following reads in all three interfaces, subject to existing permissions.

| Persona | Information available in the UI, CLI and API |
|---|---|
| Tenant User | On each allocation they can view, whether naming is disabled for their tenant. With naming enabled, they can see the assigned FQDN and its publication status even when the allocation is detached. In the UI, this belongs with External IPs. |
| Tenant Admin | Whether ExternalIP naming is enabled for their tenant and which DNS domain is assigned, even while naming is off or the tenant has no ExternalIPs. The Cloud Provider Admin controls both settings. |
| Cloud Infrastructure Admin | Failed publications and the tenant, zone, and FQDN of each pending or failed cleanup, including former zones and allocations that have left inventory. |

#### Impact

An administrator who starts investigating after an outage must still be able to find unfinished cleanup. A Tenant User can distinguish a DNS service failure from an ownership conflict on an allocation they can view. When another owner holds the proposed FQDN, the allocation shows Failed with the proposed FQDN and the reason. The conflict clears when the FQDN becomes available, for example after the owning allocation releases its claim and cleanup finishes, or after a DNS administrator removes a conflicting corporate record. If the waiting allocation still exists and naming remains enabled, OSAC publishes its address under that FQDN once DNS is available. An otherwise healthy VM and ExternalIP can be provisioned and used by address during either failure. Publication resumes after a transient DNS outage on the same allocation. Design and UX can select the exact screens, commands and API resources. [User]

#### Decision (D5)

Deliver all three role-scoped reads in the UI, CLI and API. Tenant Admins can read the naming setting and assigned domain before the first allocation. Infrastructure admins can investigate cleanup after release. To show Published, OSAC requires the DNS integration to confirm both that OSAC manages the record for this allocation and that the record points to its address in the selected DNS zone or view. A different owner’s record at the same FQDN and address is an ownership conflict. If OSAC learns that a published record is missing, points elsewhere, or belongs to another owner, all three interfaces stop showing Published until the integration confirms the allocation’s own record again. As long as naming is enabled and the allocation exists, OSAC continues to request its assigned name. The integration handles restoration according to its normal behavior and must respect records owned by others. [User]

---

### R2.Q3 — Integration and release evidence

What must OSAC demonstrate for 0.6?

#### Answer

OSAC publishes and removes ExternalIP records in the DNS service the provider uses. The first deployment needs a private zone that colleagues on the corporate network can resolve. [User]

#### Decision (D6)

With only ExternalIP naming enabled, at least one supported integration must demonstrate the allocation lifecycle end to end in a private zone. During release qualification, once publication has converged, a permitted client outside the tenant VirtualNetwork must resolve each name to that allocation’s own IPv4 address. This check covers an independent reservation before its first attachment and automatic allocations for VMs and standalone bare-metal instances. The independent reservation, automatic VM allocation, and automatic standalone bare-metal allocation must each reach **Published** as defined in [D5](#decision-d5). On release, OSAC removes the allocation’s records while preserving records owned by others. [User]

## Remaining Gaps

The design task tracks the initial integration, the private-zone evaluation, and the test plan for these outcomes and the cleanup and domain-change decisions in [D4](#decision-d4). [Design and test-plan handoff](https://redhat.atlassian.net/browse/OSAC-6159?focusedCommentId=19870242)
