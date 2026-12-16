---
title: vmaas-networking-ui
authors:
  - brotman@redhat.com
creation-date: 2026-11-19
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-5652
  - https://redhat.atlassian.net/browse/OSAC-1435
  - https://redhat.atlassian.net/browse/OSAC-6121
see-also:
  - "/enhancements/OSAC-1435-vmaas-networking/ux-design.md"
  - "/enhancements/OSAC-1435-vmaas-networking/prd.md"
  - "/enhancements/OSAC-1435-vmaas-networking/design.md"
replaces:
superseded-by:
---

# VMaaS Networking — UI Design Addendum

This addendum maps the [UX design](ux-design.md) to the `osac-ui`
implementation. It changes no UX decisions; it records where each screen
lives and which API field each UI item reads or writes. [OSAC-5652]

## 1. Create VM wizard — Networking step

Implemented in the existing VM create wizard's Networking step:

- **Tenant default / Custom network** choice, the summarized default
  (VirtualNetwork, Subnet, SecurityGroups), and the Custom pickers follow
  the UX design.
- **Auto-attach external IP** default and the network choice come from the
  catalog item the VM is launched from; when the catalog item locks the
  field, the toggle is disabled and the field is omitted from the request.
- The VirtualNetwork picker lists only VirtualNetworks with
  `status.state == READY` and interface role primary, because this choice is
  the VM's primary interface. [PRD FR-1] After a VirtualNetwork is selected,
  the Subnet
  field always uses a dropdown scoped to that VirtualNetwork and lists only
  Subnets with `status.state == READY`. Its helper text says, "Only subnets
  supporting virtual machines are shown." The dropdown is also filtered to
  Subnets with `compute_instance_supported == true`.
- The SecurityGroups picker is scoped to the selected VirtualNetwork and lists
  only SecurityGroups with `status.state == READY`.
- **Secondary interfaces** list: shown only when the capabilities response
  reports `secondary_interfaces` as true, and hidden when the catalog item
  locks `network_attachments`. Each row is the shared
  `NetworkAttachmentPickers` with `interfaceRole="secondary"`
  ([Unified UI design](/enhancements/OSAC-1433-unified-networking/ui-design.md#workload-network-attachment-pickers)):
  a VirtualNetwork picker that lists only VirtualNetworks with
  `status.state == READY` and interface role secondary, then a Subnet
  dropdown scoped to that VirtualNetwork that lists only Subnets with
  `status.state == READY` and `compute_instance_supported == true` (name and
  IPv4 CIDR), then a SecurityGroups picker scoped to that VirtualNetwork that
  lists only SecurityGroups with `status.state == READY`, where at least one
  is required. When the selected Subnet's `ipv4_address_assignment` is
  `STATIC`, the row also has a required **IP address** text field (IPv4,
  helper text "A free address in <Subnet CIDR>."), sent as the entry's
  `ipv4_address`; for any other Subnet the field is hidden and nothing is
  sent. The server checks that the address is inside the Subnet and free.
  **Add interface** adds a row, up to seven, or up to one less than the
  catalog item's `network_attachments` `maxItems` when that is lower (the
  primary entry counts toward it), and each row has
  **Remove**. A row without a VirtualNetwork, a Subnet, a SecurityGroup, or,
  on a static Subnet, an IPv4 address blocks the wizard's next step. Rows are sent after the primary entry, in row order; with Tenant
  default, only the rows are sent and the server adds the default primary
  attachment. The remaining attachment rules are checked by the create call
  (section 4). [PRD FR-10, FR-11, FR-13, FR-15]
- The network attachments are immutable after create. [PRD FR-14]

## 2. VM details page

- **External IP** renders the attached ExternalIP as a read-only value.
- **Networking** renders the resolved network fields as read-only entries,
  once per interface in the order of
  `compute_network_attachment_statuses`: the primary interface first, then
  each secondary interface, each with its interface name (`tenant` for
  the primary interface, `net<i>` for the secondary interface at stored
  index i) and its IP address. A secondary
  interface whose address is empty renders "—". [PRD FR-4, FR-12]

## 3. Field mapping

| UI item | Screen | API field | Direction |
|---|---|---|---|
| Tenant default / Custom network choice | Wizard, Networking step | Presence of the primary entry in `ComputeInstance.spec.network_attachments` (no entry on a primary-role VirtualNetwork = tenant default) | write |
| VirtualNetwork picker (READY, interface role primary) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[0].subnet` → owner VirtualNetwork | write |
| Subnet dropdown (selected VirtualNetwork, READY, VM-compatible; name + IPv4 CIDR) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[0].subnet` | write |
| SecurityGroups picker (selected VirtualNetwork, READY only) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[0].security_groups` | write |
| Auto-attach external IP toggle | Wizard, Networking step | `ComputeInstance.spec.auto_external_ip_attachment` | write |
| Secondary interfaces list (shown or hidden) | Wizard, Networking step | `secondary_interfaces` in the networking part of `CapabilitiesGetResponse` | read |
| Secondary interface row — VirtualNetwork picker (READY, interface role secondary) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[n].subnet` → owner VirtualNetwork; `VirtualNetwork.spec.interface_role` for the filter | write |
| Secondary interface row — Subnet dropdown (selected VirtualNetwork, READY, VM-compatible; name + IPv4 CIDR) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[n].subnet`, one entry per row | write |
| Secondary interface row — SecurityGroups picker (selected VirtualNetwork, READY only, at least one) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[n].security_groups` | write |
| Secondary interface row — IP address (shown and required on a static Subnet) | Wizard, Networking step | `ComputeInstance.spec.network_attachments[n].ipv4_address`; `Subnet.spec.ipv4_address_assignment` for showing it | write |
| External IP value | VM details | attached ExternalIP from `ExternalIPAttachments` / `ExternalIPs` | read |
| Networking — VirtualNetwork | VM details | `ComputeInstance.status.compute_network_attachment_statuses[0].subnet_ref` → owner VirtualNetwork | read |
| Networking — Subnet | VM details | `ComputeInstance.status.compute_network_attachment_statuses[0].subnet_ref` | read |
| Networking — SecurityGroups | VM details | `ComputeInstance.spec.network_attachments[0].security_groups` (resolved) | read |
| Networking — IP address | VM details | `ComputeInstance.status.internal_ip_address` | read |
| Networking — interface name (`tenant`, `net<i>`) | VM details | Stored index in `ComputeInstance.status.compute_network_attachment_statuses` (0 is `tenant`, i is `net<i>`) | read |
| Networking — secondary interface i: VirtualNetwork, Subnet | VM details | `ComputeInstance.status.compute_network_attachment_statuses[i].subnet_ref` (and its owner VirtualNetwork) | read |
| Networking — secondary interface i: SecurityGroups | VM details | `ComputeInstance.spec.network_attachments[i].security_groups` | read |
| Networking — secondary interface i: IP address | VM details | `ComputeInstance.status.compute_network_attachment_statuses[i].ip_address` | read |

## 4. Errors on VM create

An error returned by the VM create call is shown in the wizard footer.

## 5. Out of scope

Post-create status visibility — error handling and in-progress information
such as network assignment and external IP attachment in progress or
failed, and the VM Details provisioning stepper — is part of the VM status
visibility outcome ([OSAC-6578](https://redhat.atlassian.net/browse/OSAC-6578))
and is covered by:

- [Expose ComputeInstance Provisioning Failures During Retries](/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures/prd.md)
  (Carlo Lobrano, [OSAC-6008](https://redhat.atlassian.net/browse/OSAC-6008))
- [Open PR: Expose VM configuration operation status across UI, API, and CLI](https://github.com/osac-project/enhancement-proposals/pull/466)
  ([OSAC-7158](https://redhat.atlassian.net/browse/OSAC-7158))
- [Show VM provisioning progress and failures](https://redhat.atlassian.net/browse/OSAC-7681)
  ([OSAC-7681](https://redhat.atlassian.net/browse/OSAC-7681)) — the VM
  Details provisioning stepper

No protobuf, endpoint, RBAC, or persistence changes in this addendum. The
data comes from the `ComputeInstances` create/get contract, and, for
secondary interfaces, from the VirtualNetwork interface role, the Subnet's
addressing mode, and the capabilities response that the
[Unified Networking design](/enhancements/OSAC-1433-unified-networking/design.md)
defines.
