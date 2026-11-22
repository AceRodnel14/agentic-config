# change-scope

See what changed, and what a deletion could break.

- **Changes** pane: every file changed on the branch (against the merge base with
  `origin/HEAD`, plus uncommitted and untracked files), grouped by folder, each with its
  status (A added, M modified, D deleted, ? untracked), `+/−` lines and ● when not yet
  committed. It opens the first time a tool changes files in a session; `/changes` opens
  it and prints the same list.
- **Delete guard**: a Bash command that deletes files (`rm`, `rmdir`, `unlink`, `shred`,
  `git rm`, `git clean -f`, `find -delete` / `-exec rm`, `xargs rm`) is judged by where its
  targets are, in every permission mode; the strictest target wins:
  - **allow**, no prompt: paths under `/tmp` or `$TMPDIR` that this session created (a `Write`
    there, `mkdir`, `git clone <url> <dir>`, or a lone `mktemp`, whose printed path is taken);
    a path equal to or under one counts. The last 200 are kept. The session scratchpad sits
    under `/tmp`; the mod API has no accessor for it.
  - **ask**, `Why` first and `Not created by this session: …`: other paths under temp.
  - **deny**, `change-scope: only delete what this session created; never glob a temp dir`: a temp
    dir itself (`rm -rf /tmp`) or a glob straight in one (`/tmp/*`, `/tmp/*.log`).
  - **ask**: inside the working directory or its subfolders, the working directory itself, and a
    glob straight in a temp dir (`/tmp/*`, `/tmp/*.log`: it reaches other sessions' files).
    The prompt starts with why (the Bash call's `description`, one line, or `Why: not given.`),
    then lists the files it deletes, by folder, and the files that may be affected: those
    mentioning the deleted path, file name or import (`./name'` for JS/TS, `import name` for
    Python, the package path for Go folders), and the other files of a deleted Go file's package.
  - **deny**: anything else, with `change-scope: deleting outside the working directory is
    never allowed: <paths>`. That includes `/`, `$HOME`, a temp dir itself (`rm -rf /tmp`),
    a parent of the working directory, `~user`, and `..` that climbs out (`/tmp/../etc/x`).
  - Symlinks are resolved with `realpath` (deepest existing part) before judging; if that fails
    the delete asks. Paths are normalised before comparing, and `/tmpfoo` is not temp.
  - Not pinned down, so it asks: globs and `$VAR` after a fixed prefix inside the working
    directory (`build/*`, `*.o`, `out/$X`), `xargs rm`, and relative paths after a `cd` the
    mod cannot follow (`cd -`, `cd "$X"`, `pushd`, a `cd` in a subshell). A bare `cd` means `$HOME`.
  - A target that starts with a variable or substitution (`rm -rf $DIR`, `"$(pwd)/../x"`) is
    denied: it cannot be shown to stay inside the working directory. Write the path out.
  A deny from settings or another hook stays a deny, and an error in the guard asks; it never allows.
- **Session delete trust**: approving one delete of resolved paths inside the working
  directory lets later such deletes run without a prompt, in this session and working
  directory only. Your messages (and the approval) renew it; the agent's own calls do not.
  Once your last message is over 30 minutes old it lapses: the next delete asks, and
  approving it grants it again. It never covers the working directory itself, globs,
  variables, `xargs rm`, an unknown `cd`, temp paths this session did not create, or guard
  errors, which still ask; denies stay denies. It also only lifts the prompt off a command
  that does nothing but delete (`rm`/`rmdir`/`unlink`/`git rm`/`cd`, no `&&` with other
  commands, redirection, substitution or `sudo`), never off an ask a settings rule or another
  hook raised, nor off a delete without its `description` (the why). It covers teammates and subagents too: their note tells them to list the
  delete in their report, which the orchestrator relays. Each delete under it tells the
  agent to say so in its reply. Messages from the desktop app and
  scripted `claude -p` turns count as yours; notifications and teammates do not. An approval
  answered by a PermissionRequest hook or host callback you configured grants it too.

References are a text search (`git grep`), so they are hints: they can miss dynamic
imports and list files that only mention the name.
