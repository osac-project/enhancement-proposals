---
title: {slug}
authors:
  - {github username}
creation-date: {yyyy-mm-dd}
last-updated: {yyyy-mm-dd}
tracking-link:
  - {Jira URL}
prd: "prd.md"
see-also:
  - "/enhancements/{related-slug}"
---

# {Feature name}

> **Hard limit: 200 lines and about 2,000 words.** Target 150 lines. Tables
> count; Mermaid diagrams, code blocks and the YAML frontmatter do not. A
> design over the limit carries detail that belongs in implementation, or is
> two designs. The full checks live in the section guidance that ships with
> the design workflow.

{One paragraph, three to five sentences: what changes and the technical
approach. No user-outcome language.}

## High-Level Design

{Diagrams and text explaining the needed changes to existing components and
any new components. Main flows only: no error paths, no edge cases.}

### Definitions

- **{Term}**: {what it is, in one sentence}

### Guard Rails

{Important invariants and boundaries, one numbered sentence each. Atomic
writes, duplicate prevention, ordering, tenant isolation, and behavior on
crash, restart and restore are examples, not a checklist. If none apply:
"N/A: {reason}".}

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| {proto service or method, CRD, topic, route} | {added or changed} | {who may call or use it} |

{One row per affected interface, no padding. "N/A: {reason}" when the design
changes none.}

## Observability

{Metrics added, changed or removed. Events and logs only beyond the obvious.
"N/A: {reason}" when existing monitoring covers it.}

## Security

{Input validation, authorization changes, data exposure, tenant isolation.
"N/A: {reason}" when the existing model applies unchanged.}

## Scale

{Expected load, the first bottleneck, how it scales. "N/A: {reason}" when
the impact is bounded.}

## Upgrade and Compatibility

{Migration steps, version skew, backward compatibility. "N/A: {reason}" for
a new API with no prior version.}

## Deployment

{How it is installed and configured, and what is optional.}

## Implementation

- **New:** {components}
- **Changed:** {components, and changes to DB schemas, protos, CRDs and other
  internal interfaces}

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| {failure that changes behavior, loses data or needs an operator} | {behavior} | {recovery} | {user-visible result} |

{Only failures that matter to a user or an operator. Routine retries of a
standard controller need no row.}

### Gotchas

{Edge cases and non-obvious behavior an implementer or reviewer must not
miss. One bullet each.}

## Validation Strategy

{The scenarios that prove the Guard Rails hold, by test tier. The detailed
test plan is a separate file, `testplan.md`.}

## Alternatives

- **{Alternative}.** {Why not, in one sentence.}

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| {complexity or scope moved to a follow-up} | {OSAC-XXXX} | {why deferred} |

{When nothing is deferred: "None".}

## Open questions

{Each question is resolved into the design, or moved to Tech debt management,
before this document merges. This section is empty at merge time.}
