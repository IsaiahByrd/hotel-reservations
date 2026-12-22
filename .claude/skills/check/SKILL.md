---
name: check
description: Run the same backend and frontend checks as CI, locally. Use before a commit or pull request, or when asked whether CI will pass.
---

# Check

1. Read `.github/workflows/ci.yml`. It is the source of truth for which checks to run.
2. Run every check command from both jobs, in the directory CI uses. Skip the setup:
   - Don't start a database or generate a JWT key; the local `.env` provides those settings.
   - Run `npm ci` only if `frontend/node_modules` is missing or older than `frontend/package-lock.json`.
3. Keep going after a failure so one run shows every problem.
4. Report pass or fail for each check, with the relevant output for failures. Say which checks could not run and why.

Rules:

- Run the commands exactly as CI does. Never add `--fix`, and don't use `npm run lint`, which includes it.
- Only report. Don't fix failures unless asked.
- If the database can't be reached, or its role can't create the test database, say so and stop the backend tests. Don't create databases or roles; developers do that by hand in pgAdmin.
