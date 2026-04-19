---
type: index
title: "Architecture"
created: 2026-04-19
updated: 2026-04-19
tags: [index, architecture]
status: evergreen
---

# Architecture

Architecture Decision Records (ADRs) and system-level documentation.

Navigation: [[../index|wiki index]] | [[../hot|hot]]

---

## ADRs

ADRs are short documents recording a significant technical decision. Use `/architecture-decision <title>` to scaffold a new one.

Numbered `adr-NNN-<slug>.md`, where NNN is a 3-digit sequential number.

| # | Title | Status | Date |
|---|---|---|---|
| <!-- ADR-001 | Example — chose Postgres for durable storage | accepted | 2026-04-19 --> |

---

## System-level docs

<Architecture overviews, design patterns, invariants that span multiple features.>

- (e.g.) [[data-model]]
- (e.g.) [[authentication]]
- (e.g.) [[event-dispatch]]

---

## Conventions

- An ADR records a decision, not a process. "We chose X" not "How to decide".
- ADRs are immutable once accepted. If the decision changes, write a new ADR that **supersedes** the old.
- Every ADR lists at least two alternatives considered.
- System docs are mutable; update them as the system evolves.
