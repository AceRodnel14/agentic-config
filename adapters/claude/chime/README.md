# chime

Plays a short, low-volume tone on the Windows host when Claude needs you, from WSL:

- **Question tone**: Claude opens a question dialog (`AskUserQuestion`, main session or a
  teammate) or a permission dialog (the `PermissionRequest` event). At most one per 3 seconds.
- **Finished tone**: the main session's turn ends and no subagent or teammate is still running.

`/chime on`, `/chime off` (kept between sessions) and `/chime test` (plays both).

The mod runs exactly two fixed commands on the Windows host, nothing else and nothing from
input (they are exported as `QUESTION_ARGV` and `FINISHED_ARGV` and tested).
Each builds the tone as a sine WAV in memory at 5% amplitude ("low"; `[console]::Beep` has
no volume) and plays it with `System.Media.SoundPlayer`. Question: 880 Hz 120 ms, 1320 Hz 180 ms.
Finished: 523 Hz 140 ms, 659 Hz 140 ms, 784 Hz 320 ms. The exact strings are in the test.

They are fire-and-forget; errors are swallowed. A cold `powershell.exe` needs ~5 s to start
and build the tone, so each run gets 20 s; after 3 failed runs in a row the mod stops trying for
the session (`/chime on` or `/chime test` tries again). It acts only under WSL (interop);
elsewhere it does nothing.

Test it with `claude plugin test adapters/claude/chime`.
