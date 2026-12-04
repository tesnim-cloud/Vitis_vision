# Auto-sync: push every change to GitHub automatically

This repo is configured so your work reaches GitHub without you running git
commands, and without ever hitting
`error: failed to push some refs ... (non-fast-forward)` again.

## One-time setup (per clone)

**Windows (PowerShell, in the project folder):**

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-autosync.ps1
```

**Linux / macOS:**

```bash
bash scripts/setup-autosync.sh
```

That sets three git options in this clone:

| Option | Effect |
| --- | --- |
| `core.hooksPath=.githooks` | enables the auto-push hook below |
| `pull.rebase=true` | pulls replay your work on top instead of diverging |
| `rerere.enabled=true` | git remembers conflict resolutions and reapplies them |

Then reload VS Code so it picks up `.vscode/settings.json`.

## The three layers

### 1. Commit in VS Code -> pushed automatically

`.vscode/settings.json` sets `git.postCommitCommand: "sync"` with
`git.rebaseWhenSync: true`. Pressing **Commit** in the Source Control panel
now stages (smart commit), commits, pulls with rebase, and pushes — one click,
no `1↓ 1↑` left over. `git.autofetch` keeps the remote state visible.

### 2. Commit in a terminal -> pushed automatically

`.githooks/post-commit` runs after every commit. It pushes; if the push is
rejected because the branch diverged, it pulls with `--rebase` and pushes
again. It stays out of the way during a rebase, merge or cherry-pick, and on a
real conflict it prints the exact commands to finish.

Skip it for a single commit:

```bash
AUTOSYNC_DISABLE=1 git commit -m "work in progress"
```

### 3. Save a file -> committed and pushed automatically

`scripts/autosync.ps1` (Windows) and `scripts/autosync.sh` (Linux/macOS) watch
the working tree and commit + push on their own.

`.vscode/tasks.json` starts the watcher when you open the folder — VS Code
asks once to **Allow Automatic Tasks in Folder**; accept it. Otherwise start it
by hand with **Terminal -> Run Task -> autosync: watch and push every change**,
or:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\autosync.ps1 -IntervalSeconds 60
```

It polls every 30 seconds and only commits once the tree has stopped changing
for a full cycle, so a half-written file is never committed. Commits are
labelled `autosync : N file(s) changed - <timestamp>`.

**Worth knowing before you leave layer 3 on:** it commits whatever is on disk,
including code that does not run yet, and it produces many small timestamped
commits. For a vision project where you iterate on scripts all day, layers 1
and 2 give you the same "never think about pushing again" result with a history
you can still read. To turn layer 3 off, change `"runOn": "folderOpen"` to
`"runOn": "default"` in `.vscode/tasks.json`.

## If a conflict ever appears

Auto-sync stops and tells you. Fix the marked files, then:

```bash
git add <file>
git rebase --continue
git push
```

Never use `git push --force` here — it would delete commits that are on GitHub
but not in your clone.
