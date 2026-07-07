---
name: followup-protocols
description: Cadence knowledge for after-visit follow-up reminders. Explains when and how to remind a patient about a new medication (adherence), a pending lab result, or an upcoming/completed procedure, which channel (email vs SMS) fits each, and when to invoke the compute_followups tool. Use this whenever the follow-up agent is turning a visit's orders into scheduled reminders. ILLUSTRATIVE ONLY — not clinical guidance.
---

# Follow-up Protocols

This skill carries the *declarative* knowledge the follow-up agent needs to make
sure no thread from a visit is ever dropped. The date math is deterministic and
done by the `compute_followups` tool; this skill explains **why** each reminder
exists, **when** it should reach the patient, and **which channel** to use.

> ⚠️ **Illustrative only.** These cadences are a teaching mock, not a validated
> care protocol. Never present the output as clinical instruction.

## When to use this skill

Load this skill after the extractor agents have written the visit's orders to
session state (`rx`, `labs`, `procs`) and you are about to schedule reminders.

## The workflow

1. Read the orders from state: `{rx}`, `{labs}`, `{procs}`.
2. Call the `compute_followups` tool with those orders. It returns a list of
   reminder objects, each with a `kind`, a `due_date`, an `is_due` flag, a
   `channel`, a `subject`, and a `body`.
3. For each reminder whose `is_due` is true, deliver it through the notification
   MCP: `send_email` for `channel == "email"`, `send_sms` for `channel == "sms"`.
   Reminders that are not yet due are scheduled, not sent now.
4. Every send is a mock written to the outbox — nothing reaches a real person.

## The cadence rules (what each kind means)

- **rx_adherence** — a *new* prescription gets an adherence check **7 days**
  after the visit ("how is the new medication going?"). Refills do **not** — a
  refill is a continuation, not a new start. Sent by **SMS** (quick, low-effort
  reply).
- **lab_results_nudge** — a lab order gets a **day-3** nudge in case the patient
  hasn't been to the lab yet, and to set the expectation that results are coming.
  Sent by **email** (carries more context).
- **procedure_prep** — a procedure (e.g. a biopsy) gets a prep reminder the day
  **before** the scheduled date (procedure date − 1). Sent by **SMS** (timely,
  hard to miss).
- **procedure_results** — a **day-10** follow-up after the procedure to make sure
  the patient has their results and next steps. Sent by **email**.

See `references/reminder-templates.md` for the tone and phrasing to use in each
message.

## How to communicate

Report the full schedule to the reviewer: what will be sent now (due) versus what
is scheduled for later, grouped by patient-facing purpose. If a visit produced no
orders, say so plainly — an empty schedule is a valid, correct result.
