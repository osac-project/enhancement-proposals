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

OSAC-7195 covers provisioning an individual NICo-backed host with OSAC networking disabled. A tenant who requests a GB300 through that workflow cannot choose an OSAC subnet for it. Tenants need the existing OSAC networking experience when their bare-metal capacity comes from a NICo FNN site.

## In Scope

- On connected IPv4 FNN, a tenant can create a VirtualNetwork and Subnet through OSAC, see when the requested subnet is ready, and select it when requesting a BareMetalInstance.
- Onboarding creates a default VirtualNetwork, IPv4 Subnet, and SecurityGroup. Default networking becomes ready when those resources are ready. Onboarding creates neither a default ExternalIP nor a NATGateway and provides no outbound NAT.
- If a required SecurityGroup cannot be enforced, OSAC rejects the attachment and explains why.
- Validate guest reachability at the assigned address, cross-tenant isolation, subnet reuse after host release, recovery from interrupted requests, and cleanup of tenant-created networks on an FNN site.

## Out of Scope

- VM and cluster attachments.
- Multi-site networking, IPv6, ExternalIP, ExternalIPAttachment, and NATGateway.
- Flat mode, Ethernet Virtualizer mode, and DPF.

## User Stories

### Tenant User

- As a Tenant User, I want to attach a bare-metal host to my chosen OSAC subnet and see its assigned address so that I can reach it without knowing which provider serves the network.

## Assumptions

- The NICo site has FNN connectivity and an IPv4 block allocated in advance for OSAC tenant networks. Default and tenant-requested subnets must fit within their approved address ranges.

## Dependencies

- The NICo-backed BareMetalInstance workflow defined in OSAC-7195.
- OSAC’s existing tenant access controls, [unified networking API](../OSAC-1433-unified-networking/prd.md), and [bare-metal network attachment workflow](../OSAC-1437-bmaas-networking/prd.md).

---

## Provenance

Authored: revise @ prd 0.8.0 - 7efcedb, workspace @ d165396
Phases: draft, revise, revise, revise, revise
