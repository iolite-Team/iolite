# Contributing to Iolite

This is the canonical workflow for humans **and** AI agents working on
Iolite. GitHub enforces the hard rules (branch ruleset on `development`);
the rest is convention — follow it anyway, because reviewers and agents
downstream depend on it. If a rule conflicts with your task, stop and
comment on the issue instead of silently breaking the rule.

## 1. Roles

| Team | Repo permission | Can | Cannot |
| --- | --- | --- | --- |
| Org owners (admins) | admin | Everything, incl. emergency bypass | — |
| `@iolite-Team/maintainers` | maintain | Manage issues/PRs, approve + merge, non-destructive settings | Push code outside PRs; destructive admin actions |
| `@iolite-Team/agent-operators` | push (write) | Create branches, commit, open/update PRs, run agents | Push to `development`; merge or approve own PRs; change permissions/rules |
| `@iolite-Team/reviewers` | triage | Review (approve / request changes), manage issues & labels | Push code |
| Other org members | read (org default) | Read, comment | Push anything |

People who run agents belong in **agent-operators** (an agent acts under
its operator's GitHub account, or under a dedicated bot account added to
the same team). Org membership alone grants only `read` — team assignment
is what grants agent write access.

Admin-only, to add a person:

```sh
gh api --method PUT orgs/iolite-Team/memberships/<username> -f role=member
gh api --method PUT orgs/iolite-Team/teams/agent-operators/memberships/<username> -f role=member
```

## 2. Branches

- `development` is the default, protected branch. **Never commit directly
  to it** (non-admins are blocked by the branch ruleset). No merge
  commits, no force-push, no deleting it.
- One branch per issue, cut from a fresh `development`, short-lived:

```sh
git fetch origin
git checkout -b feat/42-counter-ui origin/development
```

- Name format: `<type>/<issue-id>-<slug>` — lowercase, hyphens, ≤4 slug words.
  Types: `feat`, `fix`, `docs`, `chore`, `agent`, `refactor`
  (e.g. `fix/57-parser-eof`, `docs/12-grammar-sketch`, `agent/88-ci-scaffold`).
- Never force-push a shared branch; rebase only your own branch, and only
  before review starts. Branches auto-delete after merge.

## 3. Issues first

- Every change starts as an issue **before** branching. No issue id → no
  branch, no PR. (Creating the issue for a typo fix takes one minute;
  do it anyway.)
- An issue states the goal and acceptance criteria as a checklist.
  Use the issue templates (task / bug); blank issues are disabled.
- Agents: if the linked issue is unclear or its criteria conflict,
  comment the blocker on the issue and stop. Do not guess scope.

## 4. Commits

Format every commit that may enter a PR:

```
<type>(<scope>): <imperative summary> (#<issue-id>)
feat(ui): add counter button (#42)
fix(parser): reject EOF inside string (#57)
```

- Same type list as branches; `<scope>` optional but recommended.
- Imperative, lowercase, no trailing period; subject ≤ 72 chars.
- One logical change per commit. No `wip` / `fix stuff` / `final v2`
  subjects on PR branches.
- Every commit references its issue (`(#42)` in the subject, or `Refs: #42`
  in the body).
- Squash-merged PRs land as one commit — its title/message comes from the
  PR, so get the PR title right (same format as commits).

## 5. Pull requests

- Target `development` only. **One PR = one issue.** Title in commit format.
- Fill in the PR template, no exceptions:
  - `Closes #<id>` — auto-closes the issue on merge; this link is the
    trace from merged code back to the issue, and from the issue to the PR.
  - What changed / why (2–4 lines, not a copy of the diff).
  - **Agent attribution** if an agent did the work:
    `Agent: <name/model> · Operator: @<github-user>`
  - Test evidence: exact commands run and their results. "Should work"
    is not evidence.
  - Token impact for language/spec changes (before → after, if measured).
- Keep PRs small — aim < 400 changed lines; split larger work into
  stacked issues/PRs. No unrelated reformatting or drive-by churn.
- Open long-running agent work as a **draft PR early**, mark ready when
  complete. Update the branch with `development` before requesting review.
- Agents never merge their own PR. Operators open PRs; reviewers or
  maintainers approve and merge.

## 6. Review and merge

Enforced by the `development` ruleset where GitHub allows:

- ≥ 1 approving review required; the author cannot approve their own PR.
- Pushing new commits dismisses stale approvals — re-request review.
- All review threads must be resolved before merge.
- CODEOWNERS (`@iolite-Team/maintainers`) are auto-requested on every PR.
- Once CI exists, its checks must pass (added to the ruleset when the
  first workflow lands — until then, reviewers verify the PR's test evidence).
- Merge = **squash** (rebase also allowed; merge commits are disabled).
  Branch auto-deletes on merge.
- After merge: confirm the issue auto-closed via `Closes #<id>`. If it
  didn't, close it manually and comment why the link failed.

## 7. Agent-specific rules

- Read this file, the linked issue, and `docs/SPEC.md` before coding.
- Work only inside the linked issue's scope. Needing more scope means
  commenting on the issue first — never silently expanding.
- Never: push to `development`, force-push, merge unapproved PRs, approve
  own work, commit secrets/tokens/`.env` files, change teams/permissions/
  rulesets, or delete branches you didn't create.
- If you find a secret in the tree: stop, do not commit it, notify your
  operator immediately (treat it as compromised).
- Blocked? Comment on the issue with the exact blocker and what you tried;
  leave the PR as draft. A clear blocker comment beats a guessed solution.
- Smallest correct diff, reuse existing patterns, no new dependencies
  without an issue saying why. Run the formatter once one exists.

## 8. The loop (copy this)

```
1. Issue     open/link issue with acceptance criteria      → #<id>
2. Branch    <type>/<id>-<slug> off fresh development
3. Commits   <type>(<scope>): summary (#<id>), atomic
4. PR        target development, Closes #<id>, agent attribution, test evidence
5. Review    ≥1 approval (not author), threads resolved, fresh approval after pushes
6. Merge     squash by maintainer/reviewer-approved merge; branch auto-deletes
7. Verify    issue auto-closed; no stray branches
```
