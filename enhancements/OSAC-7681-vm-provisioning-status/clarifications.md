# Clarification Log — OSAC-7681

## Status

- Rounds completed: 3
- Open gaps: 0
- Exit criteria met: Yes

## Round 1 — Provisioning progress and outcomes

### R1.Q1: Stepper labels and order

The Jira issue requires meaningful provisioning steps but does not name them. Should the PRD lock the ordered user-facing step labels now, or require meaningful milestones and leave exact labels to UX/design after confirming which progress is observable?

#### Answer

The PRD should require meaningful milestones. UX/design will decide the exact labels and order after confirming which progress is observable.

#### Impact

The PRD requires a stepper that shows meaningful, evidence-backed progress. It does not fix the milestone names or order; those are decided during design.

#### Decision (D1)

Use confirmed provisioning milestones in the stepper. Set their exact labels and order during UX/design.

---

### R1.Q2: Successful provisioning outcome

What should the stepper mean by successful provisioning? Jira says request acceptance is not enough and keeps allocation, readiness, and latest configuration application distinct.

#### Answer

Provisioning is complete when OSAC observes the platform-defined VM Ready outcome. This does not claim guest operating system or application readiness.

#### Impact

The PRD can define completion as observed VM readiness rather than request acceptance. Allocation, readiness, and latest configuration application remain distinct facts.

#### Decision (D2)

Show provisioning as complete after OSAC observes the platform-defined VM Ready outcome. Do not imply guest OS or application readiness.

---

### R1.Q3: Progress freshness

While a user keeps VM Details open, should progress update automatically, or only after the user reloads or revisits the page?

#### Answer

The update behavior is for UI design, not a PRD requirement.

#### Impact

The PRD will not require automatic refresh or set a refresh interval. UX/design will decide how progress stays current while VM Details is open.

#### Decision (D3)

Leave refresh behavior and timing to UX/design.

---

### R1.Q4: Result retention trigger

The latest result remains visible until “new VM work starts.” Which event should replace or clear the provisioning result?

#### Answer

A new provisioning attempt replaces the result.

#### Impact

Configuration and power-operation status do not replace the provisioning result. This answer did not define whether an automatic retry counts as a new provisioning attempt; Round 2 resolves that point.

#### Decision (D4)

A separate provisioning operation starts a new result. Automatic retries and their final result follow Decision D5.

---

## Round 2 — Retry result lifecycle

### R2.Q1: Result after retry success

After an automatic retry succeeds, should VM Details show only the final successful result, or keep the last failed attempt as a resolved note?

#### Answer

Show the latest result. After an automatic retry succeeds, show the successful result only, not the earlier failure as a resolved note.

#### Impact

The last failure remains visible while an automatic retry is scheduled or active. When the retry succeeds, the successful result replaces the failure. The PRD does not add a prior-failure history.

#### Decision (D5)

Automatic retries remain part of the current provisioning operation. Keep the last failure visible during retry; after retry success, show only the latest successful result. A separate provisioning operation starts a new result.

---

## Round 3 — Timing of provisioning progress

### R3.Q1: Step and retry timestamps

The Jira Definition of Done asks for when work started, when details last changed, and elapsed time for active work. Should the PRD require a timestamp for every step, identify when a retry moves from scheduled to running, or leave the timing detail open for design?

#### Answer

Track when each step starts. The UI may calculate elapsed time from that timestamp; UX/design decides whether and how to display it. For retries, show when the latest failure was observed; do not require a separate timestamp for the transition from scheduled to running.

#### Impact

The PRD specifies the user-visible timing facts without prescribing how the API or backend stores or supplies them. Design will determine how to provide the per-step start time and latest failure observation time. Whether elapsed time is displayed and how it is presented are left to UX/design; a distinct retry-start time is not required by the PRD.

#### Decision (D6)

The general “details last changed” timestamp from the original Jira Definition of Done is not required for this feature. The timing facts in scope are when each provisioning step began and, during a scheduled or active retry, when the latest failure was observed. The UI may calculate elapsed time from the step start; UX/design decides whether and how to display it. A separate timestamp for the retry's transition from scheduled to running is not required. Replace the shown failure time if a later attempt fails.

---

## Remaining Gaps

None for the PRD. UX/design must confirm observable progress milestones, decide refresh behavior, and determine how to provide the timing data.
