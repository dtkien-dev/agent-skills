package dev.datadebug;

import org.apache.kafka.clients.admin.*;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.*;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.atomic.*;
import static org.junit.jupiter.api.Assertions.*;

class KafkaTest {
    static Options options(String... extra) throws Failure {
        List<String> args=new ArrayList<>(List.of("--engine","kafka","--sasl-mechanism","scram-sha-512"));
        args.addAll(List.of(extra));return Options.parse(args.toArray(String[]::new));
    }
    static Map<String,String> fields() { return Map.of("bootstrap","b1:9093, b2:9093","user","user","password","SEN\"TINEL"); }
    static final Node N1=new Node(0,"b1",9093), N2=new Node(1,"b2",9093);

    @Test void argumentsAreReadOnlyAndExplicit() throws Exception {
        assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--check-config"}));
        assertThrows(Failure.class,()->options("--mode","write"));
        assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--sasl-mechanism","gssapi"}));
        assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","redis","--sasl-mechanism","plain"}));
        assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--auth","none","--sasl-mechanism","plain"}));
        assertNotNull(Options.parse(new String[]{"--engine","kafka","--auth","none","--check-config"}));
        Options pg=Options.parse(new String[]{"--engine","postgresql","--host-key","H","--database-key","D","--user-key","U","--password-key","P","--bootstrap-key","B"});
        assertEquals("MAPPING",assertThrows(Failure.class,()->pg.resolve(Config.parse("H=h\nD=d\nU=u\nP=p\nB=b:1"))).code);
    }
    @Test void mappingAndBootstrapFormat() throws Exception {
        Config c=Config.parse("B=b1:9093,b2:9093\nU=user\nP=SENTINEL\nH=host\n");
        Options o=options("--bootstrap-key","B","--user-key","U","--password-key","P");
        assertEquals("SENTINEL",o.resolve(c).get("password"));
        NoSql.Target t=NoSql.target(o,o.resolve(c));
        assertEquals("b1:9093,b2:9093",t.host());assertFalse(t.toString().contains("SENTINEL"));
        o.keys.put("host","H");assertThrows(Failure.class,()->o.resolve(c));o.keys.remove("host");
        o.keys.remove("user");assertThrows(Failure.class,()->o.resolve(c));
        for(String bad:List.of("b1","b1:0","b1:70000","PLAINTEXT://b1:9093","b1:9093?x=1","b1:9093,","","b 1:9093"))
            assertEquals("TARGET_FORMAT",assertThrows(Failure.class,()->Kafka.bootstrap(bad)).code);
        assertEquals("[::1]:9092",Kafka.bootstrap("[::1]:9092"));
    }
    @Test void jaasConfigAndMechanismKeys() throws Exception {
        String scram="org.apache.kafka.common.security.scram.ScramLoginModule required password=\"p\\\"SENTINEL\" username=\"svc\";";
        Config c=Config.parse("B=b1:9093\nM=SCRAM-SHA-512\nJ='"+scram+"'\nU=u\nP=p\n");
        Options o=Options.parse(new String[]{"--engine","kafka","--check-config","--bootstrap-key","B","--jaas-config-key","J","--sasl-mechanism-key","M"});
        NoSql.Target t=NoSql.target(o,o.resolve(c));
        assertEquals("svc",t.user());assertEquals("p\"SENTINEL",t.password());assertEquals("scram-sha-512",o.saslMechanism);
        assertTrue(new Kafka(o,t).common().get("sasl.jaas.config").toString().startsWith("org.apache.kafka.common.security.scram.ScramLoginModule required username=\"svc\""));
        assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--sasl-mechanism","plain","--sasl-mechanism-key","M"}));
        Options both=Options.parse(new String[]{"--engine","kafka","--bootstrap-key","B","--jaas-config-key","J","--user-key","U","--password-key","P","--sasl-mechanism-key","M"});
        assertEquals("MAPPING",assertThrows(Failure.class,()->both.resolve(c)).code);
        Options redis=Options.parse(new String[]{"--engine","redis","--host-key","B","--database-key","M","--password-key","P","--jaas-config-key","J"});
        assertEquals("MAPPING",assertThrows(Failure.class,()->redis.resolve(c)).code);
        for(String[] bad:new String[][]{{"PLAIN",scram},{"SCRAM-SHA-512","com.evil.LoginModule required username=\"a\" password=\"SENTINEL\";"},
                {"SCRAM-SHA-512",scram.replace(";"," tokenauth=\"true\";")},{"SCRAM-SHA-512","org.apache.kafka.common.security.scram.ScramLoginModule required username=\"a\";"},{"GSSAPI",scram}}) {
            Map<String,String> f=Map.of("bootstrap","b1:9093","sasl-mechanism",bad[0],"jaas-config",bad[1]);
            Failure e=assertThrows(Failure.class,()->NoSql.target(o,f));assertEquals("TARGET_FORMAT",e.code);assertFalse(e.json().contains("SENTINEL"));
        }
    }
    @Test void invalidRequestsNeverConnect() throws Exception {
        AtomicInteger opens=new AtomicInteger();
        for(String input:List.of("{\"operation\":\"produce\",\"topic\":\"t\"}","{\"operation\":\"deleteTopic\",\"topic\":\"t\"}","{\"operation\":\"peek\",\"topic\":\"t\",\"partition\":0}",
                "{\"operation\":\"peek\",\"topic\":\"t\",\"partition\":0,\"offset\":1,\"fromEnd\":1}","{\"operation\":\"peek\",\"topic\":\"t\",\"partition\":0,\"offset\":-1}",
                "{\"operation\":\"peek\",\"topic\":\"t/x\",\"partition\":0,\"offset\":0}","{\"operation\":\"peek\",\"topic\":\"t\",\"partition\":0,\"fromEnd\":0}",
                "{\"operation\":\"describeTopic\",\"topic\":\"t\",\"config\":{}}","{\"operation\":\"ping\",\"password\":\"SENTINEL\"}")) {
            Failure f=assertThrows(Failure.class,()->NoSql.run(options(),fields(),input,(o,t)->{opens.incrementAndGet();throw new IllegalStateException("SENTINEL");}));
            assertFalse(f.json().contains("SENTINEL"));
        }
        assertEquals(0,opens.get());
    }
    @Test void clientPropertiesNeverJoinAGroupOrCommit() throws Exception {
        Options o=options();Kafka k=new Kafka(o,NoSql.target(o,fields()));
        Properties c=k.consumerProperties();
        assertFalse(c.containsKey("group.id"));assertEquals("",c.get("metric.reporters"));assertEquals("false",c.get("enable.auto.commit"));assertEquals("read_committed",c.get("isolation.level"));
        assertEquals("SASL_SSL",c.get("security.protocol"));assertEquals("SCRAM-SHA-512",c.get("sasl.mechanism"));assertEquals("https",c.get("ssl.endpoint.identification.algorithm"));
        assertTrue(c.get("sasl.jaas.config").toString().contains("password=\"SEN\\\"TINEL\""));
        o.tls="relaxed";assertEquals(Kafka.RelaxedEngineFactory.class.getName(),new Kafka(o,NoSql.target(o,fields())).common().get("ssl.engine.factory.class"));
        assertNotNull(new Kafka.RelaxedEngineFactory().createClientSslEngine("b1",9093,""));
        Options none=Options.parse(new String[]{"--engine","kafka","--auth","none","--tls","plaintext"});
        Properties p=new Kafka(none,NoSql.target(none,Map.of("bootstrap","b1:9092"))).common();
        assertEquals("PLAINTEXT",p.get("security.protocol"));assertFalse(p.containsKey("sasl.jaas.config"));
    }
    static Kafka.Clients clients(Admin admin,Consumer<byte[],byte[]> consumer,List<Properties> seen) {
        return new Kafka.Clients() {
            public Admin admin(Properties p) { seen.add(p);return admin; }
            public Consumer<byte[],byte[]> consumer(Properties p) { seen.add(p);return consumer; }
        };
    }
    static MockAdminClient admin() {
        MockAdminClient a=new MockAdminClient(List.of(N1,N2),N1);
        a.addTopic(false,"orders",List.of(new TopicPartitionInfo(0,N1,List.of(N1,N2),List.of(N1)),new TopicPartitionInfo(1,N2,List.of(N2),List.of(N2))),Map.of());
        a.addTopic(false,"audit",List.of(new TopicPartitionInfo(0,N1,List.of(N1),List.of(N1))),Map.of());
        a.updateBeginningOffsets(Map.of(new TopicPartition("orders",0),2L,new TopicPartition("orders",1),0L));
        a.updateEndOffsets(Map.of(new TopicPartition("orders",0),10L,new TopicPartition("orders",1),3L));
        return a;
    }
    static String run(Options o,String input,Kafka.Clients clients) throws Failure {
        return NoSql.run(o,fields(),input,(opts,t)->new Kafka(opts,t,clients));
    }
    @Test void adminMetadataIsBounded() throws Exception {
        List<Properties> seen=new ArrayList<>();Kafka.Clients cl=clients(admin(),null,seen);
        assertTrue(run(options(),"{\"operation\":\"ping\"}",cl).contains("clusterId"));
        String nodes=run(options(),"{\"operation\":\"clusterInfo\"}",cl);
        assertTrue(nodes.contains("\\\"controller\\\":true"));assertTrue(nodes.contains("\"rowCount\":2"));
        String topics=run(options("--max-rows","1"),"{\"operation\":\"listTopics\"}",cl);
        assertTrue(topics.contains("[\"audit\"]"));assertTrue(topics.contains("\"truncated\":true"));
        String d=run(options(),"{\"operation\":\"describeTopic\",\"topic\":\"orders\"}",cl);
        assertTrue(d.contains("\\\"earliest\\\":2,\\\"latest\\\":10"));assertTrue(d.contains("\\\"isr\\\":[0]"));
        assertTrue(d.contains("\"transaction\":\"read-only-no-transaction\""));
        for(Properties p:seen) assertFalse(p.containsKey("group.id"));
        assertFalse(run(options(),"{\"operation\":\"ping\"}",cl).contains("SENTINEL"));
    }
    @Test void groupLagRows() {
        TopicPartition a=new TopicPartition("orders",0), b=new TopicPartition("orders",1);
        List<String> rows=Kafka.lagRows(List.of(a,b),Map.of(a,new OffsetAndMetadata(7)),Map.of(a,10L,b,3L));
        assertEquals("{\"topic\":\"orders\",\"partition\":0,\"committed\":7,\"latest\":10,\"lag\":3}",rows.get(0));
        assertEquals("{\"topic\":\"orders\",\"partition\":1,\"committed\":null,\"latest\":3,\"lag\":null}",rows.get(1));
    }
    @Test void peekAssignsWithoutCommitAndStopsAtBounds() throws Exception {
        TopicPartition tp=new TopicPartition("orders",0);
        MockConsumer<byte[],byte[]> consumer=new MockConsumer<>(OffsetResetStrategy.NONE);
        consumer.updateBeginningOffsets(Map.of(tp,0L));consumer.updateEndOffsets(Map.of(tp,5L));
        consumer.schedulePollTask(()->{
            for(long i=0;i<5;i++) consumer.addRecord(new ConsumerRecord<>("orders",0,i,("k"+i).getBytes(StandardCharsets.UTF_8),i==4?new byte[]{(byte)0xff,0}:("v"+i).getBytes(StandardCharsets.UTF_8)));
        });
        List<Properties> seen=new ArrayList<>();
        String out=run(options("--max-rows","2"),"{\"operation\":\"peek\",\"topic\":\"orders\",\"partition\":0,\"fromEnd\":3}",clients(admin(),consumer,seen));
        assertTrue(out.contains("\\\"offset\\\":2"));assertTrue(out.contains("\\\"offset\\\":3"));assertFalse(out.contains("\\\"offset\\\":1,"));
        assertTrue(out.contains("\"truncated\":true"));
        assertEquals(Set.of(tp),consumer.assignment());assertTrue(consumer.subscription().isEmpty());
        assertTrue(consumer.closed());
        for(Properties p:seen) assertFalse(p.containsKey("group.id"));
        String binary=Kafka.message(new ConsumerRecord<>("orders",0,4,null,new byte[]{(byte)0xff,0}));
        assertTrue(binary.contains("\"valueEncoding\":\"base64\""));assertTrue(binary.contains("\"key\":null"));
    }
    @Test void errorCodesAreSanitized() {
        assertEquals("AUTHENTICATION",Kafka.errorCode(new org.apache.kafka.common.errors.SaslAuthenticationException("SENTINEL")));
        assertEquals("AUTHORIZATION",Kafka.errorCode(new org.apache.kafka.common.errors.TopicAuthorizationException("SENTINEL")));
        assertEquals("TIMEOUT",Kafka.errorCode(new org.apache.kafka.common.errors.TimeoutException("SENTINEL")));
        assertEquals("NOT_FOUND",Kafka.errorCode(new org.apache.kafka.common.errors.UnknownTopicOrPartitionException("SENTINEL")));
        assertEquals("TLS_CERTIFICATE",Kafka.errorCode(new org.apache.kafka.common.errors.SslAuthenticationException("x",new java.security.cert.CertificateException("SENTINEL"))));
        assertEquals("TLS_HOSTNAME",Kafka.errorCode(new javax.net.ssl.SSLException("x",new java.security.cert.CertificateException("No name matching sr.example found"))));
        assertEquals("TLS_HOSTNAME",Kafka.errorCode(new javax.net.ssl.SSLException("x",new java.security.cert.CertificateException("No subject alternative names matching IP address 127.0.0.1 found"))));
        assertEquals("TLS_CERTIFICATE",Kafka.errorCode(new javax.net.ssl.SSLException("PKIX path building failed",new java.security.cert.CertPathBuilderException("x"))));
    }

    @Test void argumentErrorsNameTheFlagButNeverTheValue() {
        Failure joined=assertThrows(Failure.class,()->Options.parse(new String[]{"--engine kafka --bootstrap-key SENTINEL","--tls","relaxed"}));
        assertTrue(joined.json().contains("\"argumentIndex\":0"));assertFalse(joined.json().contains("SENTINEL"));
        assertTrue(assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--bogus","SENTINEL"})).json().contains("\"argument\":\"--bogus\""));
        Failure tls=assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--tls","SENTINEL"}));
        assertTrue(tls.json().contains("\"argument\":\"--tls\""));assertFalse(tls.json().contains("SENTINEL"));
        assertTrue(assertThrows(Failure.class,()->options("--mode","write")).json().contains("\"argument\":\"--mode\""));
        assertTrue(assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","kafka","--check-config"})).json().contains("\"argument\":\"--sasl-mechanism\""));
    }
    static void keytool(java.nio.file.Path dir,String... args) throws Exception {
        List<String> cmd=new ArrayList<>(List.of(java.nio.file.Path.of(System.getProperty("java.home"),"bin","keytool").toString()));cmd.addAll(List.of(args));
        Process p=new ProcessBuilder(cmd).directory(dir.toFile()).redirectErrorStream(true).start();p.getInputStream().readAllBytes();
        assertEquals(0,p.waitFor());
    }
    @Test void truststoreMappingLoadsBeforeConnecting(@org.junit.jupiter.api.io.TempDir java.nio.file.Path dir) throws Exception {
        java.nio.file.Files.createDirectories(dir.resolve("src/main/resources/ssl"));
        keytool(dir,"-genkeypair","-keystore","src/main/resources/ssl/ca.p12","-storetype","PKCS12","-storepass","SENTINEL","-alias","ca","-dname","CN=ca","-keyalg","EC");
        keytool(dir,"-exportcert","-rfc","-keystore","src/main/resources/ssl/ca.p12","-storepass","SENTINEL","-alias","ca","-file","ca.pem");
        Config c=Config.parse("B=b1:9093\nU=u\nP=p\nT=classpath:ssl/ca.p12\nTP=SENTINEL\nTT=pkcs12\nPEM=ca.pem\nBAD=wrong\nMISSING=nope.jks\n");
        Options o=options("--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-path-key","T","--truststore-password-key","TP","--truststore-type-key","TT");o.cwd=dir;
        Properties p=new Kafka(o,NoSql.target(o,o.resolve(c))).common();
        assertEquals(dir.resolve("src/main/resources/ssl/ca.p12").toAbsolutePath().normalize().toString(),p.get("ssl.truststore.location"));
        assertEquals("PKCS12",p.get("ssl.truststore.type"));assertEquals("SENTINEL",p.get("ssl.truststore.password"));assertFalse(o.trustStore.toString().contains("SENTINEL"));
        Options pem=options("--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-path-key","PEM");pem.cwd=dir;
        Properties pp=new Kafka(pem,NoSql.target(pem,pem.resolve(c))).common();
        assertEquals("PEM",pp.get("ssl.truststore.type"));assertFalse(pp.containsKey("ssl.truststore.password"));
        Options wrong=options("--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-path-key","T","--truststore-password-key","BAD");wrong.cwd=dir;
        Failure bad=assertThrows(Failure.class,()->NoSql.target(wrong,wrong.resolve(c)));assertEquals("TARGET_FORMAT",bad.code);assertFalse(bad.json().contains("wrong"));
        Options missing=options("--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-path-key","MISSING");missing.cwd=dir;
        assertEquals("TARGET_FORMAT",assertThrows(Failure.class,()->NoSql.target(missing,missing.resolve(c))).code);
        Options relaxed=options("--tls","relaxed","--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-path-key","T");
        assertEquals("MAPPING",assertThrows(Failure.class,()->relaxed.resolve(c)).code);
        Options orphan=options("--bootstrap-key","B","--user-key","U","--password-key","P","--truststore-password-key","TP");
        assertEquals("MAPPING",assertThrows(Failure.class,()->orphan.resolve(c)).code);
    }
    @Test void schemaRegistryMappingIsEndpointOnly() throws Exception {
        Config c=Config.parse("B=b1:9093\nU=u\nP=p\nR=https://sr.example:8081/\nH=http://sr.example\nX=https://u:p@sr.example\nL=https://a,https://b\nI=key:SENTINEL\nRU=key\nRP=SENTINEL\n");
        Options o=options("--bootstrap-key","B","--user-key","U","--password-key","P","--schema-registry-url-key","R","--schema-registry-user-info-key","I");
        NoSql.target(o,o.resolve(c));
        assertEquals("https://sr.example:8081",o.registry.url());assertEquals("key",o.registry.user());assertEquals("SENTINEL",o.registry.password());assertFalse(o.registry.toString().contains("SENTINEL"));
        for(String bad:List.of("H","X","L")) {
            Options b=options("--bootstrap-key","B","--user-key","U","--password-key","P","--schema-registry-url-key",bad);
            assertEquals("TARGET_FORMAT",assertThrows(Failure.class,()->NoSql.target(b,b.resolve(c))).code,bad);
        }
        for(String[] bad:new String[][]{{"--schema-registry-user-info-key","I"},{"--schema-registry-url-key","R","--schema-registry-user-key","RU"},{"--schema-registry-url-key","R","--schema-registry-user-info-key","I","--schema-registry-user-key","RU","--schema-registry-password-key","RP"}}) {
            List<String> args=new ArrayList<>(List.of("--bootstrap-key","B","--user-key","U","--password-key","P"));args.addAll(List.of(bad));
            Options b=options(args.toArray(String[]::new));
            assertEquals("MAPPING",assertThrows(Failure.class,()->b.resolve(c)).code);
        }
        AtomicInteger opens=new AtomicInteger();
        Failure noRegistry=assertThrows(Failure.class,()->NoSql.run(options(),fields(),"{\"operation\":\"getSchema\",\"id\":1}",(x,t)->{opens.incrementAndGet();return null;}));
        assertEquals("MAPPING",noRegistry.code);assertTrue(noRegistry.json().contains("\"argument\":\"--schema-registry-url-key\""));assertEquals(0,opens.get());
    }
    @Test void getSchemaReadsTheRegistryOverLoopback() throws Exception {
        com.sun.net.httpserver.HttpServer server=com.sun.net.httpserver.HttpServer.create(new java.net.InetSocketAddress("127.0.0.1",0),0);
        List<String> seen=Collections.synchronizedList(new ArrayList<>());
        String proto="syntax = \"proto3\";\n"+"message Doc { string id = 1; }\n".repeat(200);
        server.createContext("/",ex->{
            seen.add(ex.getRequestMethod()+" "+ex.getRequestURI()+" "+ex.getRequestHeaders().getFirst("Authorization"));
            byte[] body=ex.getRequestURI().getPath().equals("/schemas/ids/6292")
                ?NoSql.JSON.writeValueAsBytes(Map.of("schemaType","PROTOBUF","schema",proto,"references",List.of(Map.of("name","common.proto","subject","common","version",3)))):new byte[0];
            ex.sendResponseHeaders(body.length==0?404:200,body.length==0?-1:body.length);ex.getResponseBody().write(body);ex.close();
        });
        server.start();
        try {
            String url="http://127.0.0.1:"+server.getAddress().getPort();
            Options o=options("--tls","plaintext","--max-rows","3","--schema-registry-url-key","R","--schema-registry-user-info-key","I");
            Map<String,String> f=new HashMap<>(fields());f.put("schema-registry-url",url);f.put("schema-registry-user-info","key:SENTINEL");
            String out=NoSql.run(o,f,"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>())));
            assertTrue(out.contains("\\\"schemaType\\\":\\\"PROTOBUF\\\""),out);assertTrue(out.contains("common.proto"));assertTrue(out.contains("syntax = "));
            assertTrue(out.contains("\"rowCount\":3"));assertTrue(out.contains("\"truncated\":true"));assertFalse(out.contains("SENTINEL"));
            assertEquals("GET /schemas/ids/6292 Basic "+Base64.getEncoder().encodeToString("key:SENTINEL".getBytes(StandardCharsets.UTF_8)),seen.get(0));
            Failure missing=assertThrows(Failure.class,()->NoSql.run(o,f,"{\"operation\":\"getSchema\",\"id\":7}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>()))));
            assertEquals("NOT_FOUND",missing.code);
        } finally { server.stop(0); }
    }
    @Test void getSchemaPresentsRegistryClientCertificate(@org.junit.jupiter.api.io.TempDir java.nio.file.Path dir) throws Exception {
        keytool(dir,"-genkeypair","-keystore","server.p12","-storetype","PKCS12","-storepass","SRVPASS","-alias","s","-dname","CN=registry","-ext","SAN=ip:127.0.0.1","-keyalg","EC");
        keytool(dir,"-exportcert","-rfc","-keystore","server.p12","-storepass","SRVPASS","-alias","s","-file","server.pem");
        keytool(dir,"-genkeypair","-keystore","client.jks","-storetype","JKS","-storepass","SENTINEL","-keypass","KEYSENTINEL","-alias","c","-dname","CN=client","-keyalg","EC");
        keytool(dir,"-exportcert","-rfc","-keystore","client.jks","-storepass","SENTINEL","-alias","c","-file","client.pem");
        keytool(dir,"-importcert","-noprompt","-keystore","clients.p12","-storetype","PKCS12","-storepass","CLIPASS","-alias","c","-file","client.pem");
        javax.net.ssl.KeyManagerFactory kmf=javax.net.ssl.KeyManagerFactory.getInstance(javax.net.ssl.KeyManagerFactory.getDefaultAlgorithm());
        java.security.KeyStore sk=java.security.KeyStore.getInstance("PKCS12");try(var in=java.nio.file.Files.newInputStream(dir.resolve("server.p12"))) { sk.load(in,"SRVPASS".toCharArray()); }kmf.init(sk,"SRVPASS".toCharArray());
        javax.net.ssl.TrustManagerFactory tmf=javax.net.ssl.TrustManagerFactory.getInstance(javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm());
        java.security.KeyStore ct=java.security.KeyStore.getInstance("PKCS12");try(var in=java.nio.file.Files.newInputStream(dir.resolve("clients.p12"))) { ct.load(in,"CLIPASS".toCharArray()); }tmf.init(ct);
        javax.net.ssl.SSLContext sctx=javax.net.ssl.SSLContext.getInstance("TLS");sctx.init(kmf.getKeyManagers(),tmf.getTrustManagers(),null);
        com.sun.net.httpserver.HttpsServer server=com.sun.net.httpserver.HttpsServer.create(new java.net.InetSocketAddress("127.0.0.1",0),0);
        server.setHttpsConfigurator(new com.sun.net.httpserver.HttpsConfigurator(sctx) {
            @Override public void configure(com.sun.net.httpserver.HttpsParameters params) { var sp=sctx.getDefaultSSLParameters();sp.setNeedClientAuth(true);params.setSSLParameters(sp); }
        });
        server.createContext("/",ex->{
            byte[] body=NoSql.JSON.writeValueAsBytes(Map.of("schemaType","PROTOBUF","schema","syntax = \"proto3\";"));
            ex.sendResponseHeaders(200,body.length);ex.getResponseBody().write(body);ex.close();
        });
        server.start();
        try {
            String url="https://127.0.0.1:"+server.getAddress().getPort();
            Config c=Config.parse("B=b1:9093\nU=u\nP=p\nR="+url+"\nKS=client.jks\nKP=SENTINEL\nKK=KEYSENTINEL\nKT=jks\nRT=server.pem\nBAD=wrong\nPEMKS=server.pem\n");
            String[] base={"--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-truststore-path-key","RT"};
            Options o=options(concat(base,"--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","KP","--schema-registry-key-password-key","KK","--schema-registry-keystore-type-key","KT"));o.cwd=dir;
            Map<String,String> f=o.resolve(c);
            String out=NoSql.run(o,f,"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>())));
            assertTrue(out.contains("PROTOBUF"),out);assertFalse(out.contains("SENTINEL"));assertFalse(o.registry.toString().contains("SENTINEL"));
            // Without the client keystore the server rejects the handshake.
            Options none=options(base);none.cwd=dir;
            Failure refused=assertThrows(Failure.class,()->NoSql.run(none,none.resolve(c),"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>()))));
            assertEquals("TLS_CLIENT_CERTIFICATE",refused.code);
            // Wrong key password, wrong store password, a PEM path, or a missing file fail before connecting without echoing values.
            for(String[] bad:new String[][]{{"--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","KP","--schema-registry-key-password-key","BAD"},
                {"--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","BAD"},{"--schema-registry-keystore-path-key","PEMKS"}}) {
                Options b=options(concat(base,bad));b.cwd=dir;
                Failure e=assertThrows(Failure.class,()->NoSql.target(b,b.resolve(c)));assertEquals("TARGET_FORMAT",e.code);assertFalse(e.json().contains("wrong"));
            }
            // Extras without a path, a registry store without a URL, plaintext, or a registry truststore under relaxed are MAPPING.
            for(String[] bad:new String[][]{{"--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-keystore-password-key","KP"},
                {"--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-truststore-password-key","KP"},
                {"--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-keystore-path-key","KS"},
                {"--tls","plaintext","--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-keystore-path-key","KS"},
                {"--tls","relaxed","--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-truststore-path-key","RT"}}) {
                Options b=options(bad);
                assertEquals("MAPPING",assertThrows(Failure.class,()->b.resolve(c)).code,String.join(" ",bad));
            }
            // Under verified, a certificate that does not name the URL host is TLS_HOSTNAME; an untrusted chain stays TLS_CERTIFICATE.
            Config hc=Config.parse("B=b1:9093\nU=u\nP=p\nR=https://localhost:"+server.getAddress().getPort()+"\nKS=client.jks\nKP=SENTINEL\nKK=KEYSENTINEL\nRT=server.pem\nOTHER=client.pem\n");
            for(String[] tc:new String[][]{{"RT","TLS_HOSTNAME"},{"OTHER","TLS_CERTIFICATE"}}) {
                Options v=options("--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-truststore-path-key",tc[0],"--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","KP","--schema-registry-key-password-key","KK");v.cwd=dir;
                Failure e=assertThrows(Failure.class,()->NoSql.run(v,v.resolve(hc),"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>()))));
                assertEquals(tc[1],e.code,tc[0]);
            }
            // The registry keeps verified TLS with its own truststore while Kafka runs relaxed.
            Options split=options("--tls","relaxed","--schema-registry-tls","verified","--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-truststore-path-key","RT","--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","KP","--schema-registry-key-password-key","KK");split.cwd=dir;
            assertTrue(NoSql.run(split,split.resolve(c),"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>()))).contains("PROTOBUF"));
            Options splitPlain=options("--schema-registry-tls","plaintext","--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R");
            assertEquals("TARGET_FORMAT",assertThrows(Failure.class,()->NoSql.target(splitPlain,splitPlain.resolve(c))).code);
            assertTrue(assertThrows(Failure.class,()->options("--schema-registry-tls","none")).json().contains("\"argument\":\"--schema-registry-tls\""));
            assertTrue(assertThrows(Failure.class,()->Options.parse(new String[]{"--engine","redis","--schema-registry-tls","relaxed"})).json().contains("\"argument\":\"--schema-registry-tls\""));
            // Relaxed still presents the client certificate.
            Options relaxed=options("--tls","relaxed","--user-key","U","--password-key","P","--bootstrap-key","B","--schema-registry-url-key","R","--schema-registry-keystore-path-key","KS","--schema-registry-keystore-password-key","KP","--schema-registry-key-password-key","KK");relaxed.cwd=dir;
            assertTrue(NoSql.run(relaxed,relaxed.resolve(c),"{\"operation\":\"getSchema\",\"id\":6292}",(opts,t)->new Kafka(opts,t,clients(admin(),null,new ArrayList<>()))).contains("PROTOBUF"));
        } finally { server.stop(0); }
    }
    static String[] concat(String[] a,String... b) { String[] r=Arrays.copyOf(a,a.length+b.length);System.arraycopy(b,0,r,a.length,b.length);return r; }
    @Test void peekReportsConfluentWireFormat() {
        byte[] proto={0,0,0,0x18,(byte)0x94,0,0x0a,0x01,0x41};
        String p=Kafka.message(new ConsumerRecord<>("t",0,1,null,proto));
        assertTrue(p.contains("\"valueWireFormat\":\"confluent\""));assertTrue(p.contains("\"valueSchemaId\":6292"));assertTrue(p.contains("\"valueEncoding\":\"base64\""));
        byte[] head={0,0,0,0,5};byte[] json="{\"a\":1}".getBytes(StandardCharsets.UTF_8);byte[] js=Arrays.copyOf(head,head.length+json.length);System.arraycopy(json,0,js,5,json.length);
        String j=Kafka.message(new ConsumerRecord<>("t",0,1,null,js));
        assertTrue(j.contains("\"valueSchemaId\":5"));assertTrue(j.contains("\"value\":\"{\\\"a\\\":1}\""),j);assertTrue(j.contains("utf8-after-confluent-header"));
        assertFalse(Kafka.message(new ConsumerRecord<>("t",0,1,null,"plain".getBytes(StandardCharsets.UTF_8))).contains("WireFormat"));
    }
}
