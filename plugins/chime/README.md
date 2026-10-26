# chime

Plays a short tone on the Windows host when Claude needs you, from WSL:

- **Question tone**: Claude opens a question dialog (`AskUserQuestion`, main session or a
  teammate) or a permission dialog (the `PermissionRequest` event). At most one per 3 seconds.
- **Finished tone**: the main session's turn ends and no subagent or teammate is still running.

`/chime on`, `/chime off` (kept between sessions) and `/chime test` (plays both).

The mod runs exactly two fixed commands on the Windows host, nothing else and nothing from
input (they are exported as `QUESTION_ARGV` and `FINISHED_ARGV` and tested):

```
powershell.exe -NoProfile -Command "[console]::Beep(880,120); [console]::Beep(1320,180)"
powershell.exe -NoProfile -Command "[console]::Beep(523,140); [console]::Beep(659,140); [console]::Beep(784,320)"
```

They are fire-and-forget; errors are swallowed. It acts only under WSL (interop) and stops
trying for the session if `powershell.exe` fails. Elsewhere it does nothing.

Test it with `claude plugin test plugins/chime`.
