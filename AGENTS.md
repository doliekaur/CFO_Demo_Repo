# Agent instructions

Rules for AI coding agents (Cortex Code, Copilot, etc.) working in this repository.

## Change workflow: every update goes through a pull request

Any change to data definitions or code — SQL (`sql/`), the semantic view (`semantic/`), CSV source
data, Streamlit apps (`streamlit/`, `bootcamp_cfo_use_case/`) or docs — must be delivered as a
GitHub pull request:

1. Create a branch from `main` (`feature/<short-name>`, `fix/<short-name>` or `data/<short-name>`).
2. Commit the change on that branch. Never commit or push directly to `main`.
3. Push the branch and open a pull request against `main` with `gh pr create`, using the PR template.
4. **Stop after opening the PR.** A human reviewer approves and merges it.

Agents must **never**:

- Approve a pull request (`gh pr review --approve` or equivalent).
- Merge a pull request (`gh pr merge`, auto-merge, or merge via the API).
- Push to `main`, force-push, or bypass or change branch protection.

## Snowflake changes

- A PR is the record of every Snowflake object change. Put the SQL/YAML in the repo and describe in
  the PR which objects it creates or replaces in `CFO_AGENTIC_DM`.
- State in the PR whether the change was already applied to Snowflake (and how it was verified) or
  must be deployed after merge.
- Results shown to the CFO must not change unless the PR says so explicitly; include a before/after
  check (row counts, totals or hashes) for data-layer changes.
