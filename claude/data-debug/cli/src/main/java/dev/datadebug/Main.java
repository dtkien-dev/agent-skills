package dev.datadebug;

import java.io.*;
import java.nio.file.Path;
import java.util.logging.*;

public final class Main {
    private Main() {}
    public static void main(String[] args) {
        // Drivers must not publish raw connection values through JUL or inherited log handlers.
        LogManager.getLogManager().reset();
        Logger.getLogger("").setLevel(Level.OFF);
        int status = run(args, Path.of(""), System.in, System.out, System.err);
        if (status != 0) System.exit(status);
    }
    static int run(String[] args, Path cwd, InputStream in, PrintStream out, PrintStream err) {
        try {
            Options o = Options.parse(args);
            o.cwd = cwd;
            if (o.command.equals("help")) {
                out.println("Data Debug: java -jar /absolute/skill/cli/target/data-debug.jar [options]\n" +
                    "--help | --version | --list-keys | --check-config | --drivers\n" +
                    "--engine postgresql|mysql|oracle|sqlserver|mongodb|redis|kafka\n" +
                    "--host-key NAME [--port-key NAME] --database-key NAME\n" +
                    "Oracle: --service-key NAME or --sid-key NAME instead of --database-key\n" +
                    "Alternatively: --url-key NAME (restricted endpoint-only JDBC URL)\n" +
                    "--user-key NAME --password-key NAME\n" +
                    "NoSQL: host/database keys; MongoDB --auth-database-key optional; Redis user optional\n" +
                    "NoSQL --auth password (default) | none (explicit unauthenticated target)\n" +
                    "Kafka (read-only): --bootstrap-key NAME (host:port[,host:port]) --user-key NAME --password-key NAME --sasl-mechanism plain|scram-sha-256|scram-sha-512\n" +
                    "Kafka TLS: optional --truststore-path-key NAME [--truststore-password-key NAME] [--truststore-type-key NAME] with --tls verified\n" +
                    "Kafka Schema Registry: --schema-registry-url-key NAME [--schema-registry-user-info-key NAME | --schema-registry-user-key NAME --schema-registry-password-key NAME]\n" +
                    "Kafka alternatives: --jaas-config-key NAME (Plain/Scram LoginModule username/password only) instead of user/password; --sasl-mechanism-key NAME instead of the flag\n" +
                    "MongoDB requires --mongo-server-version MAJOR.MINOR[.PATCH] (legacy below 4.2, modern otherwise)\n" +
                    "--mode read|write --tls verified|relaxed|plaintext --max-rows 1..10000 --timeout 1..300\n" +
                    "SQL Server: --tls-signatures default|legacy-sha1 (re-allow SHA-1 TLS handshake signatures)\n" +
                    "Reads only cwd/.env.db; SQL or one NoSQL JSON operation via UTF-8 stdin. Write requires exact user approval in the skill.");
            } else if (o.command.equals("version")) out.println("data-debug 1.0.0");
            else if (o.command.equals("drivers")) {
                out.println("{\"drivers\":[" + String.join(",", java.util.ServiceLoader.load(java.sql.Driver.class)
                    .stream().map(p -> Json.quote(p.type().getName())).sorted().toList()) + "],\"mongodb\":" + MongoDrivers.catalog() + ",\"kafka\":" + Json.quote(org.apache.kafka.common.utils.AppInfoParser.getVersion()) + "}");
            } else {
                Config c = Config.load(cwd);
                if (o.command.equals("list-keys")) out.println(c.names());
                else {
                    var fields = o.resolve(c);
                    if (o.noSql()) NoSql.target(o, fields); else Adapter.target(o, fields);
                    if (o.legacySha1) Adapter.allowLegacySha1Signatures();
                    if (o.command.equals("check-config")) out.println("{\"valid\":true,\"engine\":" + Json.quote(o.engine) + MongoDrivers.metadata(o) + "}");
                    else out.println(o.noSql() ? NoSql.run(o, fields, Config.read(in)) : Execution.run(o, fields, Config.read(in), Adapter::connect));
                }
            }
            return 0;
        } catch (Failure e) { err.println(e.json()); return 2;
        } catch (Exception | LinkageError e) { err.println("{\"error\":\"IO_OR_DRIVER\"}"); return 2; }
    }
}
