# Clarification Log — OSAC-6158

## Status

Two rounds of questions and answers from the November 30, 2026 discussion are recorded below. They establish six decisions for the 0.6 PRD. Open product gaps: zero. Clarification exit criteria are met. The release still requires evidence from a deployed integration. [PRD task](https://redhat.atlassian.net/browse/OSAC-6158) · [Feature rewritten November 25](https://redhat.atlassian.net/browse/OSAC-6156)

## Round 1 — What receives a DNS name?

### R1.Q1 — Tenant enablement

Should the provider configure automatic VM ExternalIPs and separately reserved ExternalIPs independently?

#### Answer

The Feature owner chose one ExternalIP DNS setting per tenant. The Cloud Provider Admin enables naming and selects the publication zone. OSAC manages the records. Tenant Users can choose a reservation’s resource name and read its assigned DNS name.

#### Impact

A tenant can have a VM-created ExternalIP and a separate reservation awaiting attachment. With naming enabled, both receive names. The VM networking contract permits one active ExternalIP attachment per VM. [VM networking design](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1435-vmaas-networking/design.md#externalipattachment-target-compute_instance)

#### Decision (D1)

One tenant-level setting covers existing and new eligible ExternalIP allocations in both modes. Only OSAC writes their managed DNS records. Tenant-controlled DNS aliases and arbitrary record writes are outside the 0.6 scope.

---

### R1.Q2 — Name assignment

What can a tenant rely on when creating a VM named `build-07` with automatic external access or reserving an ExternalIP named `payments`?

#### Answer

The requester chooses the VM’s OSAC name at creation. For automatic external access, OSAC uses that name as the default first label of the allocation’s DNS name. For a reservation named `payments`, the readable part of the allocation’s DNS name comes from `payments`. In both cases OSAC assigns a fully qualified domain name (FQDN) under the provider’s chosen suffix and exposes it for users and automation to read. [OSAC resource naming decision](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1061-resource-names/design.md#auto-generate-names-when-not-provided)

#### Impact

Two tenants or projects can use the same resource name safely, including nested projects with the same leaf name. An automatic allocation and a reservation with the same readable label in one project also receive distinct FQDNs. Design determines the rest of the name and documents the stable, unique spelling used when a VM name exceeds the DNS integration’s label limit.

#### Decision (D2)

The ExternalIP allocation owns the assigned FQDN throughout its life. Preserve a readable name derived from the appropriate resource, stable under the chosen suffix and unique across allocations. Clients can discover the complete FQDN after assignment.

---

### R1.Q3 — Future internal VM names

What happens if an administrator later enables both ExternalIP DNS and internal VM DNS under the same suffix?

#### Answer

Both names must coexist. The ExternalIP name resolves to the allocation’s IPv4 address. A future internal VM name resolves to the VM’s primary tenant-network IPv4 address. Distinct FQDNs prevent the two records from colliding in a shared zone.

#### Impact

For example, the provider might publish the allocation as `build-07.dev.north.access.corp.example` and a future internal VM name as `build-07.dev.north.vm.corp.example`. Both share the corporate suffix `corp.example`. Here `dev` illustrates a project and `north` a tenant. The provider may also use separate zones. The internal VM naming feature owns the internal name format, its relationship to the guest hostname, publication, and guest resolver settings. [Internal VM naming Feature](https://redhat.atlassian.net/browse/OSAC-8255)

#### Decision (D3)

Choose ExternalIP names in 0.6 that can keep their spelling, answer and visibility when internal naming is introduced. Enabling, disabling or cleaning up either kind of record must preserve the other kind.

## Round 2 — What must users and administrators be able to observe?

### R2.Q1 — Outside lookup and allocation lifecycle

Who needs to resolve the name, and what happens to the DNS record as the address moves or is released?

#### Answer

The Cloud Provider Admin selects the publication zone. OSAC manages the allocation’s record there and reports its publication status. The provider’s DNS administrators control which networks can resolve the name. For example, they can make a private zone available over the corporate VPN. Once the record is published, a colleague on the VPN can look up the ExternalIP from a laptop outside the tenant VirtualNetwork, even if the VM has no DNS access.

If a tenant has both privately routed and internet-routable ExternalIPs, OSAC publishes both in the selected zone. For example, a provider can choose private DNS for corporate VPN users or a public zone for public lookup. Network routing determines whether the client can then reach the address. [Feature acceptance criteria](https://redhat.atlassian.net/browse/OSAC-6156)

#### Impact

Publication can finish before the first attachment. Once published, the reservation’s FQDN and IPv4 answer stay the same when the tenant detaches it from VM A and later attaches it to VM B. A VM-created allocation is released with its VM. OSAC resource permissions govern who can view the allocation in the UI, CLI, and API. [Allocation and attachment design](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)

#### Decision (D4)

Release triggers deletion of that allocation’s record. Disabling naming removes only the tenant’s managed ExternalIP records and preserves allocations and attachments. Re-enabling restores the original FQDNs for surviving allocations and publishes other eligible allocations. After a DNS outage, OSAC retries pending cleanup and preserves unrelated records, including a record now owned by a replacement allocation. Assess cleanup in authoritative DNS. A recursive resolver may still hold an earlier answer. [Feature acceptance criteria](https://redhat.atlassian.net/browse/OSAC-6156) · [November 25 recovery scenario](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d8)

---

### R2.Q2 — Visibility in the UI, CLI and API

Where can each persona find the information they need, including when there is no allocation to inspect?

#### Answer

The Feature owner confirmed all three interfaces for each of these reads, subject to existing permissions.

| Persona | Information available in the UI, CLI and API |
|---|---|
| Tenant User | On an allocation they can view, its assigned FQDN and publication status, including while detached or awaiting publication. In the UI, this belongs with External IPs. |
| Tenant Admin | On the tenant, its assigned DNS domain, including when the tenant holds zero ExternalIPs. |
| Cloud Infrastructure Admin | Failed publication and the affected name for pending or failed cleanup, including after the allocation has left inventory. |

#### Impact

An administrator who starts investigating after an outage must still be able to find unfinished cleanup. Design and UX can select the exact screens, commands and API resources.

#### Decision (D5)

Deliver all three role-scoped reads in the UI, CLI and API. Preserve tenant-level domain discovery without an allocation and infrastructure-admin cleanup visibility after release.

---

### R2.Q3 — Integration and release evidence

Does 0.6 have to wait for a proven Operator/Infoblox path? What can OSAC say about other providers?

#### Answer

Infoblox through Red Hat’s OpenShift External DNS Operator is the initial target. OSAC follows the DNS provider support Red Hat documents for the specific Operator version OSAC supports. OSAC evaluates the ExternalIP workflow in the intended private Infoblox zone, documents which behaviors passed and any gaps, and reports any additional providers it exercises. Another supported integration can qualify 0.6. [User]

#### Impact

The November 25 correction names Infoblox as the requested backend. Red Hat’s 4.22 documentation, checked November 30, describes Service and Route sources and an Infoblox public-zone example. The evidence reviewed to date does not establish deployed private-zone publication for a detached OSAC ExternalIP. Record which workflows OSAC demonstrated and which providers the Operator documents. [OpenShift 4.22 Networking Operators, chapter 4](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html-single/networking_operators/index) · [November 25 qualification decision](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d8)

#### Decision (D6)

Qualify at least one supported integration end to end with only ExternalIP naming enabled. From outside the tenant VirtualNetwork, verify lookup before attachment and while the attached VM lacks DNS access. Verify deletion on release and tenant disablement. After disablement and re-enablement during an outage, surviving allocations must resolve under their original names. Cleanup must remove records still owned by released allocations and preserve a replacement’s record even if it has the same name and address. Record the private-zone Infoblox results and any gaps even if another integration qualifies the release. [Clarify: R2.Q1] [User]

## Remaining Gaps

Design owns the collision-safe name format and the supported way to publish and confirm an allocation’s record in the intended DNS zone or view. Engineering and QE own the deployment evidence for D6 and record which additional Operator providers they exercise.

During design, evaluate whether a provider can reuse a compatible installation of the Red Hat OpenShift External DNS Operator. [October 29 existing-installation question](https://github.com/osac-project/enhancement-proposals/pull/445#discussion_r4418976537)

Review DNS publication and cleanup with the CaaS maintainers. Document what the ExternalIP integration can reuse and how it will preserve ownership and cleanup of existing cluster API and application endpoint records. CaaS endpoint migration remains separate. [October 29 convergence question and follow-up](https://github.com/osac-project/enhancement-proposals/pull/445#discussion_r4419048325) · [CaaS endpoint DNS design](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1436-caas-networking/design.md#endpoint-feedback-and-dns)
