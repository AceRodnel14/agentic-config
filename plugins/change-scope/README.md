# change-scope

See what changed, and what a deletion could break.

- **Changes** pane: every file changed on the branch (against the merge base with
  `origin/HEAD`, plus uncommitted and untracked files), grouped by folder, each with its
  status (A added, M modified, D deleted, ? untracked), `+/−` lines and ● when not yet
  committed. It opens the first time a tool changes files in a session; `/changes` opens
  it and prints the same list.
- **Blast radius**: a Bash command that deletes files (`rm`, `rmdir`, `unlink`, `shred`,
  `git rm`, `git clean -f`, `find -delete` / `-exec rm`, `xargs rm`) always asks first,
  in every permission mode. The prompt lists the files it deletes, by folder, and the
  files that may be affected: those mentioning the deleted path, file name or import
  (`./name'` for JS/TS, `import name` for Python, the package path for Go folders), and
  the other files of a deleted Go file's package. A deny from settings or another hook
  stays a deny.

References are a text search (`git grep`), so they are hints: they can miss dynamic
imports and list files that only mention the name.
