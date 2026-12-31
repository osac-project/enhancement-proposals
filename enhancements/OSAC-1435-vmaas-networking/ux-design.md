---
title: vmaas-networking-ux
authors:
  - brotman@redhat.com
creation-date: 2026-11-18
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-5652
  - https://redhat.atlassian.net/browse/OSAC-6121
see-also:
  - "/enhancements/OSAC-1435-vmaas-networking/prd.md"
  - "/enhancements/OSAC-1435-vmaas-networking/design.md"
  - "/enhancements/OSAC-1435-vmaas-networking/ui-design.md"
replaces:
superseded-by:
---

# VMaaS Networking — UX Design

---

## 1. Create VM — Networking

The Networking step offers **Tenant default** and **Custom network**. Tenant
default summarizes virtual network, subnet, and security groups.

![Create VM networking — tenant default](assets/01-create-default-network.png)

The **Auto-attach external IP** toggle default and the network choice come
from the catalog item the VM is launched from. When the catalog item locks
`auto_external_ip_attachment` or `network_attachments`, the control is
disabled and the field is left out of the request.

Custom network lets the user choose a virtual network, subnet, and security
groups. This choice, or the tenant default, is the VM's primary interface, so
the virtual network picker offers only networks created for primary
interfaces. A VM's interfaces cannot change after create. [PRD FR-1, FR-14]

![Create VM networking — custom network](assets/02-create-custom-network.png)

The Subnet field always uses a dropdown and shows each Subnet's name and IPv4
CIDR. Its helper text says, "Only subnets supporting virtual machines are
shown." The dropdown is filtered to Subnets with
`compute_instance_supported == true`.

Below the network choice, a **Secondary interfaces** list lets the user add
up to seven rows, with either network choice, and remove any row. Each row
has the same pickers as a custom network: a virtual network picker, which
offers only networks created for secondary interfaces, then a Subnet dropdown
for that virtual network, which shows each Subnet's name and IPv4 CIDR, then a
security groups picker for that virtual network, where at least one group is
required. When the chosen Subnet has static addressing, the row says, "Set
this interface's address inside the virtual machine after it starts, for
example through its console." Helper text for the list says, "Secondary
interfaces have no default route and no external IP. Some images need DHCP
turned on inside the virtual machine for them." The list is shown only in a deployment that
offers secondary interfaces, and not when the catalog item locks
`network_attachments`. When the catalog item has an editable default with
secondary interfaces, the list starts with one row for each of them, and the
user can change or remove the rows. [PRD FR-10, FR-11, FR-13, FR-15]

---

## 2. VM details page

The details page shows two entries — the External IP and the Networking
entry, whose three fields are the resolved network resources:

- **External IP** — A plain read-only value.
- **Networking** — the resolved network fields as read-only entries:
  VirtualNetwork, Subnet, and Security Groups. A VM with secondary
  interfaces shows the same fields once per interface, the primary interface
  first, each with its interface name (`primary`, `net1` …) and its IP
  address; a secondary interface that has no
  address yet shows a dash ("—"), and one on a Subnet with static addressing
  shows "Set in the virtual machine" with the Subnet's CIDR and gateway.
  [PRD FR-4, FR-12]

![VM details networking — read-only external IP and network](assets/03-vm-details-networking.png)
