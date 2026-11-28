# Paired rehearsal: does the second look change a decision?

A short exercise with people who have **not** seen the cases. It records whether the
decision shifts and how long it takes. It does not measure whether the decision is
better: none of these detections has a resolved source. With two or three people it is a
usability observation, not a measured effect. Report it that way.

## The two views

Same page, same detections, same three choices. Only the evidence differs.

| View | Open | Shows |
|---|---|---|
| Baseline | `app/index.html?arm=baseline&day=<day>` | line coverage of the best ship track |
| Second Look | `app/index.html?day=<day>` | the same, plus the slick's shifted controls, the day totals and the verdict |

Days: `2024-05-19` and `2024-06-24`. Open each view in a **private window** so that no
earlier click is remembered.

## Cases, fixed in advance

On each day take the detections at positions **1, 7, 13, 19, 25, 31** of the list as the
page orders it (top to bottom). Six cases per day, the same positions for everyone.

## Order, to balance learning

| Participant | First | Second |
|---|---|---|
| odd (1st, 3rd, ...) | Baseline on 19 May | Second Look on 24 June |
| even (2nd, 4th, ...) | Second Look on 19 May | Baseline on 24 June |

## The prompt, word for word, in both views

> You work at a marine pollution desk. For each detection, a ship track was matched to
> the slick. Choose one: **Set aside**, **Request corroboration** (ask for an overflight,
> a sample or another image before anyone is contacted), or **Request inspection** (ask
> port-state control to inspect the best-matching ship).

Do not explain what a shifted control is beyond the text on the page. Do not comment on
choices.

## What to record

Open "Rehearsal log" at the bottom of the page after the sixth case and copy the text. It
holds the choice and the seconds from opening a case to deciding, per case and per view.
Add the participant number and which view came first.

## What to report

Per view: how many of the six cases got each choice, and the median seconds per case.
State the number of participants. Say "decision shift in a rehearsal", never "accuracy".
