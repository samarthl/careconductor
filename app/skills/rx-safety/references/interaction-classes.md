# Drug-Drug Interaction Classes (illustrative subset)

A drug-drug interaction (DDI) occurs when one medication changes the effect of
another. The `rx_safety_check` tool screens new orders against the patient's
current medications for the pairs below. This is a small teaching subset — **not
exhaustive and not clinically validated.**

## Interactions we screen for

| Pair | Mechanism | Consequence | Severity |
|---|---|---|---|
| amiodarone + warfarin | amiodarone inhibits warfarin metabolism (CYP2C9) | raised INR, bleeding | major |
| warfarin + aspirin | additive antiplatelet/anticoagulant effect | bleeding | major |
| digoxin + amiodarone | amiodarone raises digoxin levels | digoxin toxicity | major |

## Reasoning classes (for cases beyond the table)

Even when a specific pair is not in the table, watch for these general patterns:

- **Additive effects** — two drugs that do the same thing (e.g. two agents that
  both lower blood pressure or both increase bleeding risk).
- **Metabolic inhibition/induction** — one drug slows or speeds the clearance of
  another, changing its blood level.
- **Narrow-therapeutic-index victims** — warfarin, digoxin, and similar drugs are
  especially dangerous when a partner drug shifts their levels even slightly.

## Handling guidance

A `DRUG_INTERACTION` flag is **critical**. Do not route the new order until a
prescriber has confirmed the combination is intended and monitoring is in place
(e.g. more frequent INR checks for a warfarin interaction).
