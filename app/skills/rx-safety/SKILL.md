---
name: rx-safety
description: Clinical safety knowledge for reviewing new prescriptions before they are sent to a pharmacy. Explains how to spot allergy conflicts, drug-drug interactions, high-alert medications, out-of-range doses, and therapeutic duplication, and when to call the rx_safety_check tool. Use this whenever the prescription agent is about to route a new medication order. ILLUSTRATIVE ONLY — not clinically validated.
---

# Prescription Safety Review

This skill carries the *declarative* clinical knowledge the prescription agent
needs to review a new medication order safely. The deterministic checking is done
by the `rx_safety_check` tool; this skill tells you **why** each class of problem
matters and **when** to invoke the tool and how to act on its findings.

> ⚠️ **Illustrative only.** This knowledge base is a small teaching mock, not a
> clinically validated formulary. Never present its output as clinical advice.

## When to use this skill

Load this skill whenever you are about to prepare a `NewRx` for a pharmacy — i.e.
after orders have been extracted from the note and before you route anything.

## The workflow

1. Gather the inputs the checker needs:
   - the **new prescriptions** (drug + dose),
   - the patient's **current medications** (from the note's "Current meds"),
   - the patient's **allergies**.
2. Call the `rx_safety_check` tool with those three lists.
3. Read the returned `flags`. Each has a `code`, a `severity`
   (`critical` / `warning` / `info`), the `drug`, and a human `detail`.
4. **Never send an order that produced a `critical` flag without explicit human
   approval.** Summarize every flag for the reviewer at the approval gate.

## The five risk classes (what the codes mean)

- **ALLERGY_CONFLICT** (critical) — the drug (or a cross-reactive relative)
  conflicts with a documented allergy. This is the highest-priority stop.
- **DRUG_INTERACTION** (critical) — the new drug interacts with something the
  patient already takes. See `references/interaction-classes.md` for the classes
  that matter most.
- **HIGH_ALERT_MED** (warning) — the drug is on the high-alert list, meaning an
  error carries outsized risk of harm. Double-check dose and indication. See
  `references/high-alert-meds.md`.
- **DOSE_OUT_OF_RANGE** (warning) — the dose exceeds the typical daily maximum.
- **THERAPEUTIC_DUPLICATION** (warning) — the new drug is in the same class as an
  existing med, risking additive effects.

## How to communicate findings

Lead with the most severe flag. State the drug, the risk, and the recommended
action ("hold pending prescriber confirmation", "reduce dose", etc.). If there are
no flags, say so plainly — a clean check is a useful result too.
