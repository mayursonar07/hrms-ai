---
name: jira-in-progress
description: List Jira work items in In Progress state, group them into implementation batches by module, and implement them with minimal token use. Use for "implement all items in In Progress state" or "what is in progress in Jira".
---

# Workflow: Jira In Progress items

Goal: fetch only what is needed, then implement related items in one session.

## 1. Fetch (minimal fields)

If Atlassian tools are deferred, load them with tool search first. Get the
`cloudId` once with `getAccessibleAtlassianResources`, then call
`searchJiraIssuesUsingJql`:

- `jql`: `assignee = currentUser() AND status = "In Progress" ORDER BY updated DESC`
  (drop the assignee clause only if the user asks for the whole team; add
  `AND project = <KEY>` if known)
- `fields`: `summary, status, labels, description`
- `maxResults`: 50

Do not call `getJiraIssue` per item unless the summary/description is not
enough to implement it.

## 2. Cache and group

Write `specs/jira_in_progress.json` (git-ignored) with only these fields:

```json
{"fetchedAt": "<ISO time>", "issues": [
  {"key": "HRMS-12", "summary": "...", "status": "In Progress",
   "labels": [], "text": "<description trimmed to ~500 chars>"}]}
```

Then run `./scripts/dev.sh jira-batches`. It maps each item to a decision via a
`<module-slug>:<D-ID>` reference (e.g. `kras:D-01`) in labels, summary or text,
and groups items of the same module into one batch.

If an item has no decision reference, ask the user which decision it belongs
to; do not guess.

## 3. Implement batch by batch

For each batch, follow `implement-spec` once for the whole batch:

1. Run `./scripts/dev.sh context <module> <D-ID>` for each decision in the
   batch; read nothing else unless needed.
2. Skip items that are `waiting` or `blocked`; report them.
3. Implement all ready items together, then run one
   `./scripts/dev.sh verify <module> <D-ID>` per decision.
4. One `Spec-Decision: <module>:<D-ID>` line per decision. Prefer one PR per
   decision; a combined PR may list several decisions, but only from one module.
5. Do not transition Jira items unless the user asks.

## 4. Dashboard

`./scripts/dev.sh roadmap` embeds the batches in `specs/dashboard.html`
("Jira work items to implement together") when the cache file exists. Refresh
the cache first if it is stale.
