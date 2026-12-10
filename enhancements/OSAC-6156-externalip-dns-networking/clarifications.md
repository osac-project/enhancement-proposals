# Clarification Log — OSAC-6158

## Status

The November 30, 2026 discussion established six decisions for the 0.6 PRD. On December 2 the Feature owner approved `Publication requested` after submission for 0.6 (D5) and independent DNS evidence for release (D6). Per-allocation results remain the longer-term goal. The December 8 revision clarifies how disabling naming releases claims and how re-enablement resolves conflicts (D2 and D4). D2 also records the five prefixes reserved for ExternalIP DNS labels in 0.6. [PRD task](https://redhat.atlassian.net/browse/OSAC-6158) · [Feature](https://redhat.atlassian.net/browse/OSAC-6156)

## Round 1 — What receives a DNS name?

### R1.Q1 — Tenant enablement

Should the provider configure automatic VM ExternalIPs and separately reserved ExternalIPs independently?

#### Answer

The Feature owner chose one ExternalIP DNS setting per tenant. Multiple tenants can select the same registered domain. The Cloud Provider Admin enables naming and selects the publication zone. OSAC manages the records. Tenant Users can choose a reservation’s resource name and read its assigned DNS name.

#### Impact

With tenant naming enabled, automatic ExternalIPs for VMs and standalone bare-metal instances and independently reserved ExternalIPs are eligible for DNS publication. A reservation can be published before its first attachment. CaaS keeps its existing cluster API and application names. [Bare-metal automatic external access](https://github.com/osac-project/enhancement-proposals/blob/070381694e7f83ac2deeb95ac06884783277ae9f/enhancements/OSAC-1437-bmaas-networking/design.md#automatic-external-access)

#### Decision (D1)

One tenant-level setting covers existing and new eligible ExternalIP allocations in both modes. On December 1, 2026, the Feature owner confirmed that automatic naming includes standalone BMaaS alongside VMaaS. Only OSAC writes their managed DNS records. Tenant-controlled DNS aliases and arbitrary record writes are outside the 0.6 scope.

---

### R1.Q2 — Name assignment

What can a tenant rely on when creating a VM named `build-07` with automatic external access or reserving an ExternalIP named `payments`?

#### Answer

For all three paths, the first label is the exact resource name of the ExternalIP. A reservation named `payments` uses `payments`. A VM or standalone bare-metal instance with automatic access uses its system-created `auto-eip-<full-workload-uuid>` ExternalIP name. Users can read the complete FQDN and copy it from the allocation or attached workload.

#### Impact

Independent reservations can reuse a name across tenants or full project paths. Their stable project tokens distinguish them even when the tenants select the same registered domain. A tenant can use its reservation before attachment and keep it across consumer changes, including a supported NAT gateway. A valid name over 48 characters keeps its resource identity and IPv4 and reports `DNSLabelTooLong` without an FQDN. A deleted Project’s token stays retired for the life of the deployment.

#### Decision (D2)

By default, the part OSAC generates to distinguish tenants and projects does not include their literal names. The chosen resource name and the provider’s DNS suffix remain visible in the zone.

In 0.6, OSAC reserves `a-`, `aaaa-`, `cname-`, `ns-` and `external-dns-` at the start of the generated readable label. The first four avoid ambiguous ownership metadata in the evaluated publisher. The fifth keeps addresses out of its ownership TXT namespace. This applies equally to existing and new independent reservations and automatic VM and standalone bare-metal allocations. With naming enabled, a matching allocation has no FQDN or publication request. Its DNS status identifies the reserved prefix. Its resource name, IPv4 and attachment lifecycle remain available. This replaces arbitration over shared ownership TXT names between differently named allocations. [Design and registry evidence](design.md#implementation-detailsnotesconstraints)

When naming is enabled, consider all eligible allocations with an assigned IPv4. A same-named VM and independent reservation can each publish because they have distinct ExternalIP names. If OSAC detects actual overlap with an existing allocation claim or a former ExternalIP writer, the reservation shows its proposed FQDN and `NameConflict`, retains its IPv4 and retries when the name becomes available.

Completed disablement releases the claims. Re-enable evaluates the currently eligible allocations under the selected suffix. The December 9 decision supersedes the former workload-name derivation, automatic shortening and age-based selection between a workload and a same-named reservation. A suffix change follows D4. [User]

---

### R1.Q3 — Future internal VM names

What happens if an administrator later enables both ExternalIP DNS and internal VM DNS under the same suffix?

#### Answer

Both names must coexist. The ExternalIP name resolves to the allocation’s IPv4 address. A future internal VM name resolves to the VM’s primary tenant-network IPv4 address. Distinct FQDNs prevent the two records from colliding in a shared zone.

#### Impact

For example, a reservation’s `build-07.k4m7s.access.corp.example` and an illustrative internal name `build-07.vm.corp.example` share the corporate suffix `corp.example` and identify different addresses. The ExternalIP project token `k4m7s` hides the tenant and project names. The provider may also use separate zones. The internal VM naming feature owns the internal name format, its relationship to the guest hostname, publication, and guest resolver settings. [Internal VM naming Feature](https://redhat.atlassian.net/browse/OSAC-8255)

#### Decision (D3)

The 0.6 ExternalIP naming design leaves room for a distinct internal VM name under the same suffix. ExternalIP publication and cleanup preserve records owned by others. The internal VM naming Feature owns the reciprocal acceptance check. With the external allocation and its DNS configuration unchanged, enabling, disabling, or cleaning up internal VM DNS preserves the published ExternalIP FQDN, its IPv4 answer, and the networks from which it can be resolved. [OSAC-8255](https://redhat.atlassian.net/browse/OSAC-8255)

For 0.6, independent CaaS and ExternalIP writers may share the authoritative zone and view only with verified, provider-enforced disjoint write subtrees. When the installer has both effective suffixes in the same authority/view, it rejects equality or parent/child overlap. The DNS and Cloud Infrastructure Admins verify provider permissions before sharing and preserve isolation on day-two changes, including across deployments. The open design question concerns a mandatory day-two Fulfillment create guard. Existing CaaS publication and confirmed endpoint cleanup continue independently. An ExternalIP-only site needs no CaaS DNS driver. [Coexistence contract and review question](design.md#coexistence-with-caas)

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

For 0.6, the feature accepts the risk that traffic using the retired name can reach the next holder, including a different tenant, while authoritative DNS cleanup is pending or a resolver still has a cached answer. During a DNS outage, even a fresh query can return the retired address until authoritative cleanup succeeds. After that, resolvers can still serve a cached answer until it expires. Operator guidance will explain both windows and show infrastructure admins where to find pending cleanup. [User]

Disabling naming withdraws only that tenant’s managed ExternalIP names. Its IP reservations and attachments survive. OSAC releases the name claims once it confirms that the publication sources have been withdrawn. Authoritative DNS cleanup can continue afterward. Re-enabling applies D2 to all eligible allocations, including those acquired while naming was off. Under the same suffix, an uncontested reservation gets the same FQDN. A protected name continues to report a conflict until its blocker clears. [User]

Changing a tenant’s zone or suffix preserves its allocations and attachments, including when both suffixes use the same zone. OSAC publishes names for eligible allocations under the ownership and conflict rules in D2 and removes the obsolete records it owns. Lookups may be interrupted. If DNS access fails, unfinished cleanup remains visible and OSAC retries when access returns. OSAC rejects changes to its DNS settings that would discard its only way to clean up records it still owns. The December 1 scope decision supersedes the November 30 requirement to change domains while naming stays enabled. Design determines the admin workflow and the order of publication and cleanup. A planned move with both zones available is sufficient for 0.6 qualification. [Review discussion](https://github.com/osac-project/enhancement-proposals/pull/572#discussion_r4757048974) · [Earlier cleanup safeguard](https://github.com/osac-project/enhancement-proposals/blob/6dd6656a44fd49bc5e9d778435cccb3ebe7216f4/enhancements/OSAC-6156-common-dns/clarifications.md#decision-d10) [User]

---

### R2.Q2 — Visibility in the UI, CLI and API

Where can each persona find the information they need, including when there is no allocation to inspect?

#### Answer

The Feature owner confirmed the following reads in all three interfaces, subject to existing permissions.

| Persona | Information available in the UI, CLI and API |
|---|---|
| Tenant User | On each allocation they can view, whether naming is disabled for their tenant. Once a disable completes withdrawal, the allocation shows `Disabled` and omits its former name. With naming enabled, they can see the assigned FQDN and its publication status even when the allocation is detached. In the UI, this belongs with External IPs. |
| Tenant Admin | Whether ExternalIP naming is enabled for their tenant and which DNS domain is assigned, even while naming is off or the tenant has no ExternalIPs. The Cloud Provider Admin controls both settings. |
| Cloud Infrastructure Admin | Failed publications and the tenant, zone, and FQDN of each pending or failed cleanup, including former zones and allocations that have left inventory. |

#### Impact

Infrastructure admins can find unfinished cleanup after release. OSAC reports its own claim conflicts and submission failures. After successful submission, a foreign DNS record or an individual DNS write failure can both leave the allocation at `Publication requested`. The allocation remains usable by IP. The publisher keeps reconciling the assigned name and must preserve records owned by others. [User]

#### Decision (D5)

For 0.6, show `Publication requested` in the UI, CLI and API after OSAC submits the current allocation’s publication request. Publisher health is a shared diagnostic. An administrator can investigate cleanup after release, and a Tenant Admin can read the domain and setting before the first allocation. The December 2 approval supersedes the requirement to show confirmed publication, drift or provider-only conflicts at runtime in 0.6. [User]

The longer-term goal is to surface the supported publisher’s result for the current allocation. Reserve `Published` for evidence confirming its ownership and expected address in the selected view. When the integration reports a failure, foreign owner or drift, reflect what it observed. [User]

---

### R2.Q3 — Integration and release evidence

What must OSAC demonstrate for 0.6?

#### Answer

OSAC publishes and removes ExternalIP records in the DNS service the provider uses. The first deployment needs a private zone that colleagues on the corporate network can resolve. [User]

#### Decision (D6)

With only ExternalIP naming enabled, qualify an independent reservation before attachment, an automatic VM allocation, and an automatic standalone bare-metal allocation. For each, verify the allocation’s ownership and exact IPv4 at the private-zone authority, resolve the FQDN from a permitted client outside the tenant VirtualNetwork, and verify removal on release with other owners’ records preserved. Record the 0.6 runtime status from [D5](#decision-d5) separately. CI and qualification lookups supply test evidence. [User, December 2, 2026]

## Remaining Gaps

The design task tracks the initial integration, the private-zone evaluation, and the test plan for these outcomes and the cleanup and domain-change decisions in [D4](#decision-d4). [Design and test-plan handoff](https://redhat.atlassian.net/browse/OSAC-6159?focusedCommentId=19870242)
