# burn-meter

A side pane that shows how much of your plan's usage windows is used: one row per window
(5-hour, Week) with a bar, the percent used and a dim `resets in …`. Bars turn yellow from
70% and red from 90%. Nothing is projected; it shows only what the last response reported.

The pane opens at session start and is read once then, then updated whenever Claude Code
reports a window moving a point (`session.measure`). A once-a-minute tick refreshes only the
`resets in` text; there is no polling for data. Off a subscription (or before the first
response) it says `No usage reading yet`.

Placement: side panes stack in the order they open and the mod API has no order option, so
burn-meter cannot be pinned below Environment, Context and Changes; where it lands depends
on which pane opened first.

Test it with `claude plugin test plugins/burn-meter`.
