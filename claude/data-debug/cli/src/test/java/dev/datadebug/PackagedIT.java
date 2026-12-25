package dev.datadebug;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.util.jar.*;
import static org.junit.jupiter.api.Assertions.*;

class PackagedIT {
    @TempDir Path cwd;
    record Run(int status, String out, String err) {}
    Run jar(String... args) throws Exception {
        return jarInput("",args);
    }
    Run jarInput(String input,String... args) throws Exception {
        Path jar = Path.of("target/data-debug.jar").toAbsolutePath();
        List<String> command = new ArrayList<>(List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(), "-jar", jar.toString()));
        command.addAll(List.of(args));
        Path stdout=cwd.resolve("stdout"), stderr=cwd.resolve("stderr");
        Process p=new ProcessBuilder(command).directory(cwd.toFile()).redirectOutput(stdout.toFile()).redirectError(stderr.toFile()).start();
        try(OutputStream stdin=p.getOutputStream()) { stdin.write(input.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
        if (!p.waitFor(15,TimeUnit.SECONDS)) { p.destroyForcibly(); fail("Packaged invocation timed out"); }
        return new Run(p.exitValue(), Files.readString(stdout), Files.readString(stderr));
    }
    @Test void packagedHelpAndDiscoveryFromDifferentCwd() throws Exception {
        for(String[] args:new String[][]{{},{"--help"},{"--version"}}) assertEquals(0,jar(args).status());
        Run drivers=jar("--drivers"); assertEquals(0,drivers.status()); assertEquals("",drivers.err());
        for(String driver:List.of("org.postgresql.Driver","oracle.jdbc.OracleDriver","com.mysql.cj.jdbc.Driver","com.microsoft.sqlserver.jdbc.SQLServerDriver")) assertTrue(drivers.out().contains(driver));
        assertTrue(drivers.out().contains("legacy"));assertTrue(drivers.out().contains("4.7.2"));assertTrue(drivers.out().contains("modern"));assertTrue(drivers.out().contains("5.13.0"));assertTrue(drivers.out().contains("\"kafka\":\"3.9.2\""));
        Files.writeString(cwd.resolve(".env.db"), "HOST=localhost\nDATABASE=sample\nUSER=user\nPASSWORD=SENTINEL\n");
        Run keys=jar("--list-keys");assertEquals(0,keys.status());assertEquals("{\"keys\":[\"DATABASE\",\"HOST\",\"PASSWORD\",\"USER\"],\"duplicateKeys\":[]}\n",keys.out());
        Run config=jar("--check-config","--engine","postgresql","--host-key","HOST","--database-key","DATABASE","--user-key","USER","--password-key","PASSWORD");
        assertEquals(0,config.status());assertEquals("{\"valid\":true,\"engine\":\"postgresql\"}\n",config.out());
        assertFalse((keys.out()+keys.err()+config.out()+config.err()).contains("SENTINEL"));
    }
    @Test void packagedErrorsArePrivateAndNoConnectionOnBadSql() throws Exception {
        Files.writeString(cwd.resolve(".env.db"), "PASSWORD='SENTINEL\n");
        Run bad=jar("--list-keys");assertEquals(2,bad.status());assertEquals("",bad.out());assertTrue(bad.err().contains("CONFIG_SYNTAX"));assertFalse(bad.err().contains("SENTINEL"));
        Files.writeString(cwd.resolve(".env.db"), "HOST=localhost\nDB=sample\nU=user\nP=SENTINEL\n");
        Run empty=jar("--engine","postgresql","--host-key","HOST","--database-key","DB","--user-key","U","--password-key","P");
        assertEquals(2,empty.status());assertTrue(empty.err().contains("SQL_EMPTY"));assertFalse(empty.err().contains("SENTINEL"));
        Files.writeString(cwd.resolve(".env.db"), "HOST=localhost\nHOST=localhost\nDB=sample\nU=user\nP=SENTINEL\n");
        Run duplicate=jar("--check-config","--engine","postgresql","--host-key","HOST","--database-key","DB","--user-key","U","--password-key","P");
        assertEquals(2,duplicate.status());assertTrue(duplicate.err().contains("DUPLICATE_KEY"));assertFalse(duplicate.err().contains("SENTINEL"));
    }
    @Test void packagedNoSqlConfigurationAndDependencies() throws Exception {
        Files.writeString(cwd.resolve(".env.db"), "HOST=localhost\nDATABASE=sample\nINDEX=0\nUSER=user\nPASSWORD=SENTINEL\nAUTHDB=admin\nBOOTSTRAP=b1:9093,b2:9093\n");
        Run mongo=jar("--check-config","--engine","mongodb","--mongo-server-version","3.4","--host-key","HOST","--database-key","DATABASE","--user-key","USER","--password-key","PASSWORD","--auth-database-key","AUTHDB");
        Run modern=jar("--check-config","--engine","mongodb","--mongo-server-version","8.0","--host-key","HOST","--database-key","DATABASE","--user-key","USER","--password-key","PASSWORD");
        assertTrue(mongo.out().contains("legacy"));assertTrue(mongo.out().contains("4.7.2"));assertTrue(modern.out().contains("modern"));assertTrue(modern.out().contains("5.13.0"));
        Run redis=jar("--check-config","--engine","redis","--host-key","HOST","--database-key","INDEX","--password-key","PASSWORD");
        Run kafka=jar("--check-config","--engine","kafka","--sasl-mechanism","scram-sha-256","--bootstrap-key","BOOTSTRAP","--user-key","USER","--password-key","PASSWORD");
        Files.writeString(cwd.resolve(".env.db"), "HOST=localhost\nDATABASE=sample\nINDEX=0\nUSER=user\nPASSWORD=SENTINEL\nAUTHDB=admin\nBOOTSTRAP=b1:9093,b2:9093\nMECH=PLAIN\nJAAS='org.apache.kafka.common.security.plain.PlainLoginModule required username=\"u\" password=\"SENTINEL\";'\n");
        Run jaas=jar("--check-config","--engine","kafka","--sasl-mechanism-key","MECH","--bootstrap-key","BOOTSTRAP","--jaas-config-key","JAAS");
        for(Run result:List.of(mongo,modern,redis,kafka,jaas)) { assertEquals(0,result.status());assertEquals("",result.err());assertTrue(result.out().contains("\"valid\":true"));assertFalse(result.out().contains("SENTINEL")); }
        Run empty=jar("--engine","mongodb","--mongo-server-version","3.4","--host-key","HOST","--database-key","DATABASE","--user-key","USER","--password-key","PASSWORD");
        assertEquals(2,empty.status());assertTrue(empty.err().contains("NOSQL_INPUT"));assertFalse(empty.err().contains("SENTINEL"));
        try(JarFile jar=new JarFile("target/data-debug.jar")) {
            assertNotNull(jar.getEntry("com/mongodb/client/MongoClients.class"));
            assertNotNull(jar.getEntry("dev/datadebug/mongo/legacy/com/mongodb/client/MongoClients.class"));
            assertNotNull(jar.getEntry("dev/datadebug/mongo/legacy/org/bson/BsonDocument.class"));
            assertNotNull(jar.getEntry("org/bson/BsonDocument.class"));
            assertNotNull(jar.getEntry("dev/datadebug/LegacyMongo.class"));
            assertNotNull(jar.getEntry("com/fasterxml/jackson/databind/ObjectMapper.class"));
            assertNotNull(jar.getEntry("META-INF/dependency-notices/mongodb/LICENSE"));
            assertNotNull(jar.getEntry("META-INF/dependency-notices/mongodb-modern/LICENSE"));
            assertNotNull(jar.getEntry("META-INF/dependency-notices/jackson-databind-2.21.10-jar/META-INF/LICENSE"));
        }
    }
    @Test void packagedJarExecutesBothMongoProfilesFromDifferentCwd() throws Exception {
        for(String version:List.of("3.4","8.0")) try(MongoWireTest.Fixture fixture=new MongoWireTest.Fixture(version.equals("3.4")?5:25)) {
            Files.writeString(cwd.resolve(".env.db"),"H="+fixture.listener.getInetAddress().getHostAddress()+"\nPORT="+fixture.listener.getLocalPort()+"\nD=sample\nPRIVATE=SENTINEL\n");
            Run result=jarInput("{\"operation\":\"find\",\"collection\":\"orders\"}","--engine","mongodb","--mongo-server-version",version,"--host-key","H","--port-key","PORT","--database-key","D","--auth","none","--tls","plaintext","--max-rows","1","--timeout","3");
            assertEquals(0,result.status(),result.err());assertEquals("",result.err());assertEquals(1,fixture.finds.get());assertTrue(result.out().contains("\"truncated\":true"));assertTrue(result.out().contains(version.equals("3.4")?"4.7.2":"5.13.0"));assertFalse((result.out()+result.err()).contains("SENTINEL"));
        }
    }
    @Test void packageResourcesAndJava17Bytecode() throws Exception {
        try(JarFile jar=new JarFile("target/data-debug.jar")) {
            assertEquals("dev.datadebug.Main",jar.getManifest().getMainAttributes().getValue("Main-Class"));
            assertNotNull(jar.getEntry("META-INF/services/java.sql.Driver"));
            for(String cls:jar.stream().map(JarEntry::getName).filter(n -> n.endsWith(".class") && !n.startsWith("META-INF/versions/")).toList()) {
                try(DataInputStream in=new DataInputStream(jar.getInputStream(jar.getEntry(cls)))) {
                    assertEquals(0xCAFEBABE,in.readInt());in.readUnsignedShort();assertTrue(in.readUnsignedShort()<=61,cls);
                }
            }
            for (String notice : List.of("microsoft/LICENSE", "postgresql-42.7.13-jar/META-INF/LICENSE", "mysql-connector-j-9.7.0-jar/LICENSE", "ojdbc17-23.26.3.0.0-jar/META-INF/license.txt")) assertNotNull(jar.getEntry("META-INF/dependency-notices/" + notice), notice);
            assertFalse(jar.stream().anyMatch(e->e.getName().endsWith(".SF") || e.getName().endsWith(".RSA")));
        }
    }
}
