---
name: jira-spec-align
description: Update existing Jira issues affected by changed module specs using a deterministic local comparison and verified Jira edits.
---

# Workflow: Align Jira issues with changed specs

Use when asked to align or update existing Jira work items after spec changes.
The comparison command is read-only. Spec interpretation and Jira edits still
require review; never treat its candidates as proof that an issue is stale.

## 1. Select the comparison

- Use the user's project and base ref if given. Otherwise find the project
  from explicit repository context or prior Jira references; if ambiguous,
  ask. Default the base ref to local `main`; say which ref was used. Do not
  fetch, switch branches, or update refs without permission.
- Include all issue statuses, not only In Progress. Do not rely on the
  dashboard's In Progress cache as the project inventory.
- If Atlassian tools are deferred, discover them first. Discover the site,
  then search `project = <KEY> ORDER BY key ASC`, requesting `summary`, `labels`,
  and `status`. Fetch every page; save the complete result as JSON in the
  session workspace, not in the repository. The command accepts either
  `{"complete":true,"issues":[{"key":"...","summary":"...","labels":[]}]}`
  only after all pages have been fetched. Nested Jira `fields` are also
  accepted. The `complete` flag is the caller's assertion, not proof.
- Run:

  ```sh
  ./scripts/dev.sh jira-spec-align --base <ref> --issues <snapshot.json>
  ```

  It compares current on-disk spec contents, including uncommitted and
  untracked files, against the selected ref. It does not separately compare
  staged content that differs from the working tree. It reports changed active
  decisions, affected downstream decisions, shared-spec changes, and mapping
  conflicts. Shared spec changes deliberately flag every decision for review.

### If the comparison fails

If the command fails or its output is missing or unusable, report the error
and use an LLM-assisted comparison instead of stopping solely because the
helper failed:

1. Establish the selected base ref and obtain a complete Jira inventory as
   above. If the ref, source specs, or complete Jira data is unavailable, ask
   for what is missing; do not make Jira edits from incomplete evidence.
2. Inspect `git diff --name-status <ref> -- specs/modules specs/SPEC.md specs/OPEN_QUESTIONS.md`,
   `git diff --cached --name-status -- specs/modules specs/SPEC.md specs/OPEN_QUESTIONS.md`,
   and `git status --short --untracked-files=all -- specs/modules specs/SPEC.md specs/OPEN_QUESTIONS.md`.
   Compare base and current spec content, including untracked specs. If staged
   content differs from the working tree, report the difference and do not
   assume which version the user wants reflected in Jira.
   Identify changed, new, and removed decisions, module contract changes,
   shared-spec changes, and potentially affected downstream decisions from
   declared dependencies. Treat shared-spec changes as affecting all decisions
   for review; do not invent missing dependencies or decision revisions.
3. Match issues using explicit module and decision references in their
   summaries or labels. Report missing, duplicate, ambiguous, and unmapped
   issues without guessing. Treat inferred candidates as review items, not
   automatically stale issues.
4. Continue with the same review, edit, and verification steps below. Clearly
   report that the fallback was used, why, and any remaining uncertainty.

## 2. Review candidates

- For each `matched` candidate, read the current decision and relevant module
  contract with `./scripts/dev.sh context <module> <D-ID>` and inspect the
  relevant spec diff. The context command can return nonzero for blockers;
  report those blockers, not a successful implementation.
- Read the matching issue's full description and editable fields before
  changing it. Preserve its rich-text format, links, media, checklists,
  unrelated content, assignee, status, sprint, and other fields. Do not
  replace a whole description with a generated summary or reset a list field.
- Compare the actual contract, criteria, revision, test pattern, dependencies,
  blockers, owned paths, and evidence with the issue. Apply only necessary
  edits; a matching revision in a title does not prove the description is
  current. Do not infer completion from an old revision or branch tests.
- Report `missing`, `removed_decision`, `no_active_revision`, `duplicate`,
  `ambiguous`, and unmapped issues. Never pick an issue when mapping is
  uncertain. Ask the user to resolve ambiguity before editing that mapping.
  Do not create, transition, or delete issues unless separately requested.
- Review downstream and shared-spec candidates for actual impact. If no
  change is needed, leave the issue alone. Explain that this dependency
  analysis can over-report and cannot identify undeclared relationships.

## 3. Edit and verify

- Update only the affected fields on existing issues, using the tool's
  lossless HTML mode if a description contains rich content that Markdown
  cannot preserve. Do not change labels unless their new values are supported
  by current evidence; when changing them, preserve the complete existing list.
- Requery every edited issue and verify the saved fields, revision, test
  pattern, acceptance criteria, and unchanged workflow fields. Report any
  failed or unverified edits, blockers, mapping conflicts, and missing issues.
- If updating the local dashboard cache is requested or needed, refresh it
  from a complete In Progress search and run `./scripts/dev.sh jira-batches`
  and `./scripts/dev.sh roadmap`. The selected local ref is not necessarily
  the latest remote mainline. A decision is verified only when its matching
  active-revision tests pass on a clean `main` checkout.
