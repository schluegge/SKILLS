# Maintaining SKILLS

An agent handles the mechanics. Keep changes small and describe what people will experience.

## Start in a trusted checkout

Use Linux with working Bubblewrap user namespaces, Git, Python 3.12 with venv and Node 24 with npm. GitHub CLI supplies a no-reply identity for local work when needed. Keep production credentials and private workspaces outside this repository. For disposable CI set `CI=true` to skip Git configuration. Never run setup from an unreviewed checkout on a machine with access to private data.

```sh
python3 automation/manage.py setup
python3 automation/manage.py quick
python3 automation/manage.py check
```

Setup installs isolated tools, checks local capabilities and configures repository-only hooks. The commit hook checks the staged files, including formatting, lint, metadata, local links, private paths and secrets. After a commit the local Git directory records its time and identifier. The push hook requires a clean checkout and repeats full checks. Use a branch for routine changes. Restore any pre-existing hook integration if removing the checkout.

## Add or change a collection

1. Create a self-contained directory under collections with a README.md and skills/<name>/SKILL.md files. Each skill needs a matching name, description and instructions. Keep local links inside the collection. If using bundles.json, list each skill once.
2. Add its unique slug, title, purpose, entry skill, dependencies, independent version and versioned changes to catalogue.json. Keep earlier release notes. The optional maintain.py receives setup, check, audit or package followed by an output directory for package only. The default package for plain skill collections is their tracked directory.
3. For a behavior change, capture the failure, expected improvement and protected behavior in the pull request. Update the evaluation suite and repeat affected scenarios. Prefer an executable regression check for objective rules.
4. Run `python3 automation/manage.py generate` and include the generated index and change log in the same commit. Check the update in a fresh checkout. Push a branch and open a pull request. The merge must include current generated files. The main branch job regenerates and compares them without pushing extra commits.
5. Give the owner a short account of changes, evidence and remaining limits. Record consequential decisions and corrected guidance with the change. Never include a private conversation in the catalogue.

## Releases and maintenance

Release tags follow `collection-id/vX.Y.Z`. Verify and run `python3 automation/manage.py package dark-factory/v1.0.0` for the initial version. A matching tag runs verification and attaches versioned ZIPs to a GitHub release. The working tree and build artifacts remain separate.

The weekly check reruns the tool and research probes, dependency audits and local link validation. Dependabot tracks available updates. Review failures and upstream changes, test compatibility and use the same checked update path. Escalate a change in permissions, cost, data handling or promised behavior before committing to it.

### Dark Factory: publish a skill reference

Link directly from `SKILL.md` using CommonMark to `references/<name>.md` to declare one public reference for that skill. A selected skill carries its named reference; a trimmed bundle without that skill does not. Publish only reviewed, regular files. Do not link private or generated files. The source tools use markdown-it-py to resolve CommonMark links and images. A named reference may point to another already included file, but may not add resources transitively. Scripts, binary assets, implicit includes, raw HTML and free-form paths are out of scope. Unsupported local links stop packaging; literal code/text does not declare a resource. Run the package-resource and portable tests on a trusted, stationary source snapshot and use an empty, trusted output directory.

## Failure rehearsal

| Potential failure | Prevention and recovery |
|---|---|
| A private workspace or identity enters public history | Scan staged content, commit metadata and historical blobs before publication. Stop and remove the exposure from the unpublished branch. |
| A collection depends on a sibling's assets | Check local links and replay standalone installation. Restore missing assets in that collection. |
| A skill passes formatting and chooses the wrong solution | Replay the behavior cases in independent contexts. Preserve the earlier version on regression. |
| A stale catalogue misroutes an agent | Compare generated files during review and after merge. Regenerate from the manifest. |
| An upstream update breaks a capability | Hold the update. Keep the last working package until the failing case passes. |
