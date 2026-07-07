# High-Alert Medications (illustrative subset)

High-alert medications are drugs that bear a heightened risk of causing
significant patient harm when used in error. The errors may not be more common,
but their consequences are more severe — so these drugs warrant extra
verification of dose, route, and indication before an order is sent.

This list is a small teaching subset inspired by the ISMP high-alert medication
classes. It is **not exhaustive and not clinically validated.**

| Drug | Class | Why high-alert |
|---|---|---|
| warfarin | anticoagulant | Narrow therapeutic index; over-anticoagulation causes bleeding. |
| heparin | anticoagulant | Dosing errors cause serious bleeding. |
| insulin | antidiabetic | Wrong dose/type causes severe hypo- or hyperglycemia. |
| amiodarone | antiarrhythmic | Many interactions; toxicity across organs. |
| digoxin | cardiac glycoside | Narrow therapeutic index; toxicity is common. |
| methotrexate | antimetabolite | Fatal if dosed daily instead of weekly. |

## Handling guidance

When a `HIGH_ALERT_MED` flag appears:
- Confirm the dose against the note and the typical range.
- Confirm the indication is documented.
- Surface the flag explicitly at the human approval gate — never auto-send a
  high-alert medication silently.
