# Evaluate generated template upgrades

This workbench candidate covers static factory-managed project assets, not arbitrary template expansion. Start with the existing Git and factory tools. Evaluate an answer-aware template engine when a real project needs dynamic rendering or migration. Do not select either approach by dependency count alone.

## Prepare a comparable upgrade

1. Pin both factory source commits, the profile, the original project commit and the old and new generated inventories. Generate each version in a separate empty factory workspace with the existing offline initialization command. Keep the controller, private hooks, host setup, policy and owner data outside the asset transfer.
2. Enroll the exact relative paths, modes and content hashes of regular managed files from both versions. Review additions, removals and changed behavior. A path match does not authorize an unexpected executable, hook, workflow command or content change. Refuse links, unsafe paths and missing old preimages. Use the existing guidance reconciliation for controller-owned guidance.
3. In a disposable repository containing only the enrolled assets, commit the old inventory and stage the reviewed new inventory. Inspect the paths and generate the patch using [Git diff](https://git-scm.com/docs/git-diff):

   ```sh
   git diff --cached --name-only -z --no-renames
   git diff --cached --full-index --binary --no-renames > managed.patch
   ```

   Record the patch hash, old and new inventory identities and intended changes. An identical inventory requires no patch or commit.

## Stage and refuse unsafe changes

Read the original project status before staging. Refuse staged, dirty, unresolved or untracked changes; inspect the ignored-file inventory for collisions with affected paths, including their ancestors and descendants. Empty status is not enough.

```sh
git status --porcelain --untracked-files=all
git ls-files --unmerged
git ls-files --others --ignored --exclude-standard -z
```

Create a separate disposable clone with no local hardlinks and hooks disabled for checkout. Verify that its detached commit matches the recorded original. Apply the reviewed patch only there, using [Git apply](https://git-scm.com/docs/git-apply):

```sh
git apply --3way --index "$patch"
git ls-files --unmerged
git diff --cached --check
git diff --cached --name-only -z --no-renames
```

Check the actual exit status, expected changed paths, modes and bytes, and exact content of unaffected owner files. Refuse conflict markers, rejection files, overlapping edits, undeclared changes and unapproved deletion or rename of an owner-modified file. An intentional local edit to a managed file must survive with a reviewed resolution. Do not force the update, discard data or execute newly generated commands before review. A successful command is not acceptance.

## Evidence and limits

A local Linux comparison used generated assets from two actual factory revisions. The Python-only inventories matched without an update. A mixed Python/Node asset patch preserved local workflow edits and passed native named tests; the updated Node check correctly refused a run without a registered passing test. A C-adapter workflow upgrade retained a fail-closed CI guard pending a reviewed binding. Conflicting static asset changes were refused in isolated candidate checkouts without altering the originals. A fresh checkout replayed an accepted fixture receipt and its native tests without reapplying a patch. An unexpected content change invalidated that receipt.

These observations support a static-asset evaluation path, not an installed upgrade manager, portable release or improvement in agent judgment. Dynamic template changes, full controller promotion and recovery, platform-specific behavior and hosted CI still require qualification. An adapter with an unreviewed CI binding remains blocked. Test the existing portable checker, native profile checks and protected behavior independently. Keep receipts outside the public checkout. Record candidate identity, approved owner divergences and exact verification scope before promotion through the existing release process. Repeat only when the stored receipt still matches; otherwise prepare a new candidate.
