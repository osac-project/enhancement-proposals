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

Below the network choice, an **Additional interfaces** list lets the user add
up to seven rows, with either network choice, and remove any row. Each row
has the same pickers as a custom network: a virtual network picker, which
offers only networks created for additional interfaces, then a Subnet dropdown
for that virtual network, which shows each Subnet's name and IPv4 CIDR, then a
security groups picker for that virtual network, where at least one group is
required. When the chosen Subnet uses fixed addresses, the row also asks
for the **IP address**, a free address of that Subnet; on other Subnets the
field is not shown. Helper text says, "Additional interfaces get an address
on their subnet, with no default route and no external IP. The VM sets up
every interface at its first start; it is ready once every interface has
an address." The list is shown only in a deployment that
offers additional interfaces, and not when the catalog item locks
`network_attachments`. [PRD FR-10, FR-11, FR-13, FR-15]

---

## 2. VM details page

The details page shows two entries — the External IP and the Networking
entry, whose three fields are the resolved network resources:

- **External IP** — A plain read-only value.
- **Networking** — the resolved network fields as read-only entries:
  VirtualNetwork, Subnet, and Security Groups. A VM with additional
  interfaces shows the same fields once per interface, the primary interface
  first, each with its interface name (`tenant`, `net1` …) and its IP
  address; an additional interface that has no
  address yet shows a dash ("—"). [PRD FR-4, FR-12]

![VM details networking — read-only external IP and network](assets/03-vm-details-networking.png)
