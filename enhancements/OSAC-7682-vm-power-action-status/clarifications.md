# Clarification Log — OSAC-7682

## Status

- Rounds completed: 1 (R1)
- Open gaps: 0
- Exit criteria met: Yes
- The supplied source PRD had stale R1/R2 citations, but no earlier clarification rounds or Q&A log were provided. This local log numbers the captured round R1 and does not reconstruct those stale references.
- Decision IDs D1–D3 are assigned in order within R1.

## Round 1 — Status visibility and result lifecycle

### R1.Q1: Showing progress for fast actions

The related Jira report saw a VM move from Running to Stopped without showing Stopping, but it could not tell whether the intermediate state was missing or too brief to observe. Should a fast action be allowed to show only its final state, or must each accepted action show an in-progress state at least once?

#### Answer

The latest state is enough. A fast action may show only its final state if it completes before an in-progress state can be shown.

#### Impact

The PRD does not promise that every transient in-progress state will be visible before completion. Status surfaces still report the latest state OSAC currently reports.

#### Decision (D1)

Do not require an in-progress status to be displayed at least once for every accepted action.

---

### R1.Q2: Clearing a previous power-action result

The PRD says the latest result remains until new VM work starts. What should count as new work that clears the previous power-action result?

#### Answer

A new accepted Start, Stop, or Restart clears the previous result. Other VM work, including configuration changes, does not clear it.

#### Impact

The PRD's retention rule now has a clear trigger: a later accepted power action replaces the previously visible result; other work on the VM does not.

#### Decision (D2)

Clear the previous power-action result when another Start, Stop, or Restart is accepted. Do not clear it for other VM work.

---

### R1.Q3: Accessibility of status and failure messages

The PRD adds status and failure messages to the UI but does not state an accessibility expectation. Should the PRD rely on the existing UI accessibility standard, or add an explicit requirement for these messages?

#### Answer

Use the existing UI accessibility standard. No feature-specific accessibility requirement is needed.

#### Impact

The new status and failure messages follow the existing UI accessibility baseline. The PRD adds no separate accessibility behavior for this feature.

#### Decision (D3)

Rely on the existing UI accessibility standard for power-action status and failure messages.

---

## Remaining Gaps

- No requirement gaps were identified in this clarification round. The detailed refresh cadence remains for design; the PRD does not require every transient state to be visible.
