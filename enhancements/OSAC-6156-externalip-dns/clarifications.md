# Clarification Log — OSAC-6158

## Status

The November 30, 2026 discussion established six decisions for the 0.6 PRD. The December 1 revisions cover same-project name conflicts, address-reuse risk, confirmation of record ownership, and release evidence for both allocation paths. Open product gaps: zero. Clarification exit criteria are met. The release still requires evidence from a deployed integration. [PRD task](https://redhat.atlassian.net/browse/OSAC-6158) · [Feature rewritten November 25](https://redhat.atlassian.net/browse/OSAC-6156)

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

The requester chooses the OSAC name of the VM or standalone bare-metal instance at creation. For automatic external access, OSAC uses that name as the default first label of the allocation’s DNS name. For a reservation named `payments`, the readable part of the allocation’s DNS name comes from `payments`. In both cases OSAC derives a fully qualified domain name (FQDN) under the provider’s chosen suffix. Users and automation can read that name and its publication status. [OSAC resource naming decision](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1061-resource-names/design.md#auto-generate-names-when-not-provided)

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

Disabling naming starts removal of that tenant’s managed ExternalIP records and preserves its addresses and attachments. The admin can change the selected zone or suffix while naming is off. Publication resumes only when naming is enabled again and uses the current selection for every eligible allocation, including those acquired while naming was off. Surviving allocations that held a name regain their original FQDNs if the suffix is the same. If the suffix changes, OSAC derives new FQDNs under the ownership and conflict rules in D2. [User]

The November 30 scope decision covers changing a tenant’s assigned DNS zone or suffix while retaining its allocations and attachments. With naming enabled, OSAC publishes the new names and removes the obsolete records it owns, including when both suffixes use the same zone. The admin can see publication status and outstanding cleanup. Either operation may finish first, and lookups may be interrupted. Whether naming is on or off, OSAC rejects a change to its own DNS settings if it would discard the only configured way to remove records it still owns. It identifies the affected zone and records. If the DNS provider revokes access directly, unfinished cleanup stays visible and OSAC retries when access returns. [Earlier cleanup safeguard](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d10) [User]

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

Does 0.6 have to wait for a proven Operator/Infoblox path? What can OSAC say about other providers?

#### Answer

The Cloud Infrastructure Admin sets up access to the provider’s DNS service for ExternalIP records. Infoblox through Red Hat’s OpenShift External DNS Operator is the initial target. OSAC follows the DNS provider support Red Hat documents for the specific Operator version OSAC supports. OSAC evaluates the ExternalIP workflow in the intended private Infoblox zone, documents which behaviors passed and any gaps, and reports any additional providers it exercises. Another supported integration can qualify 0.6. [User]

#### Impact

The November 25 correction names Infoblox as the requested backend. Red Hat’s 4.22 documentation, checked November 30, describes Service and Route sources and an Infoblox public-zone example. The evidence reviewed to date does not establish deployed private-zone publication for a detached OSAC ExternalIP. Record which workflows OSAC demonstrated and which providers the Operator documents. [OpenShift 4.22 Networking Operators, chapter 4](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html-single/networking_operators/index) · [November 25 qualification decision](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d8)

#### Decision (D6)

Qualify at least one supported integration end to end in a private DNS zone with only ExternalIP naming enabled. Run the outside lookups from a permitted client on the corporate network or a lab network with equivalent access to the private zone. The qualifying integration must demonstrate each of the following outcomes. [Clarify: R2.Q1] [User]

- Before its first attachment, resolve an independent reservation’s name to its address from outside the tenant VirtualNetwork. Create a VM with automatic external access and resolve its VM-derived name to its allocated address from the same client. Verify that both allocations show Published while the reservation is still unattached. For each, the DNS integration must confirm that the record OSAC manages for that allocation points to its address in the selected zone or view, as required by [D5](#decision-d5). Delete the VM. Verify that OSAC removes the automatic allocation’s record from authoritative DNS and that the reservation’s name still resolves there to its original address. Attach the reservation to a VM that lacks DNS access and repeat the outside lookup.
- Create a standalone bare-metal instance with automatic external access. Verify that its allocation shows Published and that the same outside client resolves the instance-derived name to the allocated address. Delete the instance and verify that its authoritative DNS record is removed and the independent reservation’s record survives.
- Start with a DNS record under another owner’s control at the proposed FQDN, pointing to the exact address of the allocation. When OSAC attempts publication in that zone or view, verify that the allocation shows an ownership conflict even though a lookup returns the expected address. Release the allocation and verify that the other owner’s record survives cleanup.
- Verify authoritative deletion of OSAC-managed records on release and tenant disablement. After disablement and re-enablement under the same suffix during an outage, surviving allocations that held names must resolve under their original names. Cleanup must remove records still owned by released allocations and preserve a replacement’s record even if it has the same name and address.
- Change the tenant’s assigned domain with both zones available. Verify that the allocation and its attachment stay in place, a permitted outside client resolves the new name to the same address, and OSAC removes its obsolete record from the former zone. Unrelated records in that zone must survive.

Evaluate the workflow in the intended private Infoblox zone and record the results and any gaps even if another integration qualifies the release. [User]

## Remaining Gaps

The design covers how the name format distinguishes tenants and projects and how the initial Operator/Infoblox integration publishes and confirms an allocation’s record in the intended zone or view. Its test plan covers the release scenarios in D6. Engineering and QE own the deployment evidence and record which additional Operator providers they exercise. The test plan should also cover tenant-wide changes in a shared zone that serves another tenant and existing CaaS endpoints. Support guidance should distinguish authoritative publication, lookup from a client network, and reachability of an attached VM. [Design task OSAC-6159](https://redhat.atlassian.net/browse/OSAC-6159) [User]

In one project, request automatic external access for a VM named `build-07` and reserve a separate address named `build-07`. Exercise both orders for claiming the same FQDN. Verify that the first allocation retains the name and the other shows the conflict and remains usable by IP. In one run, release the waiting allocation and verify the owner’s record survives. In another, release the owner and verify that the same FQDN resolves to the waiting allocation’s address after cleanup and publication. [User]

Enable naming for a tenant that already has a VM-created ExternalIP, an unattached reservation named `payments`, and the `default-nat` address created during onboarding. Verify that only the VM-created address and the reservation receive managed DNS records. [Tenant networking defaults](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1433-default-networking/design.md#L160) [User]

Release a tenant’s last eligible ExternalIP while DNS is unavailable, then request tenant deletion once networking dependencies permit it. Check that an infrastructure admin can still identify the tenant, zone, and name awaiting cleanup and that OSAC removes its record when access returns. Document whether tenant deletion waits and what the admin sees. [Tenant deletion rules](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards) [User]

The Operator source reviewed November 30, 2026 distinguishes the DNS publisher from the resources it watches. Changing the publisher’s zone filter leaves old records behind. Deleting the publisher also provides no guarantee of DNS cleanup. Its Route 53 test instead withdraws a source Service and checks for deletion while the old publisher can still reach the zone. Evaluate that sequence for a detached allocation in the intended private Infoblox zone, including what confirms publication and cleanup for that allocation. [Operator zone API](https://github.com/openshift/external-dns-operator/blob/4ec515f3d7fbcc2bf91844907cc440a82e91362a/api/v1beta1/externaldns_types.go#L87-L103) · [Publisher reconciliation](https://github.com/openshift/external-dns-operator/blob/4ec515f3d7fbcc2bf91844907cc440a82e91362a/pkg/operator/controller/externaldns/controller.go#L146-L159) · [Route 53 source deletion test](https://github.com/openshift/external-dns-operator/blob/4ec515f3d7fbcc2bf91844907cc440a82e91362a/test/e2e_sharedvpc/shared_vpc_test.go#L103-L128)

The Red Hat Operator code checked November 30, 2026 reports publisher health on the ExternalDNS resource. Design must identify what confirms ownership and publication of the individual allocation’s record in the intended Infoblox view. In that lab, leave naming enabled and the allocation in place, then have a DNS administrator delete its published record directly in Infoblox. Record what the integration reports for that name, what OSAC shows, and whether the integration restores the record. [Operator status implementation](https://github.com/openshift/external-dns-operator/blob/08fff3ff8811989c67f2380d254fca1223d099bf/pkg/operator/controller/externaldns/status.go#L33-L63) · [Design handoff](https://redhat.atlassian.net/browse/OSAC-6159?focusedCommentId=19828231)

As a resilience exercise, try a domain change while the former zone is unavailable. Record what the admin sees during the outage. After access returns, check that the new name resolves and cleanup removes only obsolete OSAC-owned records. Publication during the outage is optional for 0.6. Also exercise a return to the original domain before cleanup finishes and check that a delayed retry preserves the current record. If the integration can target two DNS views with the same suffix, check that an admin can identify which destination still needs cleanup. [User]

Also test a zone change while naming is off. Start with a published allocation in A, disable naming, select a different suffix in B, and reserve a second address. Verify that neither name is published in B while naming is off. After re-enabling, look up both names in B and verify that each resolves to its allocated address. Verify that OSAC removes the obsolete record in A once access permits. [User]

In the operating guidance for changing suffixes, explain what happens if another owner already holds the proposed name in the new zone. OSAC reports the conflict and preserves that owner's record. Cleanup can retire the old name before the new one is usable, so admins planning a move should allow for a gap in DNS resolution. [User]

In the private Infoblox lab, start with a tenant that has two allocations. Before changing its domain, have a DNS administrator create a record at one allocation’s proposed name in the new zone, pointing to its correct address. Change the domain. Verify that the other allocation publishes, while the first shows an ownership conflict even though an outside lookup returns the expected address. As a Tenant User, check the conflict in the UI, CLI, and API. Each should identify the affected FQDN and explain the conflict without exposing another tenant’s identity or private provider diagnostics. Release the first allocation and verify that the administrator’s record survives cleanup. [Tenant-facing networking errors](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1433-unified-networking/design.md#L250) [User]

Evaluate whether an existing cluster DNS configuration or compatible Operator installation can serve both cluster and ExternalIP names, including where zones or permissions differ. [October 29 existing-installation question](https://github.com/osac-project/enhancement-proposals/pull/445#discussion_r4418976537)

Review DNS publication and cleanup with the CaaS maintainers. Document what the ExternalIP integration can reuse and how it will preserve ownership and cleanup of existing cluster API and application endpoint records. CaaS endpoint migration remains separate. [October 29 convergence question and follow-up](https://github.com/osac-project/enhancement-proposals/pull/445#discussion_r4419048325) · [CaaS endpoint DNS design](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1436-caas-networking/design.md#endpoint-feedback-and-dns)
