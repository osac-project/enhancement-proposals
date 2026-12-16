# Implementation handoff — External IP DNS names

**Feature** [OSAC-6156](https://redhat.atlassian.net/browse/OSAC-6156) · **UX task** [OSAC-8572](https://redhat.atlassian.net/browse/OSAC-8572) · **UI design task** [OSAC-8573](https://redhat.atlassian.net/browse/OSAC-8573)

- **Status:** Researcher approved the original handoff on 2026-12-02. Revised for UX review on 2026-12-16.
- **Last revised:** 2026-12-16
- **Context and discovery revisions:** 1, enriched and approved
- **Prototype iteration:** 3
- **Evaluation:** Three December 2 cycles and a December 10 focused Standard review of the revised interactions. The researcher confirmed the findings. Both approved provider fixes passed a targeted Chromium recheck.
- **Design system:** PatternFly 6 in the OSAC console

## Summary

A tenant can find an External IP's DNS name from the reservation, even before attaching it to a workload. The display shows where the IPv4 is attached and what OSAC has observed about publishing its name. Tenant Admins read the assigned suffix, Cloud Provider Admins can assign the same registered domain to multiple tenants, and Cloud Infrastructure Admins can trace a former name after the allocation leaves inventory. Follow the detached `payments` reservation through the [role walkthroughs](#interaction-specs).

The December 2 walkthroughs record the original evaluated prototype. That prototype used a separate withdrawal work ID. The current design stores each publication attempt on its reservation and retains that history after release. The December 10 walkthrough retains the earlier cleanup and domain-move research. The current figures incorporate the December 16 UX review. [Merged technical design](https://github.com/osac-project/enhancement-proposals/blob/994039f20724ad7f39aae42c4be2b84cd6150088/enhancements/OSAC-6156-externalip-dns-networking/design.md#api-extensions)

## Component Mapping

| # | Surface | PatternFly 6 and console components | Content and action |
| --- | --- | --- | --- |
| 1 | Networking → External IPs | Existing `ExternalIpListPage`, `ExternalIpsTable`, `ExternalIpCard`, project, state and search filters | Keep address, pool, project and attachment. Show the allocation's FQDN and DNS publication state in table and card. The reservation name links to its details by allocation ID. Use the console list toolbar, view switcher, actions menu and permission-aware create action. Render the full FQDN as selectable text in the row and card. Keep one-click copy in resource details. |
| 2 | Allocation details and attached workload entry | ResourceDetailsPage, ResourceDetailHeader, Card, DescriptionList, ExternalIpStatusLabel | Use two cards with vertical description lists. **Allocation details** groups IPv4, status, project, origin, attachment and ID. **External IP DNS** groups the full name, publication state and reason. A workload entry leads to the same allocation. Keep VM internal DNS separately labeled. |
| 3 | Publication evidence and copy | Text status, inline Alert, Button, live status message | Show the observed reason and applicable recovery action. Copy the name when usable as a name to check. A conflict labels the candidate **Proposed DNS name**. Keep the standard IPv4 copy icon beside the address in details across DNS states. |
| 4 | Release | Existing eligibility gate, allocation actions menu and shared release confirmation modal | Identify the selected reservation and explain what happens to its IP and owned DNS publication. Acknowledge an accepted request. Report completion only after the service confirms release of that ID. |
| 5 | Tenant DNS settings | Card and DescriptionList | Show **External IP DNS naming** and **External IP DNS suffix** together. Keep **Identity domains / Login domain** in its own group. |
| 6 | Provider settings editor | Form, Switch, Select, helper text, warning Alert, Save and Cancel | Choose a registered domain and set enablement. Explain that the chosen domain publishes all eligible names and IPv4s, including privately routed addresses. Show the saved and proposed suffixes before Save. If two registrations share a suffix, identify each by its provider-visible registration ID. |
| 7 | Infrastructure cleanup lookup | Required infrastructure UI, CLI and privileged API (G6) | Search or filter scoped, persisted work after release. Show former FQDN, zone, allocation identity and outcome. Open the reservation and select the matching destination in its history. |
| 8 | Historical attempt | Infrastructure-authorized history for an allocation | Show tenant, original allocation ID, former FQDN and zone, desired state, outcome, observation time, safe reason and revision when supplied. |
| 9 | Manual reservation → General → Name | Existing name field, persistent helper text and inline warning | Keep the naming guidance visible. When managed DNS is enabled for this tenant, explain why the typed name would yield an IP-only reservation (H-01). |

## State Matrix

| DNS evidence | Tenant sees | What the user can conclude or do |
| --- | --- | --- |
| Local withdrawal completed and the allocation reports Disabled | **Disabled**, with no allocation FQDN or name-copy action | The allocated IPv4 remains visible. The tenant’s assigned suffix remains readable in settings. Saving disablement can precede the hub acknowledgement. |
| Awaiting submission | **Pending** and the assigned FQDN if returned | The name is awaiting submission. The address and attachment remain independently visible. |
| Source submitted | **Publication requested** | OSAC submitted the source. Check resolution from the intended network. This label can persist through a provider-only failure or a successful external lookup. |
| OSAC reports `NameConflict` | **DNS name conflict** and the proposed FQDN | A known owner or a retiring writer protects this DNS name. The allocation keeps its IPv4 while OSAC retries. |
| Naming enabled and `DNS_REQUESTED=False/InvalidDNSLabel` | **Failed**. “This reservation’s stored name can’t be used for DNS.” | The IPv4 remains copyable in details. Omit the FQDN and name-copy action. |
| `DNSLabelTooLong` | **DNS name too long**. “Managed DNS supports ExternalIP names up to 48 characters.” | Show the original reservation name. The IPv4 remains copyable in details. Omit the FQDN and name-copy action. |
| `ReservedDNSPrefix` | **Reserved DNS prefix**. Identify the prefix returned for the ExternalIP name. | Keep the allocation, attachment and IPv4 visible. The IPv4 remains copyable in details. Omit the FQDN. |
| OSAC reports a submission failure | **Failed**, the tenant-safe reason and the assigned name when present | Distinguish a local write failure (`ServiceError`) from a backend preventing submission (`BackendUnavailable`). The allocation retains its IPv4 during recovery. |
| Optional DNS data missing or unrecognized | An unavailable value for the missing evidence | Keep the address and known values visible. Draw no conclusion about enablement, submission or resolution. |

| Surface | Empty or partial | Loading or failure | Populated and responsive |
| --- | --- | --- | --- |
| Inventory and details | Distinguish an empty inventory from a search with no matches. An absent attachment reads **Detached** in details. | Keep DNS field availability independent of the IP result. On direct visits, show the shared loading, failure/retry or missing-resource state for that allocation ID. | Full names wrap or remain accessible in narrow views. Table and card expose the same DNS facts. |
| Settings | **No domain assigned** requires a successful read with an absent assignment. A disabled tenant can still show its suffix. | Distinguish loading, read failure and denied access. Keep failed edits available to correct or retry. | Persisted settings drive the read view. Stack fields and keep the proposed and current suffix visible on narrow screens. |
| Operations | Distinguish zero matching work from a failed query. Show absent observations as unavailable. | Preserve the query on retry. Handle denied access within the infrastructure scope. | Keep reservation ID, outcome and former name accessible at narrow widths. Details expose the full evidence. |

## Interaction Specs

1. **Find a name.** Open Networking → External IPs. Search for the reservation, read or select the FQDN beside its DNS status. Open details for the publication reason. Details offer copy beside an assigned FQDN and the IPv4 address. The independent reservation `payments` keeps its name when detached or attached to VM `build-07`. Automatic VM and standalone bare-metal allocations use their exact ExternalIP resource name, including the full workload UUID. Display the name fulfillment returns for all three paths.
2. **Release a reservation.** For an eligible, detached independent reservation, choose **Release reservation** from its actions menu. The modal identifies the name, project, IPv4 and allocation ID. Cancel returns focus to the originating actions control. Confirm acts on the ID shown in the dialog. Before confirmation, explain the risk of address reuse for any current or former owned DNS name (H-09). On acceptance, close the dialog, return to inventory and announce **Release requested**. A reservation undergoing deprovisioning can still appear there. Infrastructure verifies DNS cleanup separately. A never-published contested name creates no withdrawal.
3. **Read or change the suffix.** From **Networking → External IPs**, the Tenant Admin opens the proposed page-level **External IP DNS settings** link even when there are zero allocations. From **Administration → Tenants → select a tenant**, the Cloud Provider Admin opens **External IP DNS**, chooses a registered domain, and reviews the effects. Enabling requires a domain. Disable naming before changing the domain or clearing the assignment without a replacement. If local withdrawal blocks a save, keep the saved assignment and the draft visible. Explain why the last save failed and offer **Retry save** with the same draft. Once the change succeeds the provider can re-enable naming. Old-zone DNS cleanup can continue. Disabling preserves the assignment, addresses and attachments and triggers withdrawal of owned records. Cancel discards the draft. Save sends changed writable settings, then shows the persisted result.
4. **Trace a withdrawal (infrastructure).** In the infrastructure UI, CLI or authorized API, locate an outstanding attempt by tenant, zone and former FQDN, open its live or archived reservation by ID, then select the destination and publication revision. Inspect the saved source, outcome, last observation and reason. Distinguish failed local deletion, local removal awaiting authoritative verification, verified removal and verified handoff to a legitimate successor. Cached answers may persist after removal.

**Keyboard and focus.** Use named, native button and link behaviors. Tab reaches filters, reservation names, copy actions and confirmation controls. Enter activates a link, Enter or Space activates a button, and the domain select uses its standard arrow-key behavior. Opening allocation details moves focus to the heading. Browser Back returns to the originating list or workload. From inventory, restore its URL filters and focus the allocation link when still present. The details breadcrumb also offers a path to inventory for a direct visit. Visible focus and a readable outcome must survive loading, validation and clipboard errors. Verify post-release keyboard continuation in the integrated console as an open evaluation item.

## Prototype screenshots

The figures use simulated service responses in Chromium. The allocation and tenant pages are proposals for OSAC-8573.

### Figure 1 · Find the detached reservation

The full assigned FQDN is selectable in the inventory. Select the reservation name to inspect it. **Publication requested** records OSAC’s submission.

![External IPs inventory with the detached payments reservation, its assigned FQDN and publication status.](assets/01-detached-reservation.png)

### Figure 2 · Inspect a DNS name conflict

The IPv4 remains usable. The DNS card explains why OSAC is retrying and labels the proposed name.

![Payments allocation details and External IP DNS in separate cards with vertical fields. The IPv4 has a copy action and the proposed name appears as text.](assets/02-name-conflict.png)

### Figure 3 · Find the assigned suffix before the first reservation

From **Networking → External IPs**, the Tenant Admin can open **External IP DNS settings** even with an empty inventory. The proposed read-only view shows the assigned suffix while naming is disabled. The login domain has a separate purpose.

![Empty External IPs inventory showing the page-level External IP DNS settings link.](assets/03a-empty-inventory.png)

![Northstar’s read-only DNS settings show naming disabled, the assigned suffix and resolver guidance beside a separate login-domain card.](assets/03-tenant-dns-suffix.png)

### Figure 4 · Recover from a blocked domain change

From **Administration → Tenants → Northstar**, open **Edit assigned domain** on the DNS card after saving naming as disabled. In this example the service rejected the proposed domain because local withdrawal was pending. The current assignment remains visible. **Retry save** resubmits the proposed domain. **Cancel** discards the edit.

![Northstar tenant details with DNS naming disabled and access.example.net assigned. The editor retains services.example.org and explains why the domain change was not saved.](assets/04-domain-change.png)

### Figure 5 · Confirm release

Cancel keeps the reservation. After release the tenant can request another reservation. The previous IPv4 and DNS name are not guaranteed.

![Release payments dialog identifies the reservation, warns about cached DNS answers reaching the new holder, and offers Confirm release and Cancel.](assets/05-release-confirmation.png)

### Figure 6 · Read publication evidence

The four captures show **Pending**, **Disabled**, a submission failure and an unavailable backend. A returned FQDN stays visible when submission fails.

![Four DNS cards. Pending has an assigned name, Disabled has no name, and the two failures explain why OSAC could not submit the assigned name.](assets/06-publication-states.png)

### Figure 7 · Recognize an ineligible name or missing evidence

Read left to right, then down. The first three cards explain a stored name that is invalid for DNS, a name over the 48-character limit, and a name starting with the reserved prefix `a-`. The fourth shows missing evidence. H-01 covers warnings during creation.

![Four DNS cards for InvalidDNSLabel, DNSLabelTooLong, ReservedDNSPrefix and unavailable evidence. Each omits the FQDN.](assets/07-label-evidence.png)

## Data Annotations

Numbers refer to the component map. References G1–G6 identify dependencies in Feasibility and Phasing. Public contracts named there are proposals at the design revision reviewed during discovery.

| UI element | Source type and data | Dependency |
| --- | --- | --- |
| 1 · Inventory | **API** supplies tenant-scoped allocation identity, address, project, pool, attachment and DNS facts. **User input** supplies search, status filter and view choice. | G1. Render the returned FQDN. Tenant aliases and client-side name construction are outside the design. |
| 2 · Details and workload entry | **API** supplies the same allocation and its relationship to the workload. The route identifies the allocation by ID. **Static** labels distinguish workload DNS, allocation DNS and attachment. | G1. **Allocated** and **In use** describe the IP. A lookup failure for attachment data cannot establish that it is detached. |
| 3 · Evidence and copy | **API** supplies DNS state, FQDN and safe reason. Use the typed reason to distinguish a protected name, an ineligible label and submission failure. **Computed** chooses the copy target from this evidence and the browser reports clipboard success. | G1, G2. Never infer name ownership from free text, IP status or a client DNS lookup. |
| 4 · Release | **User input** confirms the selected allocation. **API** checks eligibility and scope, performs release and retains authoritative publication history. The modal holds the chosen allocation ID until it closes. | G3. Use tenant-visible evidence for any specific name. If ownership history is unavailable, use a conditional warning about previously published names. The backend decides whether an owned name needs withdrawal. |
| 5 · Tenant settings | **Configuration** supplies enabled state and assigned suffix through an authorized **API** read. Login domains have their own source and purpose. | G4. Missing read access, a failed request, or a missing DNS binding cannot establish an absent suffix. |
| 6 · Provider editor | **API** supplies registered domains and persisted tenant settings. **User input** selects enablement and domain. **Computed** compares saved and proposed values and enables Save for a valid change. | G4. Submit changed writable leaves. Read back the assigned suffix from the service. |
| 7 · Operations | **User input** supplies lookup or filters. **API** returns scoped, paginated work with persisted identities, former destinations and outcomes. | G5, G6. H-04 and G6 define complete lookup and partial-failure behavior for the infrastructure consumer. |
| 8 · Operation details | **API** supplies the stored work, original allocation identity, desired state and actual evidence. **Static** labels explain observation and outcome. | G3, G5. A missing observation remains unknown. Keep persisted timestamps and identity through release and reuse. |
| 9 · Manual reservation name | **User input** supplies the name. The DNS naming rules supply the limit and prefixes. Tenant-scoped data determines whether to show the live warning. | G2. Until enablement is confirmed for the current tenant, show the static guidance alone. |

## Persona-Specific Views

| Role | Entry and action | Permission boundary |
| --- | --- | --- |
| Tenant User | Networking → External IPs or the attached workload. Read publication evidence, copy a value, and release an eligible detached reservation when authorized. | Tenant-scoped read and existing resource-action authorization. |
| Tenant Admin | Networking → External IPs → External IP DNS settings (proposed entry). Read the assigned suffix and naming state alongside a separately labeled identity-domain group. | Scoped settings read. The assigned domain is provider-managed. |
| Cloud Provider Admin | Administration → Tenants → select a tenant → External IP DNS. Choose a registered domain, enable, suspend or move naming. | Requires tenant settings write and access to allowed domain choices. Domain registration is a separate grant. |
| Cloud Infrastructure Admin | Read failed publications and pending or failed cleanup through the UI, CLI and API in 0.6. Enclave is the infrastructure UI identified by UX. Placement of a runtime cleanup view there is open. Find failed or outstanding work for a specific name and former zone. Infrastructure staff also administer publication domains with the appropriate grant. | Operations diagnostics and domain administration are independently authorized. Tenant data and reasons stay within the caller's scope. |

The prototype's role switch, scenarios and reset control are study tools. Production uses the signed-in user's grants and the console's existing navigation.

## Accessibility Requirements

Use semantic table headers, description terms, headings and visible text for statuses. Associate validation and reason text with their controls. Decorative icons can be hidden from assistive technologies when adjacent text communicates their meaning. Translate labels, guidance and feedback. Announce copy and save outcomes without moving the user away from their task. On clipboard denial, leave the full value selectable and explain how to copy it manually.

Verify keyboard access, focus order and visibility, name and role, and asynchronous feedback in the implemented console. WCAG 2.2 criteria 1.3.1, 1.4.1, 2.1.1, 2.4.3, 2.4.7, 4.1.2 and 4.1.3 give reviewers concrete checks. The feature PRD supplies no numbered NFRs, formal accessibility target, supported browser matrix, numeric console response time or DNS propagation SLA. The prototype evidence covers desktop and narrow-screen Chromium. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Acceptance Criteria

These identifiers are local to the handoff. H-01 through H-04 correspond to the four prototype journeys.

### H-01 · Inspect a detached reservation

On the **General** step of a manual External IP reservation, keep this guidance beside **Name** throughout editing: “For managed DNS, use up to 48 characters. Avoid names starting with `a-`, `aaaa-`, `cname-`, `ns-` or `external-dns-`.” When naming is disabled, loading, unavailable or unknown for the current tenant, show only that guidance.

When naming is confirmed enabled, update the inline warning as the tenant types. For an otherwise valid name longer than 48 characters, explain the limit. For a name within the limit that starts with any listed prefix, identify the matching prefix. Keep focus in **Name**, associate the feedback with the field, and announce changes to the warning. A DNS warning leaves **Next** and the final **Create external IP** action available for an otherwise valid reservation, with no checkbox or extra confirmation. This interaction applies only to manual reservations.

| With naming enabled | Feedback beside Name |
| --- | --- |
| Enter `a-web` | “Names starting with a- cannot receive a managed DNS name. You can still reserve and use the IP address.” Continuing with this name allows an IP-only reservation. |
| Change `a-web` to `web` | The warning clears immediately. The static guidance stays visible. |
| Enter a 49th character in an otherwise eligible name | “Managed DNS supports names up to 48 characters. You can still reserve and use the IP address.” Removing that character clears the warning. |

**Given** a tenant has a detached reservation with an assigned name, **when** the user finds it in table or card view and opens it, **then** the full FQDN, DNS publication, IPv4, allocation state and detached attachment can be distinguished and the details heading receives focus.

**Given** an allocation reports `InvalidDNSLabel`, `DNSLabelTooLong` or `ReservedDNSPrefix`, **when** the tenant opens it, **then** show the specific reason, full resource name, attachment state and copyable IPv4. Omit the DNS name and its copy action. A valid 49-character reservation explains the 48-character limit, while a reservation named `a-web` identifies the reserved prefix.

**Trace** · Journey 1, D1–D3, IC-3/7

### H-02 · Read settings before the first allocation

**Given** a tenant has zero allocations, an assigned suffix and disabled naming, **when** the Tenant Admin opens **External IP DNS settings** from the External IPs page header, **then** the actual assigned suffix and Disabled are visible in the DNS group. Login domains are separately labeled. Beside the suffix, explain that the provider determines which networks can resolve these names and that application access also requires connectivity. Direct the reader to the provider’s tenant onboarding instructions for resolver or VPN requirements. Where the site already provides a tenant-visible documentation link, show it beside the suffix. The view is read-only.

**Trace** · Journey 2, D1/D4, IC-2

### H-03 · Review a domain move

**Given** naming is enabled, **when** the Cloud Provider Admin moves the tenant, **then** first save disablement with the H-12 interruption warning. After matching hub withdrawal and claim release, save the new assignment and then re-enable naming. On the tenant details card, **Edit DNS naming** changes enablement. **Edit assigned domain** changes only the assignment. Show the current domain in the read view and the proposed domain in the editor. Cancel discards the draft. If local withdrawal blocks a save, display the tenant-safe service reason inline beside the editor actions. Identify the failed field with **Domain change was not saved** and offer **Retry save**. A rejected save leaves no queued move. For an accepted update, show requested values in a field-level status popover only when authorized service evidence identifies the ongoing work and its target. Figure 4 uses an illustrative service message. Keep the saved assignment and draft visible. Retry resubmits the same draft and displays the latest result. Only an authorized, current observation can support a live readiness indicator. A former-writer block (`InfrastructureActionRequired`) directs the provider to infrastructure staff and omits writer details. After a successful disjoint move, show the saved assignment without an ongoing action warning, even while former-zone DNS verification continues. Before Save, explain that a public zone can disclose privately routed IPv4s. When the saved and proposed registrations have the same suffix, display both provider-visible registration IDs before Save and after a rejection and identify the infrastructure contact when no domain is assignable.

**Clear without a replacement.** With naming saved as disabled, the provider can select **Clear assignment** even when no replacement domain is available. Cancel preserves the saved suffix. If the required local withdrawal acknowledgement is outstanding, keep the saved suffix visible alongside the draft clear action and offer **Retry save**. After a successful clear, read back the saved settings. Provider and Tenant Admin then see **No domain assigned** and naming remains disabled. Historical cleanup stays available to authorized infrastructure staff.

**Trace** · Journey 3, D4, IC-1/2, EVL-3, EVL-16, EVL-17

### H-04 · Find the original withdrawal

In 0.6, authorized infrastructure staff must be able to find failed publications and see the tenant, zone and FQDN of each pending or failed cleanup in the UI, CLI and API, including former zones and released allocations.

**Given** an owned publication was withdrawn and the IP was released or reused, **when** an infrastructure admin finds its tenant, former zone and FQDN in paginated outstanding attempts, **then** opening the reservation ID and selecting that destination and publication revision shows its saved source, outcome and last observation. Exact-ID lookup also retrieves the archived reservation and its recorded history after the attempt leaves the outstanding list.

A match on a later page must be discoverable under the same query. While more results are available, indicate that the search is incomplete or offer a way to continue. If a later fetch fails, retain the query and any matches already shown, indicate incomplete results, and offer retry. Show **No matching outstanding attempts** only after a successful search covers the full applicable result set.

**Trace** · Journey 4, D4, IC-4/5, EVL-10

### H-05 · Follow the allocation’s name

**Given** a tenant reserves `payments` and creates a VM or standalone bare-metal instance named `payments` with automatic access in the same project, **when** the tenant inspects either allocation or its attached workload, **then** the complete FQDN returned by the API is selectable and copyable. The manual label is `payments` and the automatic label is its exact 45-character ExternalIP name. Detaching or reattaching the manual reservation preserves its name. On automatic external access, explain that recreating the instance gives it a new ExternalIP DNS name. Use an independent reservation to keep the same name across workload replacements.

In the External IPs table and cards, show the full FQDN as selectable text, with wrapping for long names. The reservation link opens its details. There, the icon-only DNS copy button has the tooltip **Copy DNS name** and an accessible name identifying the allocation and project. Enter or Space copies the full API value and keeps focus on the button.

In details, on a successful clipboard write, briefly replace the icon with a checkmark and announce **DNS name copied**. On denial, show local guidance and make the full value available for manual selection. In resource details, use the same icon-only button beside each available value: the allocated IPv4 in every DNS state and the assigned FQDN when present. Give the IPv4 control the tooltip **Copy IP address** and an accessible name such as **Copy IP address for payments in finance**. Announce **IP address copied** on success. The inventory Address column and card field display the IPv4 as text throughout. Omit the DNS copy action when no FQDN is assigned. H-07 covers a proposed name in conflict.

**Trace** · D1–D3, IC-3

### H-06 · Interpret the publication evidence

**Given** Fulfillment returns known or missing DNS evidence, **when** the tenant reads the allocation, **then** apply the evidence matrix, preserve the IPv4, and show a tenant-safe reason where available. Source submission remains Publication requested through an independent lookup or a provider-only failure.

**Trace** · D5/D6, IC-3/6/7

### H-07 · Use the IP after a claim conflict

**Given** OSAC reports a protected-name conflict, **when** the tenant views the allocation, **then** the row, card and details label the candidate **Proposed DNS name** and show **DNS name conflict**. The proposed FQDN has no copy action. Details explain the tenant-visible reason and expected retry, for example “The previous publisher still protects this name. OSAC will retry automatically.” The IPv4 keeps its usual copy icon in details (H-05). An outsider’s DNS answer alone cannot establish this status.

**Trace** · D2/D5, EVL-2

### H-08 · Understand a submission failure

**Given** OSAC observes a submission failure on an attached allocation, **when** the tenant opens details, **then** the submission reason, IPv4 and attachment are visible. The user can distinguish this failure from a competing claim and use the address.

**Trace** · D5, IC-3/7

### H-09 · Confirm, cancel or retry release of the selected reservation

**Given** an eligible reservation, **when** the tenant opens its release dialog from the list, card or routed details, **then** the dialog identifies the target by name, project, IPv4 and allocation ID. Focus stays in the dialog and background filters are unavailable. Cancel closes the dialog, sends no release and returns focus to the originating actions control. The confirmation explains that the tenant can request another reservation after release, with no guarantee of the previous IPv4 or DNS name. Confirm sends one request for that ID. Disable confirmation and dismissal while it is pending. On failure, keep the dialog open with the service error and allow a deliberate retry of the same ID. When Fulfillment accepts the request, close the dialog, return to inventory and announce **Release requested**. Refresh the allocation data. Keep a still-visible reservation in the results when it matches the active filters. Disable **Release reservation** for that ID as soon as Fulfillment accepts the request.

On reload or a fresh visit, keep **Release reservation** disabled until a fresh tenant-authorized read establishes eligibility for that allocation ID. If the read fails, keep the action disabled. A populated `metadata.deletion_timestamp` (`metadata.deletionTimestamp` in the UI binding) means Fulfillment has accepted deletion. Keep the action disabled for the outstanding release. Display the lifecycle state supplied by the service. Fulfillment normally sets **Deleting** in the transaction that accepts release. If a read carries a deletion timestamp alongside **Allocated**, keep that status visible and Release disabled. [Public deletion timestamp](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/proto/public/osac/public/v1/metadata_type.proto#L29-L30) · [Fulfillment acceptance check](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/fulfillment-service/internal/servers/networking_lifecycle_guards.go#L184-L188) · [ExternalIP delete transaction](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/fulfillment-service/internal/servers/external_ip_lifecycle.go#L795-L807)

Use **Reservation released** only if the console observes authoritative completion for that allocation ID. A successful Delete response alone, a row disappearing from the filtered or paginated list, or a failed read is insufficient. If the tenant API provides no reliable completion signal, the request acknowledgement is the final notification. [Public ExternalIP lifecycle](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/proto/public/osac/public/v1/external_ip_type.proto#L125-L131)

Before **Confirm release**, warn about current or earlier owned names. “If this IP is reassigned, clients using its former DNS name may reach the new holder while DNS cleanup is pending or while a cached answer is still valid.” A resolver can obtain the retired address up to authoritative cleanup and use that answer for its remaining TTL. Give no fixed countdown. For a conflict, apply the warning to any earlier owned name and avoid implying that release withdraws the contested name. If ownership history is unavailable to the tenant, phrase the risk conditionally. Only the infrastructure history can report verified DNS cleanup for a specific attempt (H-13). [Lifecycle decision D4](https://github.com/osac-project/enhancement-proposals/blob/994039f20724ad7f39aae42c4be2b84cd6150088/enhancements/OSAC-6156-externalip-dns-networking/clarifications.md#L85-L89)

**Trace** · D4, EVL-1

### H-10 · Release a name the allocation never owned

**Given** an allocation never committed a claim and publication attempt for a name, **when** it is released, **then** it creates no withdrawal for that name and any other owner keeps its claim. A committed attempt can require cleanup even before the first hub observation. Determine ownership from saved intent and history, independently of a pending or failed status.

**Trace** · D2/D4, IC-4, EVL-10

### H-11 · Preserve earlier owned work

**Given** a domain move left withdrawal work for the old owned FQDN, and the new FQDN is contested, **when** the tenant releases the allocation and an admin inspects both names, **then** the archived allocation still identifies the original source, old zone and its evidence. No withdrawal is created for the contested new FQDN.

**Trace** · D2/D4, IC-4/5, EVL-10

### H-12 · Suspend and resume naming

**Given** a provider controls the selected tenant, **when** the provider enables, disables or re-enables naming, **then** save requires a valid change and a domain for enablement. When turning naming off, show the consequences beside the setting before Save. “Turning off ExternalIP DNS withdraws this tenant’s managed names. Clients that use those names may lose access as DNS records are removed and cached answers expire. IP addresses and attachments stay in place.” Cancel leaves the saved setting and publication in place. Allow disable during a publisher outage or when the registration has closed or lost qualification. Show the saved disabled setting while withdrawal waits for the hub. Disable preserves the suffix, addresses and attachments. Removing the assignment requires a separate provider action (H-03). Re-enabling under the same suffix considers all currently eligible allocations again. An eligible surviving reservation regains its former FQDN when available. An allocation blocked by a protected name shows the proposed FQDN and `NameConflict`, keeps its IPv4 and can use it.

**Trace** · D1/D2/D4, IC-2/3/4

### H-13 · Interpret withdrawal evidence

**Given** an infrastructure admin selects a historical publication attempt, **when** inspecting its outcome, **then** distinguish a failed local deletion, confirmed local removal awaiting DNS verification, and an authoritative check recorded for that attempt. For a verified check, identify whether the former records were removed or the legitimate successor’s address and ownership were verified. Shared publisher health cannot establish either outcome.

**Trace** · D4/D6, IC-5

### H-14 · Enforce access at the service

**Given** a user lacks a cross-tenant read, settings write or operations grant, **when** a protected view or action is requested directly, **then** the service enforces scope. The console handles denial without exposing another tenant's data, privileged actions or raw provider diagnostics.

**Trace** · IC-1/2/5/7, discovery NFRs

## Feasibility and Phasing

The reviewed frontend has the allocation list, card, IP status and attached-VM section. Its pinned bindings lack the proposed DNS resources. The service owns naming, claims and persisted work. The operator reports submission of its source, and the DNS publisher reconciles that source at the configured authority. The frontend reads the public contract. [Frontend baseline](https://github.com/osac-project/osac/tree/26d4c2b9cc05c77bcb7c9c7ce3df9ed6cd3886a6/osac-ui) · [Current API design](https://github.com/osac-project/enhancement-proposals/pull/578)

| Dependency | Support at the reviewed design | Consumer and follow-up |
| --- | --- | --- |
| G1 · Allocation DNS and entry points | Supported by proposed ExternalIPs Get/List (IC-3) and UI mapping (IC-7). List/create routes existed in the reviewed frontend. | Map its optional DNS name, state and reason once the approved bindings arrive. Add the proposed `/networking/external-ips/:id` route. Link to it from inventory and the attached workload. Read the authorized allocation by ID so a reload or shared URL opens the same resource. Follow the console’s resource details and shareable list filter patterns. [UI architecture](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/osac-ui/UI-ARCHITECTURE.md#from-route-to-page) |
| G2 · Conflict and label reasons | `DNS_REQUESTED` distinguishes `NameConflict`, `DNSLabelTooLong`, `ReservedDNSPrefix`, `InvalidDNSLabel` and a local submission error. | Map the supplied reason separately from publication state and retain a generic fallback for unknown reasons. For pre-create guidance, identify a shared source for the backend limit and prefixes and a read authorized for a Tenant User that confirms current-tenant enablement. Flag a missing contract or permission in UI design. The [Fulfillment helper in PR #3138](https://github.com/osac-project/osac/pull/3138/files) evaluates names internally. That PR exposes no client interface for the rules. |
| G3 · Owned withdrawal | Supported by persisted ownership, original publication revision and destination (IC-4/5). | Reuse release authorization and public outcomes. Service reconciliation must preserve prior work against its original ID, revision and zone. Releasing an allocation must never act on a different owner's record. |
| G4 · Settings and domains | Uses the DNS fields on Tenant (IC-2) and DNSPublicationDomains (IC-1). | Bind the enablement setting, registered domain ID and returned suffix. To clear, mask the unset `spec.dns.external_ip.dns_publication_domain_id` leaf. Sending only disabled preserves the assignment. Map registration, listing, inspection and deletion separately. Surface rejection when a domain is still referenced, including by outstanding cleanup. |
| G5 · Operations and evidence | Uses infrastructure-authorized ExternalIPs List/Get with allocation history and archive access (IC-5). Confirmation depends on evidence for the specific name. | Infrastructure clients use reservation-ID lookup, authorized history, last observed reason and time. Retain unverified history for infrastructure staff. A completed domain move shows the saved assignment to the provider admin. Map investigation of failed submissions alongside withdrawals. |
| G6 · Former allocation ID lookup | The privileged outstanding-attempt list covers live and archived work. Lookup by ID also retrieves archived history. | Follow H-04 across pages and partial failures. The infrastructure UI and CLI need these reads. [Diagnostics API](https://redhat.atlassian.net/browse/OSAC-9134) · [CLI investigation](https://redhat.atlassian.net/browse/OSAC-9150) |

The December 10 mock exercises the provider and infrastructure outcomes described below. Live authorization, hub acknowledgements and authoritative DNS verification require integration and qualification evidence.

**0.6 scope.** The console covers tenant and provider journeys. Infrastructure staff must be able to investigate failed publications and outstanding cleanup in a browser as well as through the CLI and API. Backend and domain management remain feature requirements. Batzion identified Enclave as the infrastructure admin’s UI. Its tracked DNS plugin work covers installation settings. Runtime cleanup placement needs agreement with the Enclave and design owners. IC-7 and OSAC-8573 still refer to provider cleanup views. Confirm the runtime entry point and delivery owner before treating the UI handoff as complete. [Approved visibility decision](https://github.com/osac-project/enhancement-proposals/blob/994039f20724ad7f39aae42c4be2b84cd6150088/enhancements/OSAC-6156-externalip-dns-networking/clarifications.md#L97-L109) · [UX review](https://github.com/osac-project/enhancement-proposals/pull/582#discussion_r4953958114) · [Enclave plugin scope](https://redhat.atlassian.net/browse/OSAC-9129) · [UI design task](https://redhat.atlassian.net/browse/OSAC-8573)

**Release qualification.** For independent reservations, automatic VM addresses and automatic standalone bare-metal addresses, QE checks the expected IPv4 A record and ownership TXT evidence at the authority, resolution from a client on the intended network, and cleanup of the owned name after withdrawal. Keep these observations in release evidence. A successful lookup leaves the runtime label at **Publication requested** under D5/D6.

## Open Questions

- Does the proposed tenant entry under **Networking → External IPs** match where Tenant Admins would look before allocating an IP? Compare it with **Overview** in the UX prototype. The current console already has External IPs. [Console navigation](https://github.com/osac-project/osac/blob/58b59fbe41e986a1a96daf9e5e6c267f0e64ac84/osac-ui/apps/app-frontend/src/shell/shellNav.ts#L118-L130) · [UX prototype overview](https://github.com/osac-project/osac-ux/blob/241bef22e41f5ffe13db1b52d885d74b288e9ad9/apps/app-frontend/src/pages/tenant-admin/TenantAdminOverviewPage.tsx)
- Can a provider identify which setting succeeded, which domain is still assigned and whether they need to retry? Check comprehension with the revised Figure 4. Confirm the infrastructure surface and ownership before specifying an Enclave screen.

## Deferred Findings

The researcher confirmed all eleven Minor ratings and deferred these refinements on 2026-12-02. The December 10 review carried EVL-9 forward and added EVL-18 for OSAC-8573 to make the former DNS name and outcome visible in narrow cleanup results. Carry EVL-18 to the owner of the required infrastructure view. The four earlier repairs, EVL-1, EVL-2, EVL-3 and EVL-10, are reflected in the acceptance criteria. [Walkthrough results](#walkthrough-results)

| Finding | Deferred refinement |
| --- | --- |
| EVL-4 | Add field labels to narrow-screen cleanup rows. |
| EVL-5 | Bring the selected evidence into view when opening details on mobile. |
| EVL-6 | Make the detached state explicit in the inventory where the prototype uses a dash. |
| EVL-7 | Include the reservation name in the release receipt. |
| EVL-8 | Give infrastructure staff more diagnostic detail for a failed withdrawal. |
| EVL-9 | Explain why the assigned suffix remains visible while naming is disabled. |
| EVL-11 | Originally deferred. H-05 now specifies feedback on the activated icon, including in conflict details. |
| EVL-12 | Improve where keyboard navigation resumes after a released row disappears. |
| EVL-13 | Originally deferred. H-05 now makes the IPv4 copyable in details during a submission failure. |
| EVL-14 | Mention former allocation ID in the cleanup search instructions if production supports it. |
| EVL-15 | Originally deferred. H-09 now includes earlier owned names in the approved release warning. |

## Research Context

- Discovery revision 1 used the UX task, feature decisions and reviewed console source. No participant research was available. The discovery brief supplies the user needs and the evidence for the role and data mapping. [UX task](https://redhat.atlassian.net/browse/OSAC-8572)
- The starting PRD merged in #572. The amended requirements, decisions D1–D6 and implementation contracts IC-1 through IC-7 are pinned to the revision used in discovery. Design PR #578 was open at ingest and has since merged. The December 10 review used the merged domain-move and reservation-history contracts. [Starting PRD](https://github.com/osac-project/enhancement-proposals/pull/572) · [Amended PRD](https://github.com/osac-project/enhancement-proposals/blob/4a1540ad6a9e3f0e4e67e27a080c34a6e9d20559/enhancements/OSAC-6156-externalip-dns/prd.md) · [Clarifications](https://github.com/osac-project/enhancement-proposals/blob/4a1540ad6a9e3f0e4e67e27a080c34a6e9d20559/enhancements/OSAC-6156-externalip-dns/clarifications.md) · [Design](https://github.com/osac-project/enhancement-proposals/blob/4a1540ad6a9e3f0e4e67e27a080c34a6e9d20559/enhancements/OSAC-6156-externalip-dns/design.md)
- Prototype iteration 3 and evaluation revision 3 used fixtures in the existing console. Three independent heuristic inspections and 47 fresh Chromium captures covered 1440 × 900 and 390 × 844. All four authorized repairs held. The evaluation found eleven Minor issues and zero Major or Critical issues. Live authorization, real DNS and assistive-technology conformance remain implementation and qualification work. [Deferred findings](#deferred-findings)

### Walkthrough results

| Scenario on the evaluated prototype | Observed outcome |
| --- | --- |
| Search while release confirmation is open | Filtering out the reservation closed its details. Clearing the filter required a fresh selection before release. |
| Copy the address after a conflict | The tenant saw that another allocation held the proposed name. Chromium read the displayed IPv4 back from the clipboard after **Copy IP address**. |
| Move the tenant to another domain | The provider saw the current and proposed suffixes before Save on desktop and mobile. The read-only tenant view reflected the saved value. |
| Release a reservation | An owned, submitted publication produced a searchable withdrawal. A fresh losing claim produced zero withdrawals for the released allocation. |
| Release after a domain move and a new conflict | The old FQDN kept the same withdrawal work ID and observation time across release. Searching for the newly contested FQDN returned zero matches. |

These results came from local fixtures. The four repairs correspond to EVL-1, EVL-2, EVL-3 and EVL-10. [Release qualification](#feasibility-and-phasing) describes the separate checks against the DNS authority and a client resolver.

### December 10 focused walkthrough

Chromium exercised the two revised tasks with controlled fixture responses at 1120 px and 390 px. These checks cover the interactions and visible results. The December 2 heuristic review and its eleven deferred findings retain their original scope.

| Task | Observed result |
| --- | --- |
| Provider changes the tenant domain | Cancel preserved enabled naming. Disable saved during simulated domain unavailability. While local withdrawal was outstanding, changing the assignment or re-enabling showed a retry reason. The saved suffix remained visible. Once the hub acknowledgement was simulated, a disjoint move succeeded and naming could be enabled again. Selecting the overlapping registration showed an infrastructure contact without writer details. |
| Infrastructure admin investigates a former name | Searching the former FQDN returned the archived reservation. Keyboard activation opened its history. Selecting the destination and revision distinguished failed local deletion, pending DNS verification, verified removal and verified successor ownership. The fixture contained no attempt for the contested new name. Exact-ID lookup retained the verified entry after it left the outstanding list. |

Three independent AI reviewers then inspected the revised interactions. The researcher endorsed one Major finding (EVL-16, retry feedback) and three Minor findings, EVL-17 (registration comparison), EVL-18 (mobile cleanup results), and the recurring EVL-9 (disabled tenant guidance). EVL-18 and EVL-9 are deferred to OSAC-8573.

After the two provider fixes, Chromium repeated the walkthrough at both widths. A blocked retry retained the selected destination. With the editor still open, the next retry after simulated local acknowledgement saved that same draft and cleared the warning. In the overlapping case, both saved and proposed registration IDs were visible before save and after rejection. The December 16 revision retains the retry action and identifies the field that failed to save.

A subsequent focused Chromium walkthrough exercised the approved release, clearing and pagination changes at 1120 px and 390 px:

- The tenant saw the stale-answer warning before confirmation. Cancel kept the reservation. The early fixture treated confirmation as immediate completion and displayed **Reservation released**. H-09 now covers asynchronous release. The known never-owned conflict fixture made no claim that the contested name would be withdrawn.
- With no replacement domain available, the provider canceled a clear, then retried a blocked clear after simulated local acknowledgement. The saved suffix persisted until success. The Tenant Admin then saw **No domain assigned** with naming disabled.
- An infrastructure search found the former name on page two. A simulated second-page failure preserved the query and any first-page matches. Retry recovered the match. A completed search with zero matches showed the empty state. Exact reservation-ID lookup retrieved archived history independently.

The tenant read view also showed the assigned suffix, login domain and resolver guidance while naming was disabled. These were mock browser checks without participant sessions, live access-control tests or DNS observations.


Chromium exercised the revised inventory and details at 1440 px (table) and 390 px (cards). Clipboard readback matched the full automatic FQDN and detached reservation FQDN. In conflict, the inventory showed the proposed name as text and the IPv4 copy icon stayed in details. Keyboard, tooltip, checkmark, status announcement and clipboard-denial checks ran in the mock. Two payments reservations in different projects exposed distinct accessible names and copied the correct values. The December 16 routed walkthrough below supersedes the inventory and details layout from that check.

### December 16 manual reservation walkthrough

A focused Chromium fixture at 1440 and 390 px exercised all five leading prefixes, the 48/49-character boundary, and correction with focus retained. With enablement disabled, loading, unknown or denied, only the guidance appeared. With naming enabled, `a-web` showed the warning and reached a simulated successful IP-only creation through the normal wizard steps. The fixture supplied the rules and enablement locally. Production data access remains open under G2. [Revised UX task](https://redhat.atlassian.net/browse/OSAC-8572) · [UI design task](https://redhat.atlassian.net/browse/OSAC-8573)

### December 16 routed details and release walkthrough

In a Chromium mock at 390, 1440 and 1680 px, copying the assigned FQDN kept the tenant in inventory. Opening the allocation from a filtered list focused its heading. Browser Back restored project, state and search and returned focus to the allocation link. An attached VM linked to its allocation by ID. Reloading the conflict URL retained the proposed name, reason and IPv4 copy action.

Cancel returned focus to the actions control and sent zero requests. Confirm targeted the ID in the dialog. Pending controls prevented repeat confirmation. A simulated rejection left the error visible, and an explicit retry in this first fixture simulated immediate release. Revisiting its URL showed the missing-resource state. These checks used fixture data and simulated release responses. The December 2 filter-during-confirmation result above documents the earlier inline prototype. [Console list baseline](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/osac-ui/libs/ui-components/src/components/ExternalIp/ExternalIpListPage.tsx#L125-L169) · [Release dialog](https://github.com/osac-project/osac/blob/43724163cf53f3948a53e871af94e9003b4084fc/osac-ui/libs/ui-components/src/components/ExternalIp/ExternalIpDeleteModal.tsx)

A follow-up Chromium walkthrough at the same three widths exercised asynchronous release. The mock accepted the retry while the reservation was still allocated. Inventory announced **Release requested** and the release action was disabled. On a later read the same ID showed **Deleting**, including after reload. Only a separate simulated completion for that ID produced **Reservation released**. The check establishes the UI behavior with fixture evidence. OSAC-8573 must verify any tenant-visible completion signal before using the completion wording.

At 390, 1440 and 1680 px, a fresh visit without local release history kept **Release reservation** disabled while the read was pending and after a simulated read failure. On reload, the fixture deliberately returned **Allocated** and a deletion timestamp for the accepted ID. The UI displayed **Allocated**, kept Release disabled and sent no further delete request. A same-named reservation with a different ID and no deletion timestamp remained eligible.

### December 16 UX expert review follow-up

A scripted Chromium walkthrough at 1440 and 390 px exercised the empty External IPs page, keyboard entry to read-only settings and a separate Overview entry in the prototype. The provider opened Northstar from Tenants, saved disablement, attempted a domain change, retried the rejected draft after simulated local acknowledgement and cleared the assignment. The checks also covered both details cards, the publication states in Figures 6–7 and cancellation from the release modal. These walkthroughs establish that the routes and controls work in the fixture. Discoverability and comprehension still require human review.

Earlier clipboard and cleanup walkthroughs describe the versions tested at the time. The current inventory uses selectable text. Figure 5 now shows release confirmation. The earlier infrastructure mock remains available as research evidence. [Earlier cleanup figure](https://github.com/osac-project/enhancement-proposals/blob/bb43c770d9a246696b3b9833b375c8b146f482cd/enhancements/OSAC-6156-externalip-dns-networking/assets/05-former-zone-withdrawal.png)

---

## Provenance

Authored: handoff @ ux-design 0.5.0 - 760cf64, workspace main @ 26d4c2b9c
Final: revise @ ux-design 0.5.0 - d3c21f0, workspace main @ 43724163c

> Context changed between handoff and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"ux-design","workflow_version":"0.5.0","ai_workflows":"d3c21f0","source_repo":"43724163c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":1,"main_ref":"main","phases":["handoff","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
