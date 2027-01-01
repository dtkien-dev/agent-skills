# Data Debug CLI

Bundled Java 17+ CLI for Oracle, PostgreSQL, MySQL, SQL Server, MongoDB, Redis and read-only Kafka. Build needs JDK 17+, Maven and first-resolution network access; runtime needs Java 17+ only. No native clients or Docker required. MongoDB pins live in [pom.xml](pom.xml); [mongo-legacy/pom.xml](mongo-legacy/pom.xml) isolates the old driver, and [app/pom.xml](app/pom.xml) owns application dependencies/plugins.

```sh
mvn -f data-debug/cli/pom.xml clean verify
java -jar /absolute/skill-root/cli/target/data-debug.jar --help
java -jar /absolute/skill-root/cli/target/data-debug.jar --drivers
```

The Maven reactor builds the isolated legacy dependency before the application, then publishes one executable `cli/target/data-debug.jar`. Keep the full `clean verify` command: compiling/testing the app alone does not build the relocated reactor dependency. Build outputs, generated adapter source and reports remain under `cli/target/` (`mongo-legacy/` and `app/` subdirectories); repository sources/tests remain under `cli/src/`.

The skill automatically builds a missing JAR from its loaded skill root, then invokes the absolute JAR while keeping the original terminal cwd for queries. Repository maintenance never changes installed skill copies. `target/` is generated/ignored; do not commit or distribute accidental build output as source.

## Configuration privacy

Only the CLI reads `cwd/.env.db`. The agent must never inspect, source, copy or print this file or values. No parent/home/skill-root search; symlink and nonregular configs are rejected. `--list-keys` emits key/duplicate names only; `--check-config` validates mappings and endpoint format without any connection. Help/version/driver discovery need no config.

Dotenv is bounded UTF-8 literal `NAME=value`, optional `export`, surrounding single/double quotes, blank lines and comments. Unquoted `#` starts a comment only after whitespace or at the start; quoted values retain `#`. No interpolation, shell execution or escape expansion. Quotes must close on the same line. Duplicate mapped names fail even when their values agree; unmapped duplicates are reported during discovery. Key names follow `[A-Za-z_][A-Za-z0-9_]{0,127}`. Empty passwords are accepted as supplied; other mapped fields must be nonempty. Config/stdin input caps are each 1 MiB; malformed input produces a code without its contents.

Only key names, engine/mode, nonsecret MongoDB target version, explicit transport/auth choices and bounded limits enter argv. Never pass credential values/URLs as arguments. Arbitrary field names can be mapped:

```sh
java -jar /absolute/skill-root/cli/target/data-debug.jar --list-keys
java -jar /absolute/skill-root/cli/target/data-debug.jar --check-config --engine postgresql --host-key TARGET_HOST --database-key TARGET_DB --user-key TARGET_USER --password-key TARGET_PASSWORD
printf '%s\n' 'SELECT current_database(), current_user;' | java -jar /absolute/skill-root/cli/target/data-debug.jar --engine postgresql --host-key TARGET_HOST --database-key TARGET_DB --user-key TARGET_USER --password-key TARGET_PASSWORD
```

Choose mappings from key names and user context; ask when ambiguous. `--port-key` optional, otherwise 5432/3306/1433/1521 by engine. Oracle requires `--service-key` or `--sid-key` instead of `--database-key`. `--url-key` is exclusive with endpoint field keys; `--user-key`/`--password-key` still required. SQL URLs are restricted to these endpoint-only shapes (port required), reconstructed with enforced policy:

- `jdbc:postgresql://host:port/database`
- `jdbc:mysql://host:port/database`
- `jdbc:sqlserver://host:port;databaseName=database`
- `jdbc:oracle:thin:@[tcp://|tcps://|//]host:port/service` (choose one prefix, not literal brackets).

IPv6 hosts use brackets. Host names/IPs and database/service/SID identifiers are conservative; complex names, descriptors, URL parameters, encoded options, inline credentials, instance names and multi-host URLs fail `TARGET_FORMAT`/`URL_POLICY` rather than silently overriding TLS/auth/timeouts. URL transport is normalized by `--tls`; no URL option overrides. This CLI does not support wallets, external/integrated authentication, SSH tunnels setup or arbitrary vendor connection properties. An externally prepared tunnel can be addressed as a normal host/port.

## SQL and transaction contract

SQL arrives only through stdin. One statement/invocation; optional trailing semicolon/comments. Conservative dialect-aware lexer handles standard quotes, doubled delimiters, SQL Server brackets, MySQL backticks, PostgreSQL dollar quotes and Oracle q quotes. Rejects executable/optimizer comments, nested comments, ambiguous backslash escapes, client batches, procedural statements and unsupported syntax clearly. Default read mode admits SELECT/read CTE, selected SHOW on PostgreSQL/MySQL and nonexecuting EXPLAIN on those engines. Mutating CTE, SELECT INTO, locking reads, EXPLAIN ANALYZE, calls and known unsafe operations are refused. It cannot prove arbitrary function purity; read-only accounts are required for a meaningful security boundary.

PostgreSQL/MySQL use driver-propagated read-only transactions. PostgreSQL sets `prepareThreshold=0` so pgjdbc never creates named server-side statements; a pooler that reuses server sessions (for example PgBouncer) would otherwise fail every other connection, including `COMMIT`, with `42P05` (reported as `DATABASE`/`commit-unknown`). Oracle executes an internal `SET TRANSACTION READ ONLY`; SQL Server only provides a hint/application intent, so account privileges remain essential. Session controls are separate from the exactly-one user SQL execution. No version-only rejection or newer-server-specific session syntax.

`--mode write` is a capability, not approval. The skill must obtain approval for the exact target/SQL/effect/recovery. DML commits once; failure requests rollback, which does not prove reversal of nontransactional tables or side effects. Oracle/MySQL DDL may auto-commit. Commit failures/timeouts report unknown outcomes. Never automatically reconnect/replay SQL or writes. Verify the actual outcome separately before approving any retry. Procedure calls, transaction-control statements and administration are intentionally unsupported.

## TLS and deadlines

Default `--tls verified` requires encrypted transport and server certificate/identity validation. A certificate/hostname failure permits one automatic `relaxed` encrypted connection retry with the same target/authentication, before user execution only. Auth/network failures do not trigger a downgrade. `--tls relaxed` starts encrypted with certificate/identity validation relaxed. No automatic plaintext fallback or authentication bypass. `--tls plaintext` explicitly disables encryption requirement; SQL Server may still negotiate encryption when required by the server, reported as `plaintext-requested-server-may-encrypt` rather than claiming verified plaintext.

`--tls-signatures legacy-sha1` (SQL Server only, default `default`) removes only the `rsa_pkcs1_sha1`/`ecdsa_sha1`/`dsa_sha1 usage HandshakeSignature` entries from this process's `jdk.tls.disabledAlgorithms` before the first connection. Windows Server 2012 R2 Schannel closes TLS 1.2 handshakes whose ClientHello offers no SHA-1 signature scheme, which recent JDKs surface as `CONNECTION` on every `--tls` mode. It works with any `--tls` value and weakens handshake signature strength only for that run.

PostgreSQL uses verify-full/require/disable; MySQL VERIFY_IDENTITY/REQUIRED/DISABLED; SQL Server encrypt plus trustServerCertificate. Oracle uses TCPS with per-datasource SSLContext for relaxed trust, never a global JVM trust override. Relaxed connections lose server identity assurance. Verification uses driver-enforced transport properties; no extra server permission/query is required to inspect transport. Server versions are inspected internally without publishing target values.

`--timeout 1..300` (default 10 seconds) bounds the overall JDBC connection/fallback/execution/result/commit lifecycle after input validation. Driver login/socket/query timeouts are also set. Timeout cancels/aborts best-effort; it cannot prove that server work stopped or a write did not commit. SQL is never sent after an interrupted late connection. OS/stdin I/O and server-side work may outlive their client deadlines; there is no promise of bounded server cost.

## Output

UTF-8 JSON stdout: engine, mode, transport, transaction, ddlRecovery, columns (`label`, vendor `type`), row arrays (text representation or null), rowCount and truncated; non-result statements return updateCount. Duplicate labels remain distinct columns. Text cells capped at 4 KiB; rows default100, adjustable `--max-rows 1..10000`; 256 columns maximum; total output at most1 MiB with envelope reservation. Results are streamed from JDBC into a bounded response so errors never leave partially written JSON. Binary and unsupported object/array/XML values are omitted with a marker and `truncated=true`; LOBs are not materialized wholesale. Output caps do not limit server scan cost. Query results may contain sensitive information: summarize minimally; exports require an explicit request.

Errors go to stderr as stable JSON codes with sanitized transaction/transport state; exit2. No raw exception, URL, stacktrace, password or config contents. Missing/nonregular config uses `CONFIG_FILE`; IO/service errors use `IO_OR_DRIVER`; argument/mapping/syntax failures have distinct codes. Duplicate/missing key errors deliberately do not echo names/values. Success exit0. Query values and column names are result data, not credential redaction; avoid selecting secrets.

## Driver compatibility and evidence

Pins were checked against official sources on 2026-09-26. One driver per SQL engine; MongoDB uses two isolated profiles as documented below. No runtime dependency downloads, error-triggered driver fallback or class collisions. Selection favors the agreed server range over blindly newest. Java source is compiled with release17.

| Engine | Pinned artifact | Minimum / newer target | Vendor evidence | Real endpoints |
|---|---|---|---|---|
| PostgreSQL | org.postgresql:postgresql:42.7.13 | 12 / 18 | [Download policy](https://jdbc.postgresql.org/download/) says Java8+; releases since42.7.4 do not guarantee servers below9.1 | Not run |
| MySQL | com.mysql:mysql-connector-j:9.7.0 | 8.0 / 9.7 | [Exact9.7 release](https://dev.mysql.com/doc/relnotes/connector-j/en/news-9-7-0.html) explicitly8.0+; Java8+ platform.26.7 generic overview conflicts with [compatibility page](https://dev.mysql.com/doc/connector-j/en/connector-j-versions.html), so9.7 selected for8.0 | Not run |
| SQL Server | com.microsoft.sqlserver:mssql-jdbc:13.4.0.jre11 | 2016 / 2025 | [13.4 release](https://learn.microsoft.com/en-us/sql/connect/jdbc/release-notes-for-the-jdbc-driver) Java17; [support matrix](https://learn.microsoft.com/en-us/sql/connect/jdbc/microsoft-jdbc-driver-for-sql-server-support-matrix?view=sql-server-ver17) supported drivers cover supported SQL releases;2016 remains the agreed compatibility target; standard [extended support ended July2026](https://learn.microsoft.com/en-us/lifecycle/products/sql-server-2016) (ESU separate), so current driver matrix alone does not certify it | Not run |
| Oracle | com.oracle.database.jdbc:ojdbc17:23.26.3.0.0 | 19c / 26ai | [Exact26ai23.26.3 download](https://www.oracle.com/database/technologies/appdev/jdbc-downloads.html) lists19c/21c/23ai/26ai and JDK17 | Not run |

Minimum targets are implementation goals, not a fabricated real-server certification. SQL Server2016's lifecycle is distinct from protocol compatibility; no promise of current vendor support for an expired server. Package service discovery and fake adapter tests exercise four drivers/policies, not real auth/TLS/writes. Older targets may be tried best-effort without a minimum-version check; future releases/new syntax/data types not automatically supported. Oracle TLS especially needs real endpoint verification. Driver licenses/notices are copied into artifact-specific `META-INF/dependency-notices/` before shading (including Microsoft MIT from its13.4 source tag); dependencies retain their own licensing (MySQL GPLv2 with Universal FOSS Exception, PostgreSQL BSD, Microsoft MIT, Oracle FUTC).

## MongoDB and Redis interface

Both engines reuse cwd-only `.env.db`, key discovery, offline config validation, strict UTF-8 input, sanitized errors and the bounded JSON row envelope. Input is exactly one JSON object. Duplicate keys, trailing objects, unknown fields, nesting beyond 32, unsupported operations and executable code are rejected **before connection**. SQL input and driver paths are unchanged. No JavaScript, Lua, shell syntax, command passthrough or batch execution.

Configuration:

| Engine | Required key mappings with default `--auth password` | Optional mappings | Defaults |
|---|---|---|---|
| MongoDB | host, database, user, password; explicit `--mongo-server-version` | port, auth-database | 27017; auth database = database |
| Redis | host, database, password | port, user | 6379; database must be explicit numeric index 0..65535 |

MongoDB selection is deterministic **before connection**: `--mongo-server-version MAJOR.MINOR[.PATCH]` is mandatory for queries and `--check-config`; absent version returns `MONGODB_TARGET`, malformed values return `ARGUMENTS`, and this option is refused for other engines. The version is a user-declared target, not a claim that the CLI queried/verified the server. No automatic detection, fallback or replay.

| Declared target | Profile | Pinned MongoDB sync/core/BSON | Packaging |
|---|---|---|---|
| Below 4.2, including 3.4/3.6/4.0 | legacy | 4.7.2 | Relocated `dev.datadebug.mongo.legacy.com.mongodb` and `dev.datadebug.mongo.legacy.org.bson` |
| 4.2 and later, including 6/7/8 | modern | 5.13.0 | Standard `com.mongodb` and `org.bson` namespaces |

`--drivers` lists both profile/version pairs. Successful `--check-config` and MongoDB operation results add `mongoTargetVersion` and `mongoDriver: {profile, version}`. SQL/Redis output is unchanged. A mismatched declaration fails through the selected driver with sanitized errors; never try the other profile automatically. Older/future targets may be attempted best effort using the same rule, without inventing vendor support for those versions.

The legacy module shades its entire sync/core/BSON dependency set before the application compiles; optional dependency propagation prevents Maven from substituting modern artifacts for legacy internals. No reflection or runtime classloader/download is involved. The application compiles `Mongo.java` against the modern driver and generates `LegacyMongo.java` from that same source with only class/import namespace substitutions, so allowlists, auth/TLS/timeouts and operation safety stay identical. Generated files remain under target and are never edited/committed. Policy changes must continue to compile/test both variants. No BSON object crosses the profile boundary: only shared CLI options, parsed JSON input and bounded text rows do.

Host accepts a DNS name/IP or bracketed IPv6; MongoDB database/auth database uses conservative ASCII identifiers. Redis's actual allowed database count remains server-defined. URLs/SRV, socket files, service/SID mappings, replica-set configuration, Cluster/Sentinel, arbitrary connection properties and client certificates are unsupported. MongoDB uses primary read preference and one seed address, with normal driver topology discovery; no automatic driver switching. `--auth none` explicitly selects an intentionally unauthenticated target and forbids user/password/auth-database mappings; never use it to bypass a failed login. Redis supports password-only AUTH and optional ACL username AUTH. Empty configured passwords are passed as supplied, without changing auth mode.

```sh
java -jar /absolute/skill-root/cli/target/data-debug.jar --check-config --engine mongodb --mongo-server-version 3.4 --host-key H --database-key D --user-key U --password-key P --auth-database-key A
printf '%s\n' '{"operation":"find","collection":"orders","filter":{"status":"pending"},"projection":{"_id":1}}' | java -jar /absolute/skill-root/cli/target/data-debug.jar --engine mongodb --mongo-server-version 8.0 --host-key H --database-key D --user-key U --password-key P
printf '%s\n' '{"operation":"get","key":"health"}' | java -jar /absolute/skill-root/cli/target/data-debug.jar --engine redis --host-key H --database-key D --password-key P
```

Transport is verified TLS by default, `--tls relaxed` keeps encryption but relaxes certificate/hostname checks, and `--tls plaintext` explicitly selects plaintext. NoSQL has no automatic TLS fallback, auth downgrade or operation retry. MongoDB sets `retryReads=false`, `retryWrites=false`; Redis never reconnects, redirects or replays. The overall worker deadline includes connect/auth/select/operation/output, with socket/driver deadlines and MongoDB server `maxTimeMS` where supported. Cancellation closes the client best effort and checks interruption before user execution; it does not prove server work stopped. MongoDB performs an internal authenticated ping before user execution; Redis AUTH/SELECT are internal connection setup. NoSQL is nontransactional: reads report `read-only-no-transaction`, writes report `acknowledged-no-rollback`, and failed/in-flight writes report `unknown`. Exact mutation approval remains a skill requirement, not a meaning of `--mode write`. Errors after an acknowledged write can retain that acknowledgment; never retry a write because output formatting failed.

MongoDB input operations:

| operation | Fields beyond operation | Behavior |
|---|---|---|
| ping, listCollections | none | Connectivity or bounded collection metadata |
| listIndexes | collection | Bounded index metadata |
| find | collection; optional filter, projection, sort objects | At most max-rows + 1 fetched; extra row detects truncation |
| count | collection; optional filter object | Exact count with maxTimeMS; not a cheap estimate |
| explain | collection; optional filter, projection, sort objects | `queryPlanner` only for bounded find; no executionStats |
| insertOne | collection, document object | Write mode only; one acknowledged insert |
| updateOne | collection, filter, update objects | Write mode only; `$set`/`$unset`/`$inc`, no upsert |
| deleteOne | collection, filter object | Write mode only; at most one document |

Collection names use conservative `[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}`. BSON Extended JSON is accepted in object fields; `$where`, `$function`, `$accumulator` and `$code` are rejected recursively. Aggregation pipelines, arbitrary runCommand, mapReduce, administrative mutations and bulk writes are unsupported. Least-privileged accounts remain necessary. Returned BSON is Extended JSON **text** in a single `value` column; 4 KiB text-cell truncation can leave incomplete document text. The driver may materialize one server-bounded BSON document (up to server limits), while retained response data is bounded. Cursor reads close early when row/output limits are reached. The limits do not bound server scan/sort cost.

Redis input operations (lowercase names):

| operation | Fields beyond operation | Behavior |
|---|---|---|
| ping, dbsize | none | Connectivity/database key count |
| info | section: server, stats or keyspace | Narrow metadata section |
| get, type, ttl, pttl, strlen, exists, hlen | key | Exact-key read |
| hget | key, field | Exact hash field read |
| lrange, zrange | key; optional nonnegative start (default 0) | End calculated as start + max-rows; extra item detects truncation |
| set | key, value string | Write mode only; overwrites value and removes any existing TTL |
| del | key | Write mode only; one key |
| hset | key, field, value string | Write mode only; one hash field |
| expire | key, positive seconds | Write mode only; changes TTL |

Keys/fields are nonempty UTF-8 strings up to 4096 characters; values may be empty but have the same cap. Single standalone RESP2 connection implemented with JDK sockets: no added Redis client dependency, pipeline, Lua, KEYS/SCAN, full hashes/sets, negative/unbounded ranges, pub/sub, transaction or arbitrary command. RESP reply parsing caps aggregate wire bytes at 1 MiB, line length at 4096 bytes, array length at max-rows + 1, nesting at 4, and rejects malformed replies. Oversized replies fail `OUTPUT_LIMIT` without command replay. Invalid UTF-8 bulk values use `[binary omitted]` rather than corrupting JSON. Bulk text cells can be truncated to 4 KiB. Raw server errors and connection values never reach stderr. Redis errors use `REDIS_ERROR`, invalid RESP `RESP_PROTOCOL`; transport/auth/timeout errors remain sanitized. NoSQL errors use `NOSQL_INPUT`, `NOSQL_READ_ONLY`, `NOSQL_EXECUTION` as applicable.

### NoSQL compatibility evidence

- Legacy MongoDB uses `org.mongodb:mongodb-driver-sync:4.7.2` (Apache 2.0), before the [4.8 removal of MongoDB 3.4 support](https://www.mongodb.com/docs/drivers/java/sync/current/reference/upgrade/). Legacy3.4 remains a compatibility target, not current vendor support. Modern MongoDB independently uses [5.13.0, released 2026-09-25](https://github.com/mongodb/mongo-java-driver/releases/tag/r5.13.0); its exact [ServerDescription constants](https://github.com/mongodb/mongo-java-driver/blob/r5.13.0/driver-core/src/main/com/mongodb/connection/ServerDescription.java) declare server4.2/wire8 minimum and wire25 maximum. This preserves the CLI's operation subset with a modern driver rather than sending modern targets through4.7.2. Future server features/types are not automatically certified by the pin.
- Unit/package tests verify both actual driver versions, namespace isolation, explicit target routing, identical security/input policies and licenses. Synthetic MongoDB wire5/7/8/25 fixtures exercise declared3.4/4.0/4.2/8.0 through the selected real driver, bounded find serialization, failed-write privacy/no replay and refusal to fall back when a modern target presents legacy wire compatibility. These are protocol fixtures, not real endpoint authentication/TLS or deployment certification.
- Redis uses JDK RESP2 for the allowlisted commands, password-only auth and optional Redis 6+ ACL username. Command availability/database counts remain server-dependent; no live Redis version range is certified. Synthetic loopback RESP fixtures verify protocol, authentication setup, range caps, malformed/oversized responses and no replay, not a real Redis deployment.
- Strict JSON parsing uses `com.fasterxml.jackson.core:jackson-databind:2.21.10` (Apache 2.0) and its pinned transitive dependencies. Vendor license/notice resources are included by the existing packaging workflow; both MongoDB profile licenses are copied explicitly from their exact source tags because the published JARs omit them. No runtime downloads.

## Kafka interface (read-only)

Kafka reuses the NoSQL path: cwd-only `.env.db`, key discovery, offline config validation, one strict JSON operation on stdin, sanitized errors and the bounded one-column row envelope. Each row is a compact JSON object as text. `--mode write` is refused for `kafka`; there is no produce, offset reset, topic/config/ACL change or other admin mutation.

| Mapping | Required with default `--auth password` | With `--auth none` |
|---|---|---|
| `--bootstrap-key` | yes: `host:port[,host:port]`, 1..16 seeds, port required, DNS name/IP or bracketed IPv6 | yes |
| `--user-key`, `--password-key` | yes, or instead `--jaas-config-key` | refused |
| `--jaas-config-key` | alternative to user/password for Spring-style `sasl.jaas.config` values | refused |
| `--sasl-mechanism-key` | optional alternative to the `--sasl-mechanism` flag (`PLAIN`, `SCRAM-SHA-256`, `SCRAM-SHA-512`, any case) | refused |
| `--truststore-path-key` | optional, `--tls verified` only: truststore file (plain or `file:` path relative to the `.env.db` directory, or Spring `classpath:` resolved under its `src/main/resources/`) | same |
| `--truststore-password-key`, `--truststore-type-key` | optional with the path; type `JKS`, `PKCS12` or `PEM` (any case, default inferred from `.p12`/`.pfx`/`.pem`/`.crt`, else `JKS`) | same |
| `--schema-registry-url-key` | optional; needed only for `getSchema` | same |
| `--schema-registry-user-info-key` or `--schema-registry-user-key` + `--schema-registry-password-key` | optional Basic auth with the URL (`user:secret` for user-info) | same |
| `--schema-registry-keystore-path-key` | optional, HTTPS registry only (`--tls verified|relaxed`): client keystore for registry mTLS, resolved like the truststore path | same |
| `--schema-registry-keystore-password-key`, `--schema-registry-key-password-key`, `--schema-registry-keystore-type-key` | optional with the keystore path; type `JKS` or `PKCS12` (default inferred from `.p12`/`.pfx`, else `JKS`); key password defaults to the store password | same |
| `--schema-registry-truststore-path-key`, `--schema-registry-truststore-password-key` | optional, `--tls verified` only: registry truststore (type inferred as for `--truststore-path-key`), independent of the Kafka truststore | same |

`--sasl-mechanism plain|scram-sha-256|scram-sha-512` (or `--sasl-mechanism-key`, never both) is mandatory with `--auth password` (queries and `--check-config`) and refused otherwise or for other engines. A `--jaas-config-key` value must be exactly `org.apache.kafka.common.security.plain.PlainLoginModule` or `...scram.ScramLoginModule` `required` with only `username="..."` and `password="..."` (any order, `\"`/`\\` escapes, optional `;`), and the module must match the mechanism; the CLI extracts those two values and rebuilds its own JAAS line, so other modules or options fail `TARGET_FORMAT` without echoing the value. No host/port/database/URL mappings, listener names, `PLAINTEXT://` URLs, arbitrary client properties, Kerberos/GSSAPI, OAUTHBEARER, mTLS keystores or Schema Registry writes/subject browsing. Credentials only enter the in-process `sasl.jaas.config` and the registry `Authorization` header.

A mapped truststore is loaded during `--check-config` and before connecting, so a missing file, wrong type or wrong password fails `TARGET_FORMAT` without echoing values; it is refused (`MAPPING`) with `--tls relaxed|plaintext`, and a password/type without a path is `MAPPING`. The Schema Registry URL must be one endpoint `https://host[:port][/path]` (or `http://` only together with `--tls plaintext`): no user info, query, fragment or comma-separated list (`TARGET_FORMAT`). Registry HTTPS follows `--schema-registry-tls verified|relaxed|plaintext` (Kafka only; defaults to `--tls`, and only the registry URL scheme, registry stores and registry HTTP depend on it) and uses the registry truststore when mapped, otherwise the Kafka truststore. A mapped registry keystore is loaded before connecting (it must hold a private key readable with the key password) and presented as the client certificate under `verified` and `relaxed`; load failures are `TARGET_FORMAT`, and keystore/truststore extras without their path, a registry store without the URL or with registry TLS `plaintext`, or a registry truststore with registry TLS `relaxed` are `MAPPING`. When the registry requests a client certificate during the handshake and the request then fails without a server-certificate error, `getSchema` returns `TLS_CLIENT_CERTIFICATE`; Kafka broker errors also map a received `bad_certificate`/`certificate_required`/`unknown_ca` alert to it. Redirects are never followed and response bodies are capped at 1 MiB.

`getSchema` without `--schema-registry-url-key` fails `MAPPING` with `"argument":"--schema-registry-url-key"`. `ARGUMENTS` errors add `"argument":"--flag"` naming the rejected flag, or `"argumentIndex":N` (0-based argv position) when the token is not a plain flag, for example several options passed as one zsh string. Option values are never echoed.

Transport follows `--tls`: `verified` uses `SASL_SSL`/`SSL` with the JVM truststore (or the mapped truststore) and HTTPS endpoint identification; `relaxed` stays encrypted with a client-scoped trust-all engine factory and no hostname check; `plaintext` uses `SASL_PLAINTEXT`/`PLAINTEXT`. No automatic downgrade. Client request/API/connection-setup timeouts equal `--timeout`, inside the same overall worker deadline; JMX reporting is disabled and logging goes to `slf4j-nop`.

| operation | Fields beyond operation | Behavior |
|---|---|---|
| ping | none | `describeCluster` cluster id |
| clusterInfo | none | One row per broker: id, host, port, rack, controller flag |
| listTopics | optional `includeInternal` boolean | Sorted topic names |
| describeTopic | topic | Per partition leader, replicas, ISR, earliest/latest offsets |
| listGroups | none | Consumer group id and state |
| describeGroup | group | Summary row (state, members, partition count) then committed/latest/lag per partition |
| peek | topic, partition, exactly one of `offset` (>= 0), `timestamp` (epoch ms >= 0) or `fromEnd` (1..10000) | Messages from that partition up to the end offset captured at start |
| getSchema | `id` (>= 1) | Read-only `GET /schemas/ids/{id}`: header row `id`, `schemaType` (default `AVRO`), `schemaLength`, `references`, `chunks`, then schema text in 1500-character `{"chunk":N,"text":...}` rows; raise `--max-rows` for long schemas |

Topic names use `[A-Za-z0-9._-]{1,249}`. All list operations fetch at most max-rows + 1 items to detect truncation. `peek` uses `assign()` with **no `group.id`**, `enable.auto.commit=false`, `auto.offset.reset=none`, `isolation.level=read_committed`, `max.poll.records` = max-rows + 1 and 1 MiB fetch caps: it never joins, rebalances or commits a consumer group. Message rows contain partition, offset, timestamp, key/value (UTF-8 text when valid, otherwise base64 with `keyEncoding`/`valueEncoding`), their byte sizes and header names only. A key/value of at least 5 bytes starting with magic byte `0x00` is reported as Confluent wire format with `valueWireFormat":"confluent"` and `valueSchemaId` (same for `key*`); a JSON Schema body after the header is returned as text with `valueEncoding":"utf8-after-confluent-header"`, otherwise the whole value stays base64. Avro/Protobuf bodies are not decoded: fetch the schema with `getSchema` and decode offline. Detection is by header shape only. Cells are still capped at 4 KiB, so long payloads are truncated and not replayable. Message payloads are sensitive data.

Error codes add `AUTHORIZATION` and `NOT_FOUND` (unknown topic/partition or group, unknown schema id; registry HTTP 401/403 map to `AUTHENTICATION`/`AUTHORIZATION`) to the shared `AUTHENTICATION`, `CONNECTION`, `TLS_CERTIFICATE`, `TLS_HOSTNAME`, `TLS_CLIENT_CERTIFICATE`, `TIMEOUT` and `NOSQL_EXECUTION`. `TLS_HOSTNAME` (shared by every engine) means the certificate validated but does not name the host in the mapped endpoint, for example a short host name against a certificate issued for the FQDN; `TLS_CERTIFICATE` covers the remaining certificate failures such as an untrusted chain. A reachable bootstrap that advertises unreachable listener addresses usually surfaces as `TIMEOUT`.

```sh
java -jar /absolute/skill-root/cli/target/data-debug.jar --check-config --engine kafka --sasl-mechanism scram-sha-512 --bootstrap-key KAFKA_BOOTSTRAP --user-key KAFKA_USER --password-key KAFKA_PASSWORD
printf '%s\n' '{"operation":"describeGroup","group":"orders-service"}' | java -jar /absolute/skill-root/cli/target/data-debug.jar --engine kafka --sasl-mechanism scram-sha-512 --bootstrap-key KAFKA_BOOTSTRAP --user-key KAFKA_USER --password-key KAFKA_PASSWORD
printf '%s\n' '{"operation":"peek","topic":"orders","partition":0,"fromEnd":5}' | java -jar /absolute/skill-root/cli/target/data-debug.jar --engine kafka --sasl-mechanism scram-sha-512 --bootstrap-key KAFKA_BOOTSTRAP --user-key KAFKA_USER --password-key KAFKA_PASSWORD --max-rows 5
```

### Kafka compatibility evidence

- Pins `org.apache.kafka:kafka-clients:4.2.2` (Apache 2.0, with runtime zstd-jni and snappy-java compression codecs) and `org.slf4j:slf4j-nop:1.7.36` (MIT). 4.2.2 is the first release that fixes GHSA-ppj6-m59w-vr92 and GHSA-7xcv-9qfj-9q57. Kafka clients 4.x officially support brokers 2.1 and newer only. `--drivers` reports `"kafka":"4.2.2"`.
- Local brokers (2027-01-01, macOS ARM, single node, synthetic data): clients 3.9.2 and 4.2.2 returned the same results for every broker operation on brokers 4.2.2, 3.9.2, 2.1.1 and 2.0.1, except that `describeGroup` for an unknown group on broker 4.2.2 now fails `NOT_FOUND` instead of returning a `Dead` row; older brokers still return `Dead`. On 4.2.2 and 3.9.2, `peek` read uncompressed, gzip, snappy, lz4 and zstd records, and SCRAM-SHA-512 and PLAIN over TLS succeeded. Group offsets and snappy, lz4 and zstd were not exercised on 2.1.1 and 2.0.1.
- Real endpoint with clients 3.9.2 (2026-11-02): a 3-broker Confluent UAT cluster with SASL over TLS and an application-specific truststore, mapped through `--jaas-config-key`/`--sasl-mechanism-key`. `verified` failed with `TLS_CERTIFICATE` (truststore not in the JVM); `relaxed` succeeded for `ping`, `clusterInfo`, `listTopics` (2650 topics), `describeTopic`, `listGroups`, `describeGroup` and `peek`. A follow-up run of the same cluster with the application truststore mapped through `--truststore-path-key`/`--truststore-password-key`/`--truststore-type-key` succeeded `ping` under `verified` (`verified-encrypted`), and `peek` reported `valueWireFormat":"confluent"` with `valueSchemaId` on a Confluent Protobuf record while plain JSON records carried no wire fields. A later run (2026-11-02) against a Confluent UAT Schema Registry that requires a client certificate succeeded `getSchema` for two Protobuf ids under `--tls relaxed` with only the registry keystore mapped; under `--tls verified` with the registry keystore and registry truststore mapped it failed `TLS_CERTIFICATE` A retest with `TLS_HOSTNAME` available returned `TLS_CERTIFICATE`: the registry certificate names both the short host and the FQDN and is issued by the brokers' CA, which the mapped registry truststore file did not contain; mapping the Kafka truststore keys with the registry keystore under `verified` succeeded (`verified-encrypted`, Protobuf schema returned).
- Unit tests use Kafka's own `MockAdminClient` (test-jar, test scope only) and `MockConsumer`: argument/mapping rules, input rejection before connection, consumer properties without `group.id`, bounded peek with truncation and base64, lag rows and sanitized error codes. Packaged tests check `--check-config` (including JAAS mapping) and `--drivers`.

## Verification

```sh
mvn -f data-debug/cli/pom.xml clean verify
git diff --check
```

Core/JDBC/NoSQL unit tests use literal temporary fixtures, injected JDBC/client boundaries and synthetic loopback RESP and MongoDB wire servers. Packaged tests run the actual shaded JAR from a different cwd, check privacy/error JSON, four driver services and Java17 bytecode. Packaged checks also validate both NoSQL configurations and include both isolated MongoDB drivers and the JSON parser. No agent reads a real `.env.db`; no live database writes, Docker pull/build or production connection is part of repository checks.
