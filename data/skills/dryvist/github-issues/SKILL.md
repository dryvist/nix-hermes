---
name: dryvist-github-issues
description: Triage, create and update GitHub Issues across repos; identify Projects v2 requests that need a separate workflow
version: 1.1.0
author: dryvist homelab
license: MIT
platforms: [linux]
metadata:
  hermes:
    category: research
    tags: [github, issues, projects, dryvist]
    related_skills: [dryvist/docs-pr, github/github-pr-workflow]
---

# dryvist github-issues

Manage GitHub issues through the Hermes `gh` wrapper. The wrapper enforces the
selected public or private repository boundary and supplies the appropriate
short-lived GitHub token.

## Wrapper rules

- Use `gh api` for every GitHub issue API request. Do not use `curl`, the
  GitHub API hostname, or an authorization header.
- Set `HERMES_TRUST_BOUNDARY=public` or `HERMES_TRUST_BOUNDARY=private` on
  every command, matching the target repository.
- Include `repos/$OWNER/$REPO` in every API request path so the wrapper can
  check the target repository. For a search across repositories, query each
  candidate repository through its own repository-scoped issues endpoint and
  filter the results locally. Do not use the global `search/issues` endpoint.
- Reads use the wrapper's default `review` token. Do not select a token set for
  reads.
- Set `HERMES_GH_TOKEN_SET=author` on every issue mutation so the wrapper uses
  the existing short-lived write token.

Use the actual owner, repository, and issue number for each request. The
examples below show both boundaries; choose the one that matches the target.

## Issues

Read one issue:

```bash
HERMES_TRUST_BOUNDARY=private gh api "repos/$OWNER/$REPO/issues/$NUMBER"
```

List issues, including closed issues:

```bash
HERMES_TRUST_BOUNDARY=public gh api --paginate "repos/$OWNER/$REPO/issues?state=all&per_page=100"
```

Search issue contents across candidate repositories. Repeat the repository-
scoped request for each candidate repository, then inspect or filter the
returned issue titles and bodies locally:

```bash
HERMES_TRUST_BOUNDARY=public gh api --paginate \
  "repos/$OWNER/$REPO/issues?state=open&labels=bug&per_page=100" \
  --jq '.[] | select(.pull_request == null) | {number, title, html_url, labels: [.labels[].name]}'
```

Create an issue:

```bash
HERMES_TRUST_BOUNDARY=public HERMES_GH_TOKEN_SET=author \
  gh api "repos/$OWNER/$REPO/issues" --method POST --input - <<'JSON'
{"title":"A concise title","body":"Evidence and next steps.","labels":["bug"]}
JSON
```

Comment on an issue:

```bash
HERMES_TRUST_BOUNDARY=private HERMES_GH_TOKEN_SET=author \
  gh api "repos/$OWNER/$REPO/issues/$NUMBER/comments" --method POST --input - <<'JSON'
{"body":"A concise update."}
JSON
```

Update or relabel an issue:

```bash
HERMES_TRUST_BOUNDARY=public HERMES_GH_TOKEN_SET=author \
  gh api "repos/$OWNER/$REPO/issues/$NUMBER" --method PATCH --input - <<'JSON'
{"labels":["bug","triage"]}
JSON
```

Close an issue:

```bash
HERMES_TRUST_BOUNDARY=public HERMES_GH_TOKEN_SET=author \
  gh api "repos/$OWNER/$REPO/issues/$NUMBER" --method PATCH --input - <<'JSON'
{"state":"closed"}
JSON
```

## Projects v2

This issue workflow cannot safely list or change organization Projects v2
boards: those requests do not use a repository-scoped API path for the wrapper
to verify. Do not call the GraphQL endpoint or use another credential route.

- **List dryvist org projects:** skip the API request and state that the
  projects must be listed through a separately authorized Projects v2
  workflow.
- **Add an issue to a project:** skip the API request and state that the issue
  must be added through a separately authorized Projects v2 workflow. Include
  the target repository and issue number in that handoff.
- **Move an issue within a project:** skip the API request and state that the
  issue must be moved through a separately authorized Projects v2 workflow.
  Include the target repository and issue number in that handoff.

## Guardrails

1. **Read before you write.** Fetch the repository-scoped issue and relevant
   existing comments before editing, commenting, or closing it.
2. **Clear, conventional titles.** Use a `type: summary` style (`fix:`,
   `feat:`, `docs:`, `chore:`) and a concise, specific summary.
3. **Don't spam.** Check for an existing issue in the target repository first;
   create one focused issue or comment per concern and do not reopen churn.
4. **Label appropriately** so triage and project automation can route the item.
5. **Issues only.** Do not use this workflow for code pushes, PR merges, or
   admin actions. Code changes go through the `dryvist/docs-pr` workflow;
   merges remain human-only.
