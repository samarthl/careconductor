# Reminder Templates (L3 reference)

Tone and phrasing for each follow-up `kind`. These mirror the defaults the
`compute_followups` tool already fills in; use them to adjust wording for a
specific patient or note without changing the cadence.

> ⚠️ Illustrative mock copy — not clinical advice. Keep messages warm, plain, and
> actionable. Never include real PHI; all patients here are synthetic.

## rx_adherence (SMS, day 7)

- **Goal:** check the patient actually started the medication and catch early
  side effects.
- **Subject:** "Checking in on your new medication"
- **Body pattern:** "It's been a week since you started {drug}. How is it going?
  Reply if you have side effects or questions."
- **Do:** keep it to one or two sentences (SMS). Invite a reply.
- **Don't:** send this for a refill — only for a new start.

## lab_results_nudge (email, day 3)

- **Goal:** nudge the patient to complete the lab if they haven't, and set the
  expectation that results are coming.
- **Subject:** "Your lab results"
- **Body pattern:** "If you haven't completed your {test} yet, please visit the
  lab. We'll follow up once results are in."

## procedure_prep (SMS, procedure date − 1)

- **Goal:** timely, hard-to-miss prep reminder the day before.
- **Subject:** "Prep for tomorrow's procedure"
- **Body pattern:** "Your {procedure} is scheduled for {date}. Please review your
  prep instructions."

## procedure_results (email, procedure date + 10)

- **Goal:** make sure the patient has their results and next steps.
- **Subject:** "Following up on your procedure results"
- **Body pattern:** "It's been about ten days since your {procedure}. Let's make
  sure you have your results and next steps."
