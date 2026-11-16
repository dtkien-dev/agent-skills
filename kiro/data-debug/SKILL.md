---
name: kiro-data-debug
description: Safely inspect and troubleshoot Oracle, PostgreSQL, MySQL, MongoDB, Redis, Microsoft SQL Server, or Kafka (read-only) using the bundled Java CLI. Use for database or Kafka connectivity checks, topic/consumer-group lag inspection, bounded message peeks, metadata inspection, read-only queries, query-plan analysis, or database incident debugging. All database work is read-only by default; mutations require explicit approval for the exact operation.
metadata:
  short-description: Read-only DB inspection with the bundled Java CLI
---

# Data Debug

Use the bundled Java CLI for all seven engines: Oracle, PostgreSQL, MySQL, SQL Server, MongoDB, Redis, and Kafka (inspection only). Treat the database, its credentials, and returned data as sensitive.

Invoke this skill with the `$kiro-data-debug` inline token. Run every `java`, `mvn`, and optional `docker` command with Kiro's `shell` tool. The read-only default, the mutation boundary, and the secret-handling rules below are hard gates; they sit alongside this agent's own safety guardrails and never relax them.

## Kiro Runtime Contract

- Working directory: before the first CLI call, fix the directory whose `.env.db` the CLI must read. Use the directory the user names, otherwise the session's active project directory (`[PROJECT]` on a Kiro Crew dashboard session, or the shell's current directory in Kiro IDE/CLI). Pass that same absolute path as the `shell` tool's `working_dir` for `--list-keys`, `--check-config`, and every query. This is the "original cwd" below. Never `cd` elsewhere between those calls.
- Skill root: the directory of the `SKILL.md` Kiro actually loaded, for example an installed copy under `~/.kiro/crew/skills/kiro-skill/data-debug`. Never substitute a repository checkout or the working directory.
- Questions: when the target, environment, key mapping, or mutation approval needs a user decision, ask one question with 2-4 concrete options through the active surface: `ask_question` on a Kiro Crew dashboard session (then end the turn), the blocking `AskUserQuestion` card in Kiro IDE or Kiro CLI, or a trailing `[OPTIONS: ...]` line where neither exists. Plain numbered prose is a last resort only.
- Toolchain lookup: when `java`, `javac`, or `mvn` is not on `PATH` or fails to run, look under `~/dev-kit` before treating it as missing: Java in `~/dev-kit/jdk*/bin/` or, for a macOS bundle, `~/dev-kit/jdk*/Contents/Home/bin/`; Maven in `~/dev-kit/maven*/bin/mvn`. Use a candidate only after its `-version` meets the requirement, then call it by absolute path for the rest of the task and run `mvn` with `JAVA_HOME` set to that JDK home. Only when neither `PATH` nor `~/dev-kit` yields a usable tool, stop and tell the user what was checked; do not install anything.

## Workflow

1. Confirm the target engine, environment, database, and diagnostic question. Resolve ambiguity before connecting to production or another sensitive environment.
2. Use the Java workflow below for every engine. Docker, `mongosh`, and `redis-cli` are not prerequisites; do not fall back to them on a CLI failure.
3. For MongoDB/Redis/Kafka, read the NoSQL and Kafka interfaces in [cli/README.md](cli/README.md). Submit one structured JSON operation through stdin; JavaScript, Lua, shell syntax, arbitrary commands, and pipelines are unsupported.
4. Classify the requested operation before execution:
   - Read-only: connectivity checks, metadata inspection, bounded reads, and non-mutating query plans.
   - Sensitive export: dumps, bulk reads, Kafka message `peek`, or queries likely to expose personal, credential, financial, or production data. Require an explicit user request and minimize the output.
   - Mutation: writes, deletes, DDL, flushes, procedure calls with side effects, configuration, permissions, maintenance, or administration. Follow the mutation boundary below.
5. Use the least-privileged, read-only database account available. Client-side intent is not a security boundary; a query that starts with `SELECT` can still call a mutating function.
6. Run the narrowest useful command, limit returned rows or keys, and summarize results without reproducing secrets or unnecessary sensitive values.

## Safety Rules

- Keep all operations read-only unless the user explicitly approves the exact mutation in the current conversation.
- Before an approved mutation, show the exact target, statement or command, expected effect, and rollback or recovery path. Do not interpret approval for one statement as approval for a batch, retry, broader target, or follow-up operation.
- Do not run stored procedures, user-defined functions, triggers, `EXPLAIN ANALYZE` on mutating statements, or commands with unclear side effects as read-only work.
- Never place connection URIs, passwords, tokens, certificates, or other secrets in chat, source files, `shell` command arguments, or captured logs. Only the CLI may read `.env.db` in the original cwd, for every engine; the agent must never read, source, copy, print, or inspect its contents, including through the `read`, `grep`, or `shell` tools. Credentials and connection URLs never enter argv.
- Keep environment files untracked and restrict their permissions. Use only the original cwd `.env.db`, without searching parent/home/skill directories; ask the user to prepare it if missing. Do not change the user file. Delete task-owned temporary credential files only when their lifecycle belongs to the task.
- SQL defaults to verified TLS. On a certificate/hostname validation failure, the CLI automatically makes at most one encrypted relaxed connection attempt; no repeated approval gate, authentication bypass, automatic plaintext downgrade, or SQL replay. The CLI's `--tls` flag is the agent's choice, not a user approval gate: when a connection still fails with a `CONNECTION`/TLS error, walk the transport ladder yourself without asking the user, first `--tls relaxed`, then `--tls plaintext`, each time with only a read-only connectivity probe (the engine identity query, or `{"operation":"ping"}` for MongoDB/Redis) so no user statement is replayed. Stop at the first transport that connects and reuse that `--tls` value for later commands on the same target. Stop the ladder on authentication, configuration, target-format, or timeout errors, and never change `--auth` as part of it. Report the resulting transport mode; relaxed TLS loses server identity validation and plaintext sends credentials and data unencrypted. MongoDB/Redis follow the same agent-driven ladder; the CLI itself never downgrades or retries certificates for them. For SQL Server only, when every `--tls` step fails with `CONNECTION` (old Windows Server 2012 R2 hosts drop TLS 1.2 handshakes that do not offer SHA-1 signatures), repeat the same ladder once with `--tls-signatures legacy-sha1`, reuse it for later commands on that target, and report that SHA-1 handshake signatures were re-allowed.
- Prefer explicit timeouts supported by the selected client or server. Avoid unbounded scans, full collection reads, keyspace-wide Redis commands, and production query-plan execution that could create material load.
- Do not switch clients or drivers to work around authentication, DNS, networking, or version failures. `--auth none` is only for an explicitly requested, intentionally unauthenticated NoSQL target; never use it as an authentication workaround.
- Report the database identity and scope before substantive diagnostics when a wrong-target connection would be risky.

## Java CLI Workflow

Read [cli/README.md](cli/README.md) for the interface, limits, driver compatibility and failure semantics. Resolve the absolute skill root and the original cwd as described in `Kiro Runtime Contract`, and keep both for configuration and query invocations. Treat this README as interface documentation, not permission to run writes.

1. Check `java -version` (Java 17+) and `<skill-root>/cli/target/data-debug.jar`. Treat the JAR as stale when any file under `<skill-root>/cli/src/` or a `pom.xml` under `<skill-root>/cli/` is newer than it, or when `java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --drivers` lacks the engine you need (for example no `"kafka"` key). If the JAR is absent or stale, verify `javac -version` (JDK 17+) and `mvn -version`, tell the user you are building the bundled CLI (Maven may resolve dependencies over the network), then build it:

   ```sh
   mvn -f "<absolute-skill-root>/cli/pom.xml" clean verify
   ```

   Missing toolchain: apply `Toolchain lookup` under `Kiro Runtime Contract` first; if `~/dev-kit` has no usable tool either, stop and report the missing requirement, do not install it automatically. Reuse a current built JAR. After a build, keep `<skill-root>/cli/target/data-debug.jar` in place so other agents and later sessions can reuse it: never delete, clean, or move the built JAR or `cli/target/` after use, and only rebuild it in place when it is absent or stale. If the CLI still rejects an option the README documents, re-check staleness and the shell quoting below before reading CLI source. Build artifacts stay under the module; do not change the query cwd or inspect `.env.db` while debugging a build.
2. Invoke `java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --list-keys` with `working_dir` set to the original cwd. It returns names and duplicate names only, never values; no connection is made. Choose per-field mappings from these names and user context. Ask the user when several targets/mappings remain plausible; do not guess or inspect values. Never use `cat`, `rg`, `grep`, `source`, `env`, the `read` tool, or shell expansion against `.env.db`.
3. Run `--check-config` with the chosen `--engine`, `--host-key`, optional `--port-key`, `--database-key`, `--user-key`, `--password-key`. Oracle uses exactly one of `--service-key`/`--sid-key` instead of `--database-key`. For SQL, alternatively `--url-key` maps a restricted endpoint-only JDBC URL, exclusive with host/port/database/service/SID mappings; user/password remain separate key mappings. For MongoDB, first declare `--mongo-server-version`, then map host/database/user/password and optionally port/auth-database; auth database defaults to the mapped database. For Redis, map host/database/password, optionally port/user; database is a numeric index. For Kafka, map `--bootstrap-key` (`host:port[,host:port]`) plus user/password and pass `--sasl-mechanism plain|scram-sha-256|scram-sha-512`; when the file only has a Spring-style JAAS value, map `--jaas-config-key` instead of user/password and `--sasl-mechanism-key` instead of the flag; with `--auth none` map bootstrap only. Optionally map an application truststore (`--truststore-path-key`, `--truststore-password-key`, `--truststore-type-key`; `--tls verified` only) and a Schema Registry (`--schema-registry-url-key` plus `--schema-registry-user-info-key` or user/password keys; for a registry that requires a client certificate add `--schema-registry-keystore-path-key`/`--schema-registry-keystore-password-key` and optional `--schema-registry-key-password-key`/`--schema-registry-keystore-type-key`, and `--schema-registry-truststore-path-key`/`--schema-registry-truststore-password-key` for a registry-specific truststore). NoSQL does not accept URL/service/SID mappings. Only key names enter argv. Missing, duplicate, invalid or conflicting mappings stop before connecting.
4. Submit a single bounded, classified SQL statement or NoSQL JSON operation through UTF-8 stdin with the same mappings. Default `--mode read`, 100 rows and a 10-second deadline. A `--mode write` flag does not constitute approval: use the exact-operation mutation boundary first. Larger exports require an explicit request; CLI caps remain finite. Interpret sanitized JSON errors without requesting file values or exposing raw JDBC diagnostics.
5. Report actual transport/transaction/truncation metadata. NoSQL writes have no enclosing transaction or rollback; an acknowledged result is not a recovery guarantee. Never retry a failed query or write automatically, including timeout or unknown commit outcomes. Obtain fresh exact approval for any write retry after separate outcome verification.

Shell quoting: write every CLI option literally in the command (or use a real array such as `args=(--engine kafka ...)` with `"${args[@]}"`). Never put several options into one string variable such as `A="--engine kafka --bootstrap-key K"` and expand it as `$A`: zsh does not word-split unquoted variables, so the CLI receives a single argument and fails with `ARGUMENTS` (`argumentIndex` then points at it; a named bad flag appears as `argument`). Quote glob-like patterns (for example `--include='*.java'`) for the same reason.

Example for PostgreSQL, with nonsecret key names selected from discovery; run with `working_dir` set to the original cwd:

```sh
printf '%s\n' 'SELECT current_database(), current_user;' | java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --engine postgresql --host-key PG_HOST --database-key PG_DATABASE --user-key PG_USER --password-key PG_PASSWORD
```

For MySQL use `SELECT DATABASE(), CURRENT_USER();`, SQL Server `SELECT DB_NAME(), SUSER_SNAME();`, and Oracle `SELECT global_name FROM global_name;` with the corresponding engine and discovered mappings. All targets are reached from the host Java process; use the host-visible address rather than Docker container routing.

Read classification supports conservative SELECT/read CTE, selected SHOW metadata, and nonexecuting EXPLAIN on PostgreSQL/MySQL. Rejects mutating CTE, SELECT INTO, locking reads, EXPLAIN ANALYZE, procedures, multiple statements and ambiguous dialect syntax. It cannot prove arbitrary SQL functions pure: use least-privileged accounts. PostgreSQL/MySQL request server read-only transactions; Oracle uses `SET TRANSACTION READ ONLY`; SQL Server's read-only hint depends on account permissions. Writes commit where transactional; Oracle/MySQL DDL can auto-commit and need manual recovery.

Compatibility targets: Oracle 19c, PostgreSQL 12, MySQL 8.0, SQL Server 2016 through the newer releases documented in [cli/README.md](cli/README.md). Vendor-declared support and synthetic/package tests are separate from real endpoint verification. Older versions may be attempted best-effort, without a version-only rejection or a guarantee; future releases/new data types are not automatically certified.

## MongoDB/Redis Workflow

MongoDB requires an explicit `--mongo-server-version MAJOR.MINOR[.PATCH]` based on the known target. Targets below 4.2 use isolated legacy driver 4.7.2 (including 3.4); targets 4.2 and later use modern driver 5.13.0. Both driver/BSON namespaces are packaged independently in the same JAR. Select once before connecting; do not probe for selection or switch drivers after an authentication, TLS, network, version or operation failure. Report `mongoTargetVersion` and `mongoDriver` from config checks/results. Driver support and synthetic wire tests are distinct from real-endpoint verification; see the README evidence. Redis uses a bounded standalone RESP2 client implemented in Java; Cluster/Sentinel redirects are unsupported.

Select mappings through `--list-keys` and `--check-config` in the original cwd. MongoDB defaults to port 27017 and Redis to 6379. Authenticated access is the default: MongoDB needs user/password, Redis password with optional ACL user. Keep authentication independent of TLS. Verified TLS is the default; encrypted relaxed TLS and plaintext require explicit flags, which the agent selects through the transport ladder in `Safety Rules` without asking the user. NoSQL never retries a user operation, including MongoDB driver retryable reads/writes.

Examples use nonsecret key names chosen after discovery:

```sh
printf '%s\n' '{"operation":"ping"}' | java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --engine mongodb --mongo-server-version 3.4 --host-key MONGO_HOST --database-key MONGO_DB --user-key MONGO_USER --password-key MONGO_PASSWORD --auth-database-key MONGO_AUTH_DB
printf '%s\n' '{"operation":"find","collection":"orders","filter":{"status":"pending"},"projection":{"_id":1,"status":1}}' | java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --engine mongodb --mongo-server-version 8.0 --host-key MONGO_HOST --database-key MONGO_DB --user-key MONGO_USER --password-key MONGO_PASSWORD
printf '%s\n' '{"operation":"ping"}' | java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --engine redis --host-key REDIS_HOST --database-key REDIS_DB --password-key REDIS_PASSWORD
```

Read operations are allowlisted in the README. MongoDB finds and cursor metadata stop at the row limit; count and query-planner explain have server deadlines but can still create load. Redis reads use exact keys and bounded nonnegative list/sorted-set ranges; keyspace scans, `KEYS`, Lua, subscriptions and arbitrary admin commands are refused. Bulk replies above 1 MiB fail safely rather than materializing unbounded values. Prefer projections, exact keys, least-privileged accounts and narrowly selected filters.

MongoDB returns Extended JSON document text in the common bounded row envelope; Redis returns text/null rows. Long cells may be truncated, including document text, so do not treat truncated text as a complete BSON document or replayable export. Binary Redis values are omitted. Read errors never print raw driver/server diagnostics.

## Kafka Workflow

Kafka is inspection-only: the CLI refuses `--mode write` for `kafka`, so produce, offset reset, topic/config/ACL changes and other admin mutations are out of scope; do not work around this with another client. Allowlisted operations are `ping`, `clusterInfo`, `listTopics`, `describeTopic`, `listGroups`, `describeGroup` (committed/latest/lag), `peek` and `getSchema` (read-only Schema Registry lookup by id). `peek` reads one partition through `assign()` with no consumer group and no commit, so it never moves a real group's offsets; still treat payloads as sensitive and request only the rows needed. Follow the same mapping discovery and transport ladder as MongoDB/Redis, using `{"operation":"ping"}` as the probe. SASL PLAIN/SCRAM and TLS are supported; Kerberos, OAUTHBEARER and broker mTLS keystores are not; a client keystore is supported only for the Schema Registry. For a cluster signed by a private CA, first map the application's truststore keys (for example `KAFKA_SSL_TRUSTSTORE_*`) to keep `--tls verified`; use the `--tls relaxed` step only when no truststore is available. Diagnose before downgrading: `TLS_HOSTNAME` means the certificate does not name the mapped host (for example a short host versus the FQDN in the certificate), so fix the mapped host; `TLS_CERTIFICATE` means the chain is not trusted, so try another candidate truststore mapping (a registry often shares the brokers' CA, so the Kafka `--truststore-*` keys may work where a `--schema-registry-truststore-*` file does not) before stepping down. `--tls relaxed|plaintext` refuses every `--truststore-*` mapping and `--schema-registry-tls relaxed|plaintext` every `--schema-registry-truststore-*` mapping (`MAPPING`), so drop them when stepping down.

Schema Registry transport is independent of the brokers: `--schema-registry-tls verified|relaxed|plaintext` (default: the `--tls` value) applies only to registry HTTP, so keep Kafka on `verified` while walking the ladder for the registry alone. For `getSchema`, probe each ladder step with `getSchema` itself, not `ping`, because `ping` only reaches the brokers. Skip the `plaintext` step for an `https://` registry URL; it cannot connect and would downgrade whatever else that run uses. `TLS_CLIENT_CERTIFICATE` means the registry requested a client certificate and closed the handshake (none mapped, or the mapped one was not accepted): map the application's registry keystore keys (for example `*_SCHEMA_REGISTRY_SSL_KEYSTORE_*`) through `--schema-registry-keystore-*`; relaxing TLS does not help. Binary payloads come back base64-encoded; `peek` flags Confluent wire format with `valueWireFormat`/`valueSchemaId`, so resolve the id with `{"operation":"getSchema","id":N}` instead of hand-decoding bytes (Avro/Protobuf bodies are not decoded by the CLI); a `TIMEOUT` after a reachable bootstrap often means brokers advertise listener addresses this host cannot reach.

```sh
printf '%s\n' '{"operation":"describeGroup","group":"orders-service"}' | java -jar "<absolute-skill-root>/cli/target/data-debug.jar" --engine kafka --sasl-mechanism scram-sha-512 --bootstrap-key KAFKA_BOOTSTRAP --user-key KAFKA_USER --password-key KAFKA_PASSWORD
```

## Retained Compatibility Image

`Dockerfile` is retained as a compatibility asset; it is not the diagnostic path or an automatic fallback. Only inspect/build/run it when explicitly requested as image work. Client-version smoke for that request remains:

```sh
docker run --rm db-debug:latest bash -lc 'sql -version && sqlplus -v && psql --version && mysql --version && mongosh --version && mongo-legacy --version && redis-cli --version && sqlcmd -? >/dev/null && bcp -v && mssql-connect --version && if command -v sqlcmd17 >/dev/null; then sqlcmd17 -? >/dev/null && bcp17 -v; fi'
```

## Mutation Boundary

If the user requests a mutation:

1. Use read-only queries to verify the target and estimate impact.
2. Present the exact mutation and recovery plan.
3. Wait for explicit approval for that exact operation, asked through the surface's interactive mechanism under `Kiro Runtime Contract`. A dismissed card or unanswered option line is not approval.
4. Execute only the approved SQL statement or supported MongoDB/Redis JSON operation through the Java CLI with `--mode write`. Do not replay it automatically.
5. Verify the outcome with a separate read-only query and report it.

If exact approval, target identity, credentials, recovery expectations, or side effects remain unclear, stop and ask the user to decide. Do not use a workaround.
