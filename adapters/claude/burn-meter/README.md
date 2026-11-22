# burn-meter

Shows how much of your plan's usage windows is used, in two places:

- **The band above the prompt**: `5h 74% · 1w 53%` at its right end, beside agent-watch's
  working line (and alone when nothing else is drawn there). Dim below 70%, yellow from 70%,
  red from 90% (the fullest window decides).
- **The Burn meter pane**: one row per window (5-hour, Week) with a bar, the percent used and
  a dim `resets in …`; bars turn yellow from 70% and red from 90%. It opens once per session,
  when your first message starts Claude's turn (not at session start); closed, it stays
  closed until `/burn-meter` opens it again.

Nothing is projected; it shows only what the last response reported. It is read once at
session start, then updated whenever Claude Code reports a window moving a point
(`session.measure`). A once-a-minute tick refreshes only the `resets in` text; there is no
polling for data. Off a subscription (or before the first response) the band shows nothing
and the pane says `No usage reading yet`.

Placement: the desktop app's sidebar (Environment, Context, Changes) is not open to mods, so
the band above the prompt is the compact spot. agent-watch and burn-meter each keep what the
other drew in the band, so both show whichever runs first.

Test it with `claude plugin test adapters/claude/burn-meter`.
