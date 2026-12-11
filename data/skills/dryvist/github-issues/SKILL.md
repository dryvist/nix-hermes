---
name: dryvist-github-issues
description: Reads and triages GitHub issues across repositories through the Hermes gh wrapper; reports needed changes instead of making them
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

Read and triage GitHub issues through the Hermes `gh` wrapper. The wrapper
enforces the selected public or private repository boundary and supplies the
appropriate short-lived GitHub token. This skill is read-only: it never
changes anything on GitHub.

## Wrapper rules

- Use `gh api` for every GitHub issue API request. Do not use other HTTP
  tools, the GitHub API hostname, or an authorization header.
- Set `HERMES_TRUST_BOUNDARY=public` or `HERMES_TRUST_BOUNDARY=private` on
  every command, matching the target repository.
- Include `repos/$OWNER/$REPO` in every API request path so the wrapper can
  check the target repository. For a search across repositories, query each
  candidate repository through its own repository-scoped issues endpoint and
  filter the results locally. Do not use the global `search/issues` endpoint.
- Reads use the wrapper's default `review` token. This skill never selects
  any other token set.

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
  --jq '.[] | select(.pull_request == null) | {number, title, body, html_url, labels: [.labels[].name]}'
```

## Changes

This skill never creates, comments on, edits, labels, or closes an issue.
When a change is needed, report it in the skill's output instead: the target
repository, the issue number if any, and the exact proposed change (for
example the title, body, labels, or state to apply). A person or the
dedicated GitHub connector agent can then apply the change.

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

1. **Read-only.** Never create, comment on, edit, label, or close an issue;
   report the proposed change instead (see Changes).
2. **Read before reporting.** Fetch the repository-scoped issue and relevant
   existing comments before proposing any change, so reports build on the
   current state and avoid duplicates.
3. **Issues only.** Do not use this workflow for code pushes, PR merges, or
   admin actions. Code changes go through the `dryvist/docs-pr` workflow;
   merges remain human-only.
