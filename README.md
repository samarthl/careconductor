# CareConductor

An AI charge-nurse for after-visit care. CareConductor turns one doctor's
post-visit note into safe, approved, mock-sent prescription orders and
correctly-dated follow-up reminders, built as a Google ADK multi-agent system.

## What it does

After a doctor writes a post-visit note, a nurse or after-visit coordinator has
to fan that one note out into many downstream actions: send prescriptions to the
patient's pharmacy, place lab and imaging orders, kick off procedure workflows,
and — the part most often dropped — chase the follow-ups ("your bloodwork isn't
done yet," "your biopsy prep is tomorrow," "how's the new medication going?").

That is a natural multi-agent problem: **one note → several specialists → a
coordinator that never forgets a follow-up.** CareConductor models exactly that
hand-off.

## Architecture

```
                     ┌───────────────────────────────────────┐
   doctor's note  →  │  root_agent  (care_conductor)          │   "charge nurse"
                     │  SequentialAgent: extract → follow-up   │
                     └───────────────────┬───────────────────┘
                                         ▼   ParallelAgent (order_extractors)
                              ┌───────────────────────┐
                              │ prescription_agent     │
                              │ SKILL: rx-safety       │
                              │ tools: normalize,      │
                              │  rx_safety_check,      │
                              │  route_prescription    │
                              └──────────┬────────────┘
                                         │ approval gate
                                         ▼
                                  [ pharmacy_mcp ]   (mock NCPDP NewRx)
                                         │  writes orders to session.state
                                         ▼
                              ┌────────────────────────────┐
                              │ session.state: rx[]         │
                              └──────────────┬─────────────┘
                                             ▼   (barrier: orders in state)
                              ┌────────────────────────────┐
                              │ followup_agent             │
                              │ SKILL: followup-protocols  │
                              │ tool: compute_followups    │
                              │ SimulatedClock (injectable)│
                              └──────────┬─────────┬───────┘
                                         │ approval gate
                                         ▼         ▼
                              [ notify_mcp ]  (email + SMS outbox)
```

The extractors are independent, so they run in a `ParallelAgent`. The follow-up
agent runs *after* the barrier, so every order is already in `session.state`
when it computes the reminder schedule. State is the only channel between
agents: extractors publish via `output_key`, the follow-up agent consumes via
`tool_context.state`.

### The two agents

- **`prescription_agent`** (`app/agents/prescription.py`) — the "safely send a
  prescription" path. The `rx-safety` skill carries the clinical decision
  knowledge (dose ranges, therapeutic duplication, interaction classes, allergy
  conflicts). Deterministic tools normalize the order and screen it. The single
  gated path `route_prescription` re-runs the safety check, blocks any critical
  flag, consults the approval gate, and only then records a mock NCPDP `NewRx`
  via `pharmacy_mcp`.
- **`followup_agent`** (`app/agents/followup.py`) — the "never drop a thread"
  path. The `followup-protocols` skill carries the cadence knowledge (new Rx →
  day-7 adherence SMS, lab → day-3 nudge email, procedure → T-1 prep + day-10
  results). `compute_followups` does the date math against an injectable
  `SimulatedClock`. The single gated path `deliver_followups` mock-sends only
  the reminders that are actually due (future ones stay scheduled) via
  `notify_mcp`.

The follow-up agent consumes the prescription agent's output — a new Rx becomes
something to remind about.

### Three layers

Skills, Tools, and MCP servers each answer a different question, so every
concern maps to the right layer instead of being stuffed into a prompt:

| Layer | Answers | Nature | Examples |
|---|---|---|---|
| **Skill** — `app/skills/<name>/SKILL.md`, loaded via ADK `SkillToolset` | What do I *know* about doing this safely/correctly? | Declarative domain knowledge, loaded on demand | `rx-safety`, `followup-protocols` |
| **Tool** — `app/tools/*.py` | How do I *compute* this deterministically? | Pure typed Python, unit-tested, no LLM, no side-effects | `rx_safety_check`, `build_newrx`, `compute_followups` |
| **MCP server** — `app/mcp/*.py` | How do I cause an *external side-effect*? | Mocked I/O behind a process boundary (stdio) | `pharmacy_mcp`, `notify_mcp` |

The LLM does the fuzzy work (reading a free-text note, extracting orders).
Everything that must be *correct* — dose math, date math, the safety screen — is
deterministic Python you can unit-test without a model. Everything that must be
*safe* — actually transmitting a prescription or a message — is gated and mocked.

## Security model

1. **The dangerous side-effect is never an LLM tool.** `submit_newrx` and
   `send_email`/`send_sms` live inside the MCP servers; the agent is never handed
   them directly. The only path to a side-effect is a local, deterministic tool
   (`route_prescription` / `deliver_followups`) that re-checks safety and consults
   the approval gate first.
2. **Human-in-the-loop approval gate** (`app/approval.py`). Plain, auditable
   Python — not an LLM decision. Every request is recorded in an audit trail with
   the action, summary, and approve/deny outcome.
3. **Critical safety flags hard-block.** A prescription with a `critical` flag
   (e.g. an allergy conflict) is refused before the gate is even consulted.
4. **The MCP layer refuses non-mocks.** `record_newrx` and `record_message`
   reject any payload not explicitly flagged `is_mock: True`.
5. **No secrets in code.** `GEMINI_API_KEY` is read from `.env` (git-ignored);
   only `.env.example` is committed.

## Setup

Requires Python 3.13+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install "google-adk>=2.0,<3" "mcp[cli]<2"

# Provide a Gemini API key (free at https://aistudio.google.com/apikey)
cp .env.example .env
# then edit .env and set GEMINI_API_KEY=...   (.env is git-ignored — never commit it)
```

## Run

End-to-end (needs `GEMINI_API_KEY` in `.env`):

```bash
agents-cli run "$(cat app/data/sample_notes/full_visit.txt)"
# or the interactive web playground:
agents-cli playground
```

Then inspect `session.state` (the extracted `rx`) and the `outbox/` directory
(rendered mock emails/SMS + the pharmacy audit log).

## Test

Deterministic — no LLM, no network, no key required:

```bash
.venv/bin/python -m pytest tests/unit -q
# → 45 passed
```

The unit tests are the primary proof of the routing, gating, safety, and date
logic: they drive the tools and gated send-paths directly with a fake
`ToolContext` and a policy `ApprovalGate`, so the security-critical behavior is
verified without ever calling the model. For example,
`tests/unit/test_prescription_routing.py` proves no `NewRx` is recorded unless
the gate approves, and `tests/unit/test_followup_schedule.py` proves that
advancing the `SimulatedClock` flips which reminders are due while their anchored
`due_date` stays fixed.

## Project layout

```
careconductor/
├── app/
│   ├── agent.py                 # root_agent (orchestrator) + App; wires the tree
│   ├── agents/
│   │   ├── prescription.py      # create_rx_agent
│   │   └── followup.py          # create_followup_agent
│   ├── skills/                  # ADK runtime Skills (load_skill_from_dir)
│   │   ├── rx-safety/           #   SKILL.md + references/{high-alert-meds,interaction-classes}.md
│   │   └── followup-protocols/  #   SKILL.md + references/reminder-templates.md
│   ├── tools/                   # deterministic, unit-tested (no LLM)
│   │   ├── normalize_orders.py
│   │   ├── rx_safety_check.py
│   │   ├── pharmacy_route.py    # build_newrx (mock NCPDP NewRx)
│   │   └── followup_schedule.py # compute_followups (date math vs SimulatedClock)
│   ├── mcp/                     # FastMCP servers (mocked side-effects, stdio)
│   │   ├── pharmacy_mcp.py      # record_newrx / submit_newrx
│   │   └── notify_mcp.py        # record_message / send_email / send_sms
│   ├── clock.py                 # SimulatedClock (injectable "today")
│   ├── approval.py              # human-in-the-loop ApprovalGate (auditable)
│   └── data/sample_notes/       # synthetic notes (rx_only.txt, full_visit.txt)
├── outbox/                      # mock emails/SMS + pharmacy audit log (git-ignored)
├── tests/unit/                  # 45 deterministic tests (no LLM/network)
├── .env.example                 # GEMINI_API_KEY placeholder — real .env git-ignored
└── README.md
```

## License

Code files carry an Apache-2.0 header.

---

> **Disclaimer** — this is a teaching demo, not a medical device. All patient data is synthetic, every external action (e-prescribe, email, SMS) is mocked behind an MCP server and gated on human approval, and none of it is clinically validated. Nothing here reaches a real pharmacy, patient, or person.
