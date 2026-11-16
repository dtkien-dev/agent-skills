# Gitea CLI (`gt`, gitea-cli)

Read this reference only for Gitea operations through `gt`, the official Gitea CLI that replaces the archived `tea`. The project lives at <https://gitea.com/gitea/cli>; its `docs/migrating-from-tea.md` maps tea commands and flags to gt, and its bundled `skills/gt` agent skill documents agent-oriented usage. Discover the installed surface from `gt --help`, `gt <command> --help`, `gt help environment`, `gt help formatting`, and `gt help exit-codes`. Version output is diagnostic metadata, not a compatibility gate.

## Choose between `gt` and `tea`

- Prefer `gt` for Gitea when it is installed. Fall back to `tea` and [gitea-tea.md](gitea-tea.md) only when `gt` is unavailable, the user explicitly asks for `tea`, or the instance is older than the minimum `gt` requires (Gitea 28 at the time of writing; confirm with `gt --help` or the error the client reports, not by assumption).
- If only `tea` is installed, use it and mention that `tea` is archived and `gt` is its successor. Do not install `gt`, run `gt upgrade`, or migrate logins without the user's authorization.
- `gt` keeps its own configuration (`config.yml` for preferences, `hosts.yml` for instances and accounts) and does not read tea's logins. A working `tea` login does not imply a working `gt` login.
- gt follows `gh`-style command names, but flags, JSON fields, and defaults differ. Do not translate `gh` or `tea` flags from memory; confirm them with leaf help.

## Command mapping from `tea`

Commands are singular and grouped by resource; every `list` also answers to `ls` and every `delete` to `rm`.

| tea | gt |
| --- | --- |
| `--login`, `-l` | `--host` and `--user` |
| `--repo`, `-r` | `--repo`, `-R` |
| `--remote`, `-R` | `--remote` |
| `--output`, `-o` | `--json`, `--jq`, `--csv` |
| `tea login add` / `list`, `tea whoami` / `default` / `delete`, `tea logout` | `gt auth login` / `status` / `switch` / `logout` |
| `tea login helper setup` | `gt auth setup-git` |
| `tea issues`, `tea pulls` | `gt issue`, `gt pr` |
| `tea comment` | `gt issue comment`, `gt pr comment` |
| `tea pulls approve` / `reject` | `gt pr review --approve` / `--request-changes` |
| `tea pulls review-comments` | `gt pr review comments` |
| `tea pulls reply` / `resolve` / `unresolve` | `gt pr review reply` / `resolve` / `unresolve` |
| `tea releases assets` | `gt release asset` |
| `tea actions runs` / `workflows dispatch` | `gt run` / `gt workflow run` |
| `tea actions secrets` / `variables` | `gt secret` / `gt variable` |
| `tea admin users` | `gt admin user` |

Note that `-R` means `--remote` in tea but `--repo` in gt.

## Run non-interactively

- Pass `--no-input` on every command so gt never waits for a prompt or opens an editor. Never pass `--editor` or `--web`.
- Without a terminal, a confirmation fails with exit code 2. Pass `--yes` only after the user authorized that exact action (deletes, merges, branch cleanup, pushing a new branch from `gt pr create`). Closing an issue or pull request asks no confirmation at all, so obtain authorization first.
- Branch on exit codes rather than parsing messages: 0 success (including an empty list), 1 failure or `gt pr checks` found a failed check, 2 usage error or missing `--yes`, 3 canceled or wait timeout, 4 authentication missing or rejected, 8 `gt pr checks` still pending. Confirm the full list with `gt help exit-codes`.

## Resolve login, instance, and repository context

- Check identity read-only with `gt auth status --no-input --json`; read `credential_available` and `verified`, and add `--verify` to check against the server. With `--json` it exits 0 even when something is wrong, so inspect the fields. Never print stored tokens.
- `gt auth login` is for the user to run (ask the user to run `gt auth login --host <url> ...` themselves). Credentials go to the OS keyring by default; `--credential-store file` and `gt auth setup-git` change credential storage or Git authentication and are separate configuration actions that need authorization.
- In CI or scripts, gt reads `GITEA_TOKEN` with `GITEA_CLI_HOST` or `GITEA_INSTANCE_URL`; environment credentials are never persisted. Treat their presence as part of identity verification because they override stored accounts.
- gt infers the repository from Git remotes and prefers `upstream` over `origin`, so in a fork checkout it targets the parent repository. Pass `-R OWNER/REPO` (and `--host`/`--user` when several accounts exist) for every write, then verify with `gt repo view -R OWNER/REPO --no-input --json full_name`.
- Pull-request commands without a number act on the current branch's pull request. Always pass the number for writes.

## Pull requests and issues

- `gt pr create` pushes a branch that is not yet on the remote after a confirmation that `--yes` satisfies. That push is a secondary mutation: check whether the branch is published first and pass `--yes` only when the push is authorized. Without push access gt targets the user's fork remote when one exists; it does not fork without a terminal (`gt repo fork --add-remote` is a separate mutation).
- Use `--draft` for draft pull requests and `gt pr ready N` / `gt pr ready N --undo` to change draft state; verify `draft` with `gt pr view N --json number,url,state,draft`.
- Pass multiline Markdown on stdin with `--body-file -` (`-F -`) and a quoted heredoc, or with `--body-file <path>`; never encode `\n` inside `--body`. On Windows with non-ASCII text, use a UTF-8 file without a BOM per [windows-unicode.md](windows-unicode.md).
- `Closes #N` in a body closes the issue when the pull request merges; include it only when intended.
- Treat labels, assignees, milestones, reviewers, and state as distinct changes. Re-read the issue or pull request by number after every write.
- The `comments` JSON field of issues and pull requests is a count, not the text. Read comments with `gt issue comment list N` or `gt pr comment list N`.
- `gt pr merge N --squash|--merge|--rebase` needs `--yes` without a terminal; `--delete-branch`, `--auto`, `gt pr clean`, `gt pr update-branch`, and `gt pr backport` are additional mutations (backport pushes a branch and opens a pull request). Resolve mergeability, checks, approvals, and merge style first with `gt pr view N --json mergeable,review_decision,reviews` and `gt pr checks N`.

## Reviews and threads

- gt distinguishes issue-style comments (`gt pr comment`), submitted reviews (`gt pr review N --approve|--request-changes|--comment`), and inline comments supplied through `--comments-file` (a JSON array of `{"path", "body", "new_position"}` or `old_position` on a line of the diff; gt refuses lines outside the diff).
- Inventory inline threads with `gt pr review comments N --no-input --json id,path,line,body,author,resolver`. Reply inside a thread with `gt pr review reply N <comment-id> --body-file -`, and resolve by stable comment ID with `gt pr review resolve <comment-id>` (`unresolve` reverses it). Re-read after each step and verify nesting and resolved state.
- Never substitute `gt pr comment` for a requested inline finding or thread reply.

## CI, releases, and administration

- `gt pr checks N` (exit 0 passed, 1 failed, 8 pending; `--watch` waits), `gt run list|view|logs|watch` are read-only. `gt run rerun`, `gt run cancel`, `gt workflow run`, secrets, variables, webhooks, deploy keys, branch changes, and `gt runner` are mutations.
- `gt release create TAG` creates the tag at `--target` (default branch) when it does not exist; treat that as a secondary mutation or pass `--verify-tag` to require an existing tag. Use `--notes-file` for multiline notes.
- Treat `gt admin` as out of scope unless the user explicitly requests an administrative operation on a verified instance and object.

## Structured output and API fallback

- Read with `--json` (an unknown field fails and lists the available ones) and filter with the built-in `--jq`; do not parse the human table output. `--csv` is also available.
- Lists stop at `-L 30` by default; raise `-L` (up to 1000) or use `--page` before concluding something is missing.
- `gt api 'repos/{owner}/{repo}/...'` sends requests to `/api/v1` of the selected instance. `{owner}`, `{repo}`, and `{branch}` come from the current repository or `-R`; write them literally when the target must not depend on the directory. Quote endpoints containing `?` or `&`.
- GET is the default; supplying `-f`/`-F` fields or `--input` switches to POST. Pass `-X` explicitly for every mutation. `-f` sends strings, `-F` typed values or `@file`/`@-`; `--input body.json` sends a reviewed JSON body. `--paginate` follows list pages.
- Writes through `gt api` skip gt's confirmations and checks. Do not use `--sudo` unless the user asks. After an API mutation, verify with a GET or the corresponding view command.
