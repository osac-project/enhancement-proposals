# Tenant Networking for NICo Bare Metal

| Field | Value |
|-------|-------|
| Author(s) | vladikr |
| Jira | [OSAC-7351](https://redhat.atlassian.net/browse/OSAC-7351) |
| PRD task | No linked task identified |
| Date | 2026-12-07 |
| Target milestone | 0.7 |
| Related PRDs | [NICo Backend Integration for BMaaS (OSAC-7195)](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-7195-nico-bmaas-integration/prd.md) |

## Problem Statement

OSAC-7195 covers the NICo-backed host lifecycle with OSAC networking disabled. Tenants still need to prepare a subnet before requesting a host, connect to the host at its assigned address, and reuse that subnet after release. Cloud Infrastructure Admins need to set each tenant’s site and approved IPv4 ranges once for both default and tenant-created networks.

## In Scope

- Creation, inspection, and deletion of tenant-created IPv4 VirtualNetworks and Subnets on a NICo FNN deployment, with readiness and failure feedback.
- Attachment of a BareMetalInstance to a tenant-chosen Subnet, visibility of its assigned address, and connectivity from authorized sources.
- Independent host and network lifecycles. The subnet remains available after host release. Tenants can delete unused subnets and networks they created. Onboarding defaults remain until the tenant itself is deleted.
- Administrator configuration of the site and approved IPv4 ranges for onboarding and tenant-created networks.
- Tenants can attach hosts only to their own subnets. Traffic between isolated tenant networks is denied. If a required SecurityGroup cannot be enforced, the attachment is rejected with a reason the tenant can act on.
- End-to-end validation of connectivity, isolation, recovery from interrupted requests, and cleanup.

## Out of Scope

- Host claim, OS installation, and host release through the BMaaS workflow covered by OSAC-7195.
- VM and cluster attachments, multi-site networking, IPv6, ExternalIP, ExternalIPAttachment, and NATGateway.
- Flat mode, Ethernet Virtualizer mode, and DPF.

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to configure the site and each tenant’s address entitlement once so that default and tenant-created networks use approved ranges.
- As a Cloud Infrastructure Admin, I want to diagnose and recover an interrupted network request so that the tenant can proceed without duplicate networks or disruption to other tenants.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want cross-tenant network references to be rejected so that tenants can attach hosts only to subnets they are authorized to use.

### Tenant User

- As a Tenant User, I want to create a VirtualNetwork and Subnet and see when my requested CIDR is ready so that I can prepare the network before requesting a host.
- As a Tenant User, I want to attach a GB300-class host to my chosen subnet and see its assigned address so that I can connect to it.
- As a Tenant User, I want to release a host and keep using its subnet so that I can attach a replacement host.

## Assumptions

- The site operator has prepared NICo FNN connectivity, eligible bare-metal hosts, and an IPv4 address allocation for the site.

## Dependencies

- The NICo-backed BareMetalInstance workflow defined in OSAC-7195.
- OSAC’s existing VirtualNetwork, Subnet, SecurityGroup, network attachment, and tenant access controls.

---

## Provenance

Authored: revise @ prd 0.8.0 - 7efcedb, workspace @ d165396
Phases: draft, revise, revise, revise
