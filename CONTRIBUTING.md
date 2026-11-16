# Contributing

Add each skill under `skills/<name>/` with a matching lowercase, hyphenated
`name` and a concise `description` in the YAML frontmatter of `SKILL.md`.
Keep core instructions portable; put substantial conditional guidance in
relative reference files and platform metadata outside the shared frontmatter.

Document purpose, installation, dependencies, and realistic usage in the
catalog. Keep names and tool assumptions neutral unless the skill explicitly
targets one platform. Do not include credentials, private project details,
machine-specific absolute paths, or copied material without its license.

For adapted skills, include a source commit and applicable notices, including
a license inside the skill folder so standalone installations retain it.

Open a pull request describing the behavior the skill should improve and the
validation actually performed. Distinguish structural checks from behavioral
evaluation and identify which platforms were tested. Do not claim support
based only on YAML validation. Update release notes for material changes.
