# Clarification Log — OSAC-4333

## Status

- Rounds completed: 2
- Open gaps: 0 in this round
- Exit criteria met: Yes

## Round 1 — Interfaces and run outcomes

### R1.Q1 — VM UI and tenant-wide view

Which schedule workflows belong in the existing VM UI, and do tenant admins need a tenant-wide list?

#### Answer

Yes to both.

#### Impact

Include per-VM schedule management and tenant-wide discovery for tenant admins in the 0.7 UI.

#### Decision (D1)

Authorized tenants can list, create, edit, and delete schedules and view the latest run from the existing VM UI. Tenant admins also have a tenant-wide schedule list.

### R1.Q2 — CLI support

Does 0.7 need CLI support for managing schedules and viewing the latest run?

#### Answer

Yes.

#### Impact

Include CLI coverage in the requirements and acceptance criteria.

#### Decision (D2)

The 0.7 CLI supports schedule management and viewing the latest run.

### R1.Q3 — Daylight-saving transitions

How should OSAC handle cron times that do not occur when clocks move forward or occur twice when clocks move back?

#### Answer

The user asked whether skipped minutes still occur when the clock shifts by an hour. A forward shift omits every local minute in the skipped interval. The user accepted the proposed behavior for both transitions.

#### Impact

Include an acceptance scenario for each transition.

#### Decision (D3)

If a scheduled local time is skipped when clocks move forward, record MISSED with a daylight-saving reason. If the local time repeats when clocks move back, run once at the first occurrence.

### R1.Q4 — Successful power operation

When does a scheduled VM Start or Stop report success?

#### Answer

When the VM reaches the requested state.

#### Impact

Acceptance criteria must verify the resulting VM power state.

#### Decision (D4)

A scheduled Start or Stop reports SUCCESS only once the VM reaches the requested power state.

## Round 2 — Schedule ownership

### R2.Q1 — Execution authority

Should 0.7 use tenant-owned schedules with an explicitly authorized service identity?

#### Answer

Tenant owned.

#### Impact

Schedules can continue when the creator leaves the tenant. Run-time authorization follows the delegated identity.

#### Decision (D5)

The tenant owns the schedule. OSAC runs on the tenant's behalf using a service identity explicitly authorized for the action and target. Only authorized users can configure the delegation. OSAC audits creators and editors. Conflicting runs report MISSED before permission checks. For a non-conflicting run, Fulfillment checks the service identity's current permission before accepting the action. Removing the creator's tenant access alone does not stop a run. Revoked permission or a deleted target prevents an otherwise eligible action and records why.
