package dev.datadebug;

import java.util.*;

final class Options {
    static final Set<String> FIELDS = Set.of("host", "port", "database", "user", "password", "service", "sid", "url", "auth-database", "bootstrap", "jaas-config", "sasl-mechanism",
        "truststore-path", "truststore-password", "truststore-type", "schema-registry-url", "schema-registry-user", "schema-registry-password", "schema-registry-user-info",
        "schema-registry-keystore-path", "schema-registry-keystore-password", "schema-registry-key-password", "schema-registry-keystore-type", "schema-registry-truststore-path", "schema-registry-truststore-password");
    /** Mapping fields only NoSQL engines accept; SQL resolution refuses them. */
    static final Set<String> NOSQL_ONLY = Set.of("auth-database", "bootstrap", "jaas-config", "sasl-mechanism",
        "truststore-path", "truststore-password", "truststore-type", "schema-registry-url", "schema-registry-user", "schema-registry-password", "schema-registry-user-info",
        "schema-registry-keystore-path", "schema-registry-keystore-password", "schema-registry-key-password", "schema-registry-keystore-type", "schema-registry-truststore-path", "schema-registry-truststore-password");
    final Map<String, String> keys = new TreeMap<>();
    String engine, command = "query", mode = "read", tls = "verified", auth = "password";
    String mongoServerVersion, saslMechanism;
    /** Schema Registry transport; defaults to --tls. */
    String registryTls;
    boolean legacySha1;
    /** Directory holding .env.db; relative Kafka truststore paths resolve against it. */
    java.nio.file.Path cwd = java.nio.file.Path.of("");
    Kafka.TrustStore trustStore;
    Kafka.Registry registry;
    int rows = 100, timeout = 10;

    static Options parse(String[] args) throws Failure {
        Options o = new Options();
        if (args.length == 0) { o.command = "help"; return o; }
        Set<String> seen = new HashSet<>();
        for (int i = 0; i < args.length; i++) {
            String a = args[i]; int at = i;
            try {
            if (!seen.add(a)) throw new Failure("ARGUMENTS");
            if (Set.of("--help", "--version", "--list-keys", "--check-config", "--drivers").contains(a)) {
                if (!o.command.equals("query")) throw new Failure("ARGUMENTS");
                o.command = a.substring(2); continue;
            }
            if (++i == args.length) throw new Failure("ARGUMENTS");
            String v = args[i];
            if (a.startsWith("--") && a.endsWith("-key")) {
                String f = a.substring(2, a.length() - 4);
                if (!FIELDS.contains(f) || !v.matches("[A-Za-z_][A-Za-z0-9_]{0,127}")) throw new Failure("ARGUMENTS");
                o.keys.put(f, v);
            } else switch (a) {
                case "--engine" -> o.engine = v;
                case "--mode" -> o.mode = v;
                case "--tls" -> o.tls = v;
                case "--auth" -> o.auth = v;
                case "--mongo-server-version" -> o.mongoServerVersion = v;
                case "--sasl-mechanism" -> o.saslMechanism = v;
                case "--schema-registry-tls" -> o.registryTls = v;
                case "--tls-signatures" -> { if (!Set.of("default", "legacy-sha1").contains(v)) throw new Failure("ARGUMENTS"); o.legacySha1 = v.equals("legacy-sha1"); }
                case "--max-rows" -> o.rows = number(v, 10000);
                case "--timeout" -> o.timeout = number(v, 300);
                default -> throw new Failure("ARGUMENTS");
            }
            } catch (Failure e) { throw e.at(a, at); }
        }
        if (o.engine != null && !Set.of("postgresql", "mysql", "sqlserver", "oracle", "mongodb", "redis", "kafka").contains(o.engine)) throw new Failure("ARGUMENTS").at("--engine", -1);
        if (!Set.of("password", "none").contains(o.auth) || (!o.noSql() && seen.contains("--auth"))) throw new Failure("ARGUMENTS").at("--auth", -1);
        if (!Set.of("read", "write").contains(o.mode)) throw new Failure("ARGUMENTS").at("--mode", -1);
        if (!Set.of("verified", "relaxed", "plaintext").contains(o.tls)) throw new Failure("ARGUMENTS").at("--tls", -1);
        if (o.registryTls != null && (!"kafka".equals(o.engine) || !Set.of("verified", "relaxed", "plaintext").contains(o.registryTls))) throw new Failure("ARGUMENTS").at("--schema-registry-tls", -1);
        // Only old SQL Server hosts (Windows Server 2012 R2 Schannel) need SHA-1 handshake signatures.
        if (o.legacySha1 && !"sqlserver".equals(o.engine)) throw new Failure("ARGUMENTS").at("--tls-signatures", -1);
        Kafka.validate(o);
        if (o.mongoServerVersion != null) {
            if (!"mongodb".equals(o.engine)) throw new Failure("ARGUMENTS").at("--mongo-server-version", -1);
            MongoDrivers.select(o);
        }
        return o;
    }
    static int number(String v, int maximum) throws Failure {
        try { int n = Integer.parseInt(v); if (n > 0 && n <= maximum) return n; }
        catch (NumberFormatException ignored) { }
        throw new Failure("ARGUMENTS");
    }
    Map<String, String> resolve(Config c) throws Failure {
        if (noSql()) return NoSql.targetFields(this, c);
        if (!Collections.disjoint(keys.keySet(), NOSQL_ONLY)) throw new Failure("MAPPING");
        if (engine == null || !keys.containsKey("user") || !keys.containsKey("password")) throw new Failure("MAPPING");
        boolean url = keys.containsKey("url");
        if (url && keys.keySet().stream().anyMatch(f -> !Set.of("url", "user", "password").contains(f))) throw new Failure("MAPPING");
        if (!url) {
            if (!keys.containsKey("host")) throw new Failure("MAPPING");
            if (engine.equals("oracle")) {
                if (keys.containsKey("database") || keys.containsKey("service") == keys.containsKey("sid")) throw new Failure("MAPPING");
            } else if (!keys.containsKey("database") || keys.containsKey("service") || keys.containsKey("sid")) throw new Failure("MAPPING");
        }
        if (new HashSet<>(keys.values()).size() != keys.size()) throw new Failure("MAPPING");
        Map<String, String> fields = new HashMap<>();
        for (var e : keys.entrySet()) fields.put(e.getKey(), c.required(e.getValue(), e.getKey().equals("password")));
        return fields;
    }
    String registryTls() { return registryTls != null ? registryTls : tls; }
    boolean noSql() { return "mongodb".equals(engine) || "redis".equals(engine) || "kafka".equals(engine); }
}
