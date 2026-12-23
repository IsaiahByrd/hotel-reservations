---
name: merge-main
description: Merge main into the current branch and check that neither side lost behavior.
disable-model-invocation: true
---

# Merge main

A merge without conflicts can still drop behavior, so review the result before committing it.

1. Run `git status`. Stop if there are uncommitted changes or the current branch is `main`.
2. Run `git fetch origin`, then save the merge base from `git merge-base HEAD origin/main`.
3. Run `git merge --no-commit --no-ff origin/main`. If it is already up to date, say so and stop.
4. Resolve conflicts by keeping what both sides meant to do, not by picking one side. If the two are incompatible, ask.
5. List the files each side changed since the merge base: `git diff --name-only <base> HEAD` and `git diff --name-only <base> origin/main`. For every file on both lists, including those Git merged cleanly, compare the result with each parent (`git diff HEAD -- <file>` and `git diff origin/main -- <file>`). Look for:
   - lost parameters, row locks, permission checks, error handling or tests
   - callers, in any file, that no longer match a function's signature or behavior
6. Run `uv run python hotel_reservation/manage.py makemigrations --check --dry-run`. If it reports conflicting migrations, read both. Add one with `makemigrations --merge` only if their operations are independent; otherwise ask.
7. Run the `check` skill.
8. Summarize the conflicts and how each was resolved, anything lost and restored, and the check results. Then ask before committing.

Never push. To abandon the merge, run `git merge --abort`, but ask first if there are resolutions to lose.
