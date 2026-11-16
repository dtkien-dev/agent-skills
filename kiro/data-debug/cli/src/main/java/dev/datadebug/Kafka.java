package dev.datadebug;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.InputStream;
import java.net.URI;
import java.net.http.*;
import java.nio.ByteBuffer;
import java.nio.file.*;
import java.security.KeyStore;
import java.security.cert.*;
import java.nio.charset.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.*;
import org.apache.kafka.clients.admin.*;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.*;
import org.apache.kafka.common.errors.*;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.security.auth.SslEngineFactory;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;

/** Read-only Kafka inspection. Consumers use assign() without a group id, so no offset is ever committed. */
final class Kafka implements NoSql.Session {
    interface Clients {
        Admin admin(Properties p);
        Consumer<byte[],byte[]> consumer(Properties p);
    }
    static final Clients REAL=new Clients() {
        public Admin admin(Properties p) { return Admin.create(p); }
        public Consumer<byte[],byte[]> consumer(Properties p) { return new KafkaConsumer<>(p,new ByteArrayDeserializer(),new ByteArrayDeserializer()); }
    };
    static final Set<String> MECHANISMS=Set.of("plain","scram-sha-256","scram-sha-512");
    private final Options o;
    private final NoSql.Target target;
    private final Clients clients;
    private volatile Admin admin;
    private volatile Consumer<byte[],byte[]> consumer;
    private volatile boolean closed;
    private String clusterId;
    Kafka(Options o,NoSql.Target target) { this(o,target,REAL); }
    Kafka(Options o,NoSql.Target target,Clients clients) { this.o=o;this.target=target;this.clients=clients; }

    /** Kafka is inspection-only; the SASL mechanism is explicit whenever a password is used. */
    static void validate(Options o) throws Failure {
        boolean kafka="kafka".equals(o.engine);
        if(kafka && o.mode.equals("write")) throw new Failure("ARGUMENTS").at("--mode",-1);
        boolean mechanismKey=o.keys.containsKey("sasl-mechanism");
        if(o.saslMechanism!=null && (!kafka || o.auth.equals("none") || mechanismKey || !MECHANISMS.contains(o.saslMechanism))) throw new Failure("ARGUMENTS").at("--sasl-mechanism",-1);
        if(kafka && o.auth.equals("password") && o.saslMechanism==null && !mechanismKey && Set.of("query","check-config").contains(o.command)) throw new Failure("ARGUMENTS").at("--sasl-mechanism",-1);
    }
    /** Credentials come from user/password keys or from one Spring-style JAAS config key, never both. */
    static void mapping(Options o) throws Failure {
        Set<String> keys=new HashSet<>(o.keys.keySet());
        if(!keys.remove("bootstrap")) throw new Failure("MAPPING");
        // Truststore: path required for password/type; only meaningful when certificates are verified.
        boolean trust=keys.remove("truststore-path"), trustExtra=keys.remove("truststore-password") | keys.remove("truststore-type");
        if((trustExtra && !trust) || (trust && !o.tls.equals("verified"))) throw new Failure("MAPPING");
        // Schema Registry: URL plus no auth, one user-info key, or a user/password pair.
        boolean url=keys.remove("schema-registry-url"), info=keys.remove("schema-registry-user-info");
        boolean user=keys.remove("schema-registry-user"), pass=keys.remove("schema-registry-password");
        if(((info || user || pass) && !url) || (info && (user || pass)) || user!=pass) throw new Failure("MAPPING");
        // Registry mTLS keystore and registry truststore: HTTPS registry only; extras need their path; truststore needs verified.
        boolean ks=keys.remove("schema-registry-keystore-path"), ksExtra=keys.remove("schema-registry-keystore-password") | keys.remove("schema-registry-key-password") | keys.remove("schema-registry-keystore-type");
        boolean rts=keys.remove("schema-registry-truststore-path"), rtsExtra=keys.remove("schema-registry-truststore-password");
        if(((ks || rts) && (!url || o.registryTls().equals("plaintext"))) || (ksExtra && !ks) || (rtsExtra && !rts) || (rts && !o.registryTls().equals("verified"))) throw new Failure("MAPPING");
        if(o.auth.equals("none")) { if(!keys.isEmpty()) throw new Failure("MAPPING");return; }
        keys.remove("sasl-mechanism");
        if(!keys.equals(Set.of("user","password")) && !keys.equals(Set.of("jaas-config"))) throw new Failure("MAPPING");
    }
    private static final java.util.regex.Pattern JAAS=java.util.regex.Pattern.compile(
        "\\s*(org\\.apache\\.kafka\\.common\\.security\\.(?:plain\\.PlainLoginModule|scram\\.ScramLoginModule))\\s+required((?:\\s+[A-Za-z]+\\s*=\\s*\"(?:[^\"\\\\]|\\\\.)*\")+)\\s*;?\\s*");
    private static final java.util.regex.Pattern JAAS_OPTION=java.util.regex.Pattern.compile("([A-Za-z]+)\\s*=\\s*\"((?:[^\"\\\\]|\\\\.)*)\"");
    /** Resolves the Kafka target; a JAAS value is parsed for username/password only and the config is rebuilt by the CLI. */
    static NoSql.Target target(Options o,Map<String,String> f) throws Failure {
        if(f.containsKey("sasl-mechanism")) {
            o.saslMechanism=f.get("sasl-mechanism").strip().toLowerCase(Locale.ROOT);
            if(!MECHANISMS.contains(o.saslMechanism)) throw new Failure("TARGET_FORMAT");
        }
        String user=f.get("user"), password=f.get("password");
        if(f.containsKey("jaas-config")) {
            var m=JAAS.matcher(f.get("jaas-config"));
            if(!m.matches() || !m.group(1).equals(module(o.saslMechanism))) throw new Failure("TARGET_FORMAT");
            Map<String,String> options=new HashMap<>();
            var option=JAAS_OPTION.matcher(m.group(2));
            while(option.find()) if(options.put(option.group(1),unjaas(option.group(2)))!=null) throw new Failure("TARGET_FORMAT");
            if(!options.keySet().equals(Set.of("username","password"))) throw new Failure("TARGET_FORMAT");
            user=options.get("username");password=options.get("password");
        }
        if(f.containsKey("truststore-path")) o.trustStore=trustStore(o.cwd,f.get("truststore-path"),f.get("truststore-password"),f.get("truststore-type"));
        if(f.containsKey("schema-registry-url")) o.registry=registry(o,f);
        return new NoSql.Target(bootstrap(f.get("bootstrap")),0,null,user,password,null);
    }
    record TrustStore(String path,String password,String type) {
        @Override public String toString() { return "TrustStore[redacted]"; }
        /** Loads the store so a wrong path, type or password fails before connecting; PEM becomes an in-memory store. */
        KeyStore load() throws Failure {
            try(InputStream in=Files.newInputStream(Path.of(path))) {
                if(type.equals("PEM")) {
                    KeyStore k=KeyStore.getInstance(KeyStore.getDefaultType());k.load(null,null);int i=0;
                    for(Certificate c:CertificateFactory.getInstance("X.509").generateCertificates(in)) k.setCertificateEntry("ca"+i++,c);
                    if(i==0) throw new Failure("TARGET_FORMAT");
                    return k;
                }
                KeyStore k=KeyStore.getInstance(type);k.load(in,password==null || password.isEmpty()?null:password.toCharArray());
                if(k.size()==0) throw new Failure("TARGET_FORMAT");
                return k;
            } catch(Failure e) { throw e; }
            catch(Exception e) { throw new Failure("TARGET_FORMAT"); }
        }
    }
    /** Plain or file: paths resolve against the .env.db directory; Spring classpath: values against its src/main/resources. */
    static TrustStore trustStore(Path cwd,String location,String password,String type) throws Failure {
        Path p=storePath(cwd,location);
        String t=type==null?null:type.strip().toUpperCase(Locale.ROOT);
        if(t==null || t.isEmpty()) { String n=p.getFileName().toString().toLowerCase(Locale.ROOT);t=n.endsWith(".pem") || n.endsWith(".crt")?"PEM":n.endsWith(".p12") || n.endsWith(".pfx")?"PKCS12":"JKS"; }
        if(!Set.of("JKS","PKCS12","PEM").contains(t)) throw new Failure("TARGET_FORMAT");
        TrustStore s=new TrustStore(p.toString(),password,t);s.load();
        return s;
    }
    static Path storePath(Path cwd,String location) throws Failure {
        String v=location.strip();
        Path base=cwd;
        if(v.startsWith("classpath:")) { v=v.substring(10).replaceFirst("^/+","");base=cwd.resolve("src/main/resources"); }
        else if(v.startsWith("file:")) v=v.substring(5);
        if(v.isEmpty()) throw new Failure("TARGET_FORMAT");
        Path p;
        try { p=base.resolve(v).toAbsolutePath().normalize(); } catch(InvalidPathException e) { throw new Failure("TARGET_FORMAT"); }
        if(!Files.isRegularFile(p)) throw new Failure("TARGET_FORMAT");
        return p;
    }
    /** Client keystore for registry mTLS: JKS or PKCS12 (inferred from .p12/.pfx, else JKS) holding a private key; key password defaults to the store password. */
    static KeyManager[] keyManagers(Path cwd,String location,String password,String keyPassword,String type) throws Failure {
        Path p=storePath(cwd,location);
        String t=type==null?null:type.strip().toUpperCase(Locale.ROOT);
        if(t==null || t.isEmpty()) { String n=p.getFileName().toString().toLowerCase(Locale.ROOT);t=n.endsWith(".p12") || n.endsWith(".pfx")?"PKCS12":"JKS"; }
        if(!Set.of("JKS","PKCS12").contains(t)) throw new Failure("TARGET_FORMAT");
        char[] store=password==null || password.isEmpty()?null:password.toCharArray();
        char[] key=keyPassword==null || keyPassword.isEmpty()?store:keyPassword.toCharArray();
        try(InputStream in=Files.newInputStream(p)) {
            KeyStore k=KeyStore.getInstance(t);k.load(in,store);
            boolean hasKey=false;
            for(String alias:Collections.list(k.aliases())) if(k.isKeyEntry(alias)) { hasKey=true;k.getKey(alias,key==null?new char[0]:key); }
            if(!hasKey) throw new Failure("TARGET_FORMAT");
            KeyManagerFactory kmf=KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());kmf.init(k,key==null?new char[0]:key);
            return kmf.getKeyManagers();
        } catch(Failure e) { throw e; }
        catch(Exception e) { throw new Failure("TARGET_FORMAT"); }
    }
    record Registry(String url,String user,String password,TrustStore trustStore,KeyManager[] keyManagers) {
        @Override public String toString() { return "Registry[redacted]"; }
    }
    private static final java.util.regex.Pattern REGISTRY=java.util.regex.Pattern.compile("(https?)://("+NoSql.HOST+")(?::(\\d{1,5}))?(/[A-Za-z0-9._~/-]*)?");
    /** One endpoint-only URL: no credentials, query, fragment or list; http only together with --tls plaintext. */
    static Registry registry(Options o,Map<String,String> f) throws Failure {
        var m=REGISTRY.matcher(f.get("schema-registry-url").strip());
        if(!m.matches() || m.group(1).equals("http")!=o.registryTls().equals("plaintext")) throw new Failure("TARGET_FORMAT");
        if(m.group(3)!=null) Options.number(m.group(3),65535);
        String url=m.group(0).replaceFirst("/+$",""), user=f.get("schema-registry-user"), password=f.get("schema-registry-password");
        if(f.containsKey("schema-registry-user-info")) {
            String info=f.get("schema-registry-user-info");int colon=info.indexOf(':');
            if(colon<1 || colon==info.length()-1) throw new Failure("TARGET_FORMAT");
            user=info.substring(0,colon);password=info.substring(colon+1);
        }
        // Registry truststore defaults to PEM/PKCS12/JKS inference like the Kafka one; without it the Kafka truststore applies.
        TrustStore trust=f.containsKey("schema-registry-truststore-path")?trustStore(o.cwd,f.get("schema-registry-truststore-path"),f.get("schema-registry-truststore-password"),null):o.trustStore;
        KeyManager[] km=f.containsKey("schema-registry-keystore-path")?keyManagers(o.cwd,f.get("schema-registry-keystore-path"),f.get("schema-registry-keystore-password"),f.get("schema-registry-key-password"),f.get("schema-registry-keystore-type")):null;
        return new Registry(url,user,password,trust,km);
    }
    /** Comma-separated host:port seeds only; no URLs, listener names or properties. Stored in Target.host. */
    static String bootstrap(String value) throws Failure {
        String[] parts=value==null?new String[0]:value.split(",",-1);
        if(parts.length>16) throw new Failure("TARGET_FORMAT");
        List<String> seeds=new ArrayList<>();
        for(String raw:parts) {
            String part=raw.strip();int colon=part.lastIndexOf(':');
            if(colon<1 || !part.substring(0,colon).matches(NoSql.HOST)) throw new Failure("TARGET_FORMAT");
            try { Options.number(part.substring(colon+1),65535); } catch(Failure e) { throw new Failure("TARGET_FORMAT"); }
            seeds.add(part);
        }
        if(seeds.isEmpty()) throw new Failure("TARGET_FORMAT");
        return String.join(",",seeds);
    }
    static void check(Options o,JsonNode r) throws Failure {
        String operation=NoSql.text(r,"operation");
        switch(operation) {
            case "ping","clusterInfo","listGroups" -> NoSql.fields(r,"operation");
            case "listTopics" -> { NoSql.fields(r,"operation","includeInternal");if(r.has("includeInternal") && !r.get("includeInternal").isBoolean()) throw new Failure("NOSQL_INPUT"); }
            case "describeTopic" -> { NoSql.fields(r,"operation","topic");topic(r); }
            case "describeGroup" -> { NoSql.fields(r,"operation","group");NoSql.text(r,"group"); }
            case "getSchema" -> {
                NoSql.fields(r,"operation","id");
                if(!r.has("id") || NoSql.integer(r,"id",0,Integer.MAX_VALUE)<1) throw new Failure("NOSQL_INPUT");
                if(!o.keys.containsKey("schema-registry-url")) throw new Failure("MAPPING").at("--schema-registry-url-key",-1);
            }
            case "peek" -> {
                NoSql.fields(r,"operation","topic","partition","offset","timestamp","fromEnd");topic(r);
                if(!r.has("partition")) throw new Failure("NOSQL_INPUT");
                NoSql.integer(r,"partition",0,Integer.MAX_VALUE);
                int starts=(r.has("offset")?1:0)+(r.has("timestamp")?1:0)+(r.has("fromEnd")?1:0);
                if(starts!=1) throw new Failure("NOSQL_INPUT");
                if(r.has("offset")) nonnegativeLong(r,"offset");
                if(r.has("timestamp")) nonnegativeLong(r,"timestamp");
                if(r.has("fromEnd") && NoSql.integer(r,"fromEnd",0,10000)==0) throw new Failure("NOSQL_INPUT");
            }
            default -> throw new Failure("NOSQL_READ_ONLY");
        }
    }
    private static String topic(JsonNode r) throws Failure {
        String t=NoSql.text(r,"topic");
        if(!t.matches("[A-Za-z0-9._-]{1,249}")) throw new Failure("NOSQL_INPUT");
        return t;
    }
    private static long nonnegativeLong(JsonNode r,String key) throws Failure {
        JsonNode v=r.get(key);
        if(v==null || !v.isIntegralNumber() || !v.canConvertToLong() || v.longValue()<0) throw new Failure("NOSQL_INPUT");
        return v.longValue();
    }

    Properties common() {
        Properties p=new Properties();
        p.put("bootstrap.servers",target.host());
        p.put("client.id","data-debug");
        int ms=o.timeout*1000;
        p.put("request.timeout.ms",""+ms);p.put("default.api.timeout.ms",""+ms);
        p.put("socket.connection.setup.timeout.ms",""+ms);p.put("socket.connection.setup.timeout.max.ms",""+ms);
        p.put("auto.include.jmx.reporter","false");
        boolean tls=!o.tls.equals("plaintext"), sasl=o.auth.equals("password");
        p.put("security.protocol",(sasl?"SASL_":"")+(tls?"SSL":"PLAINTEXT"));
        if(tls && o.tls.equals("relaxed")) {
            p.put("ssl.endpoint.identification.algorithm","");
            p.put("ssl.engine.factory.class",RelaxedEngineFactory.class.getName());
        } else if(tls) {
            p.put("ssl.endpoint.identification.algorithm","https");
            TrustStore t=o.trustStore;
            if(t!=null) {
                p.put("ssl.truststore.location",t.path());p.put("ssl.truststore.type",t.type());
                if(t.password()!=null && !t.password().isEmpty() && !t.type().equals("PEM")) p.put("ssl.truststore.password",t.password());
            }
        }
        if(sasl) {
            p.put("sasl.mechanism",o.saslMechanism.toUpperCase(Locale.ROOT));
            p.put("sasl.jaas.config",module(o.saslMechanism)+" required username=\""+jaas(target.user())+"\" password=\""+jaas(target.password())+"\";");
        }
        return p;
    }
    Properties consumerProperties() {
        Properties p=common();
        // No group.id: assign() only, offsets cannot be committed and no group is joined or rebalanced.
        p.put("enable.auto.commit","false");
        p.put("auto.offset.reset","none");
        p.put("isolation.level","read_committed");
        p.put("max.poll.records",""+(o.rows+1));
        p.put("fetch.max.bytes",""+Json.OUTPUT_LIMIT);p.put("max.partition.fetch.bytes",""+Json.OUTPUT_LIMIT);
        p.put("allow.auto.create.topics","false");
        return p;
    }
    private static String jaas(String v) { return v.replace("\\","\\\\").replace("\"","\\\""); }
    private static String unjaas(String v) { return v.replaceAll("\\\\(.)","$1"); }
    private static String module(String mechanism) {
        return mechanism.equals("plain")?"org.apache.kafka.common.security.plain.PlainLoginModule":"org.apache.kafka.common.security.scram.ScramLoginModule";
    }

    public void connect() throws Exception {
        if(closed) throw new Failure("TIMEOUT");
        admin=clients.admin(common());
        clusterId=await(admin.describeCluster().clusterId());
    }
    public List<String> execute(JsonNode r) throws Exception {
        try { return run(r); }
        catch(Failure f) { throw f; }
        catch(Exception e) { throw new Failure(errorCode(e)); }
    }
    private List<String> run(JsonNode r) throws Exception {
        int limit=o.rows+1;
        switch(NoSql.text(r,"operation")) {
            case "ping" -> { return List.of(json(obj().put("ok",true).put("clusterId",clusterId))); }
            case "clusterInfo" -> {
                DescribeClusterResult c=admin.describeCluster();
                String id=await(c.clusterId());Node controller=await(c.controller());
                List<Node> nodes=new ArrayList<>(await(c.nodes()));nodes.sort(Comparator.comparingInt(Node::id));
                List<String> rows=new ArrayList<>();
                for(Node n:head(nodes,limit)) rows.add(json(obj().put("clusterId",id).put("id",n.id()).put("host",n.host()).put("port",n.port()).put("rack",n.rack()).put("controller",controller!=null && controller.id()==n.id())));
                return rows;
            }
            case "listTopics" -> {
                boolean internal=r.has("includeInternal") && r.get("includeInternal").booleanValue();
                List<String> names=new ArrayList<>(await(admin.listTopics(new ListTopicsOptions().listInternal(internal)).names()));
                Collections.sort(names);return head(names,limit);
            }
            case "describeTopic" -> {
                String t=topic(r);
                TopicDescription d=await(admin.describeTopics(List.of(t)).allTopicNames()).get(t);
                List<TopicPartitionInfo> parts=head(d.partitions(),limit);
                List<TopicPartition> tps=parts.stream().map(p->new TopicPartition(t,p.partition())).toList();
                KafkaFuture<Map<TopicPartition,ListOffsetsResult.ListOffsetsResultInfo>> first=listOffsets(tps,OffsetSpec.earliest()), last=listOffsets(tps,OffsetSpec.latest());
                Map<TopicPartition,Long> earliest=offsets(first), latest=offsets(last);
                List<String> rows=new ArrayList<>();
                for(TopicPartitionInfo p:parts) {
                    TopicPartition tp=new TopicPartition(t,p.partition());ObjectNode n=obj().put("partition",p.partition()).put("leader",p.leader()==null?null:p.leader().id());
                    p.replicas().forEach(x->n.withArray("replicas").add(x.id()));p.isr().forEach(x->n.withArray("isr").add(x.id()));
                    rows.add(json(n.put("earliest",earliest.get(tp)).put("latest",latest.get(tp))));
                }
                return rows;
            }
            case "listGroups" -> {
                List<ConsumerGroupListing> groups=new ArrayList<>(await(admin.listConsumerGroups().all()));
                groups.sort(Comparator.comparing(ConsumerGroupListing::groupId));
                List<String> rows=new ArrayList<>();
                for(ConsumerGroupListing g:head(groups,limit)) rows.add(json(obj().put("groupId",g.groupId()).put("state",g.state().map(Object::toString).orElse(null))));
                return rows;
            }
            case "describeGroup" -> {
                String g=NoSql.text(r,"group");
                ConsumerGroupDescription d=await(admin.describeConsumerGroups(List.of(g)).describedGroups().get(g));
                Map<TopicPartition,OffsetAndMetadata> committed=await(admin.listConsumerGroupOffsets(g).partitionsToOffsetAndMetadata());
                List<TopicPartition> tps=new ArrayList<>(committed.keySet());tps.sort(Comparator.comparing(TopicPartition::topic).thenComparingInt(TopicPartition::partition));
                tps=head(tps,limit);
                List<String> rows=new ArrayList<>();
                rows.add(json(obj().put("groupId",g).put("state",String.valueOf(d.state())).put("members",d.members().size()).put("partitions",committed.size())));
                rows.addAll(lagRows(tps,committed,offsets(listOffsets(tps,OffsetSpec.latest()))));
                return rows;
            }
            case "peek" -> { return peek(r); }
            case "getSchema" -> { return schema(NoSql.integer(r,"id",0,Integer.MAX_VALUE)); }
            default -> throw new Failure("NOSQL_READ_ONLY");
        }
    }
    static List<String> lagRows(List<TopicPartition> tps,Map<TopicPartition,OffsetAndMetadata> committed,Map<TopicPartition,Long> latest) {
        List<String> rows=new ArrayList<>();
        for(TopicPartition tp:tps) {
            OffsetAndMetadata c=committed.get(tp);Long end=latest.get(tp);
            Long lag=c==null || end==null ? null : Math.max(0,end-c.offset());
            rows.add(json(obj().put("topic",tp.topic()).put("partition",tp.partition()).put("committed",c==null?null:c.offset()).put("latest",end).put("lag",lag)));
        }
        return rows;
    }
    private List<String> peek(JsonNode r) throws Exception {
        TopicPartition tp=new TopicPartition(topic(r),NoSql.integer(r,"partition",0,Integer.MAX_VALUE));
        Consumer<byte[],byte[]> c=clients.consumer(consumerProperties());consumer=c;
        if(closed) throw new Failure("TIMEOUT");
        c.assign(List.of(tp));
        Duration api=Duration.ofSeconds(o.timeout);
        long begin=c.beginningOffsets(List.of(tp),api).get(tp), end=c.endOffsets(List.of(tp),api).get(tp), start;
        if(r.has("offset")) start=Math.max(begin,nonnegativeLong(r,"offset"));
        else if(r.has("fromEnd")) start=Math.max(begin,end-NoSql.integer(r,"fromEnd",0,10000));
        else {
            OffsetAndTimestamp at=c.offsetsForTimes(Map.of(tp,nonnegativeLong(r,"timestamp")),api).get(tp);
            if(at==null) return List.of();
            start=at.offset();
        }
        List<String> rows=new ArrayList<>();
        if(start>=end) return rows;
        c.seek(tp,start);
        int limit=o.rows+1;
        while(rows.size()<limit && c.position(tp,api)<end) {
            if(closed || Thread.currentThread().isInterrupted()) throw new Failure("TIMEOUT");
            for(ConsumerRecord<byte[],byte[]> m:c.poll(Duration.ofMillis(200))) {
                if(rows.size()>=limit || m.offset()>=end) break;
                rows.add(message(m));
            }
        }
        return rows;
    }
    /** Read-only GET /schemas/ids/{id}; no redirects, bounded body, schema text split into rows that fit the cell cap. */
    private static final X509TrustManager RELAXED=new X509TrustManager() {
        public java.security.cert.X509Certificate[] getAcceptedIssuers() { return new java.security.cert.X509Certificate[0]; }
        public void checkClientTrusted(java.security.cert.X509Certificate[] chain,String auth) { }
        public void checkServerTrusted(java.security.cert.X509Certificate[] chain,String auth) { }
    };
    /** Delegates to the mapped client key manager (or presents none) and notes any client-certificate request. */
    static X509ExtendedKeyManager recording(KeyManager[] mapped,java.util.concurrent.atomic.AtomicBoolean asked) {
        X509ExtendedKeyManager d=null;
        if(mapped!=null) for(KeyManager k:mapped) if(k instanceof X509ExtendedKeyManager x) { d=x;break; }
        X509ExtendedKeyManager km=d;
        return new X509ExtendedKeyManager() {
            public String chooseEngineClientAlias(String[] t,java.security.Principal[] i,SSLEngine e) { asked.set(true);return km==null?null:km.chooseEngineClientAlias(t,i,e); }
            public String chooseClientAlias(String[] t,java.security.Principal[] i,java.net.Socket s) { asked.set(true);return km==null?null:km.chooseClientAlias(t,i,s); }
            public String[] getClientAliases(String t,java.security.Principal[] i) { return km==null?null:km.getClientAliases(t,i); }
            public java.security.cert.X509Certificate[] getCertificateChain(String a) { return km==null?null:km.getCertificateChain(a); }
            public java.security.PrivateKey getPrivateKey(String a) { return km==null?null:km.getPrivateKey(a); }
            public String[] getServerAliases(String t,java.security.Principal[] i) { return null; }
            public String chooseServerAlias(String t,java.security.Principal[] i,java.net.Socket s) { return null; }
        };
    }
    private List<String> schema(int id) throws Exception {
        Registry reg=o.registry;
        if(reg==null) throw new Failure("MAPPING");
        HttpClient.Builder b=HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).connectTimeout(Duration.ofSeconds(o.timeout));
        // Records whether the registry asked for a client certificate; TLS 1.3 rejections otherwise surface only as EOF.
        java.util.concurrent.atomic.AtomicBoolean asked=new java.util.concurrent.atomic.AtomicBoolean();
        if(reg.url().startsWith("https:")) {
            TrustManager[] tm=null;
            if(o.registryTls().equals("relaxed")) {
                // JDK HttpClient reads this once per process; the CLI process serves a single request.
                System.setProperty("jdk.internal.httpclient.disableHostnameVerification","true");
                tm=new TrustManager[]{RELAXED};
            } else if(reg.trustStore()!=null) { TrustManagerFactory tmf=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());tmf.init(reg.trustStore().load());tm=tmf.getTrustManagers(); }
            SSLContext ctx=SSLContext.getInstance("TLS");ctx.init(new KeyManager[]{recording(reg.keyManagers(),asked)},tm,null);b.sslContext(ctx);
        }
        HttpRequest.Builder req=HttpRequest.newBuilder(URI.create(reg.url()+"/schemas/ids/"+id)).timeout(Duration.ofSeconds(o.timeout))
            .header("Accept","application/vnd.schemaregistry.v1+json, application/json").GET();
        if(reg.user()!=null) req.header("Authorization","Basic "+Base64.getEncoder().encodeToString((reg.user()+":"+reg.password()).getBytes(StandardCharsets.UTF_8)));
        HttpResponse<InputStream> res;
        try { res=b.build().send(req.build(),HttpResponse.BodyHandlers.ofInputStream()); }
        catch(java.io.IOException e) {
            if(asked.get() && !Adapter.certificateFailure(e) && !(e instanceof HttpTimeoutException)) throw new Failure("TLS_CLIENT_CERTIFICATE");
            throw e;
        }
        byte[] body;
        try(InputStream in=res.body()) { body=in.readNBytes(Config.INPUT_LIMIT+1); }
        switch(res.statusCode()) {
            case 200 -> { }
            case 401 -> throw new Failure("AUTHENTICATION");
            case 403 -> throw new Failure("AUTHORIZATION");
            case 404 -> throw new Failure("NOT_FOUND");
            default -> throw new Failure("NOSQL_EXECUTION");
        }
        if(body.length>Config.INPUT_LIMIT) throw new Failure("OUTPUT_LIMIT");
        return schemaRows(id,NoSql.JSON.readTree(body),o.rows+1);
    }
    static List<String> schemaRows(int id,JsonNode s,int limit) throws Failure {
        if(s==null || !s.path("schema").isTextual()) throw new Failure("NOSQL_EXECUTION");
        String text=s.get("schema").textValue();
        ObjectNode head=obj().put("id",id).put("schemaType",s.path("schemaType").isTextual()?s.get("schemaType").textValue():"AVRO").put("schemaLength",text.length());
        var refs=head.putArray("references");
        for(JsonNode ref:s.path("references")) refs.add(obj().put("name",ref.path("name").asText(null)).put("subject",ref.path("subject").asText(null)).put("version",ref.path("version").asInt()));
        int chunk=1500, chunks=(text.length()+chunk-1)/chunk;
        head.put("chunks",chunks);
        List<String> rows=new ArrayList<>();rows.add(json(head));
        for(int i=0;i<chunks && rows.size()<limit;i++) rows.add(json(obj().put("chunk",i).put("text",text.substring(i*chunk,Math.min(text.length(),(i+1)*chunk)))));
        return rows;
    }
    static String message(ConsumerRecord<byte[],byte[]> m) {
        ObjectNode n=obj().put("partition",m.partition()).put("offset",m.offset()).put("timestamp",m.timestamp());
        bytes(n,"key",m.key());bytes(n,"value",m.value());
        for(Header h:m.headers()) n.withArray("headers").add(h.key());
        return json(n);
    }
    private static void bytes(ObjectNode n,String name,byte[] b) {
        if(b==null) { n.putNull(name);return; }
        n.put(name+"Size",b.length);
        // Confluent wire format: magic 0x00 + 4-byte big-endian schema id. Report the id (resolve it with getSchema)
        // and, for JSON Schema payloads, the JSON text after the header; Avro/Protobuf bodies stay base64.
        if(b.length>=5 && b[0]==0) {
            n.put(name+"WireFormat","confluent").put(name+"SchemaId",ByteBuffer.wrap(b,1,4).getInt());
            try {
                String rest=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b,5,b.length-5)).toString();
                if(rest.stripLeading().startsWith("{") || rest.stripLeading().startsWith("[")) { n.put(name,rest);n.put(name+"Encoding","utf8-after-confluent-header");return; }
            } catch(CharacterCodingException ignored) { }
            n.put(name,Base64.getEncoder().encodeToString(Arrays.copyOf(b,Math.min(b.length,3072))));n.put(name+"Encoding","base64");
            return;
        }
        try { n.put(name,StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b)).toString());n.put(name+"Encoding","utf8"); }
        // Only the prefix that can survive the 4 KiB cell cap is encoded; *Size keeps the real length.
        catch(CharacterCodingException e) { n.put(name,Base64.getEncoder().encodeToString(Arrays.copyOf(b,Math.min(b.length,3072))));n.put(name+"Encoding","base64"); }
    }
    private KafkaFuture<Map<TopicPartition,ListOffsetsResult.ListOffsetsResultInfo>> listOffsets(List<TopicPartition> tps,OffsetSpec spec) {
        if(tps.isEmpty()) return KafkaFuture.completedFuture(Map.of());
        Map<TopicPartition,OffsetSpec> request=new HashMap<>();for(TopicPartition tp:tps) request.put(tp,spec);
        return admin.listOffsets(request).all();
    }
    private Map<TopicPartition,Long> offsets(KafkaFuture<Map<TopicPartition,ListOffsetsResult.ListOffsetsResultInfo>> f) throws Exception {
        Map<TopicPartition,Long> result=new HashMap<>();
        for(var e:await(f).entrySet()) result.put(e.getKey(),e.getValue().offset());
        return result;
    }
    private static <T> List<T> head(List<T> list,int n) { return list.subList(0,Math.min(n,list.size())); }
    private <T> T await(KafkaFuture<T> f) throws Exception {
        try { return f.get(o.timeout,TimeUnit.SECONDS); }
        catch(ExecutionException e) { throw new Failure(errorCode(e.getCause()==null?e:e.getCause())); }
        catch(java.util.concurrent.TimeoutException e) { throw new Failure("TIMEOUT"); }
    }
    static String errorCode(Throwable e) {
        if(Adapter.certificateFailure(e)) return Adapter.tlsFailure(e);
        if(clientCertificateRejected(e)) return "TLS_CLIENT_CERTIFICATE";
        if(e instanceof SslAuthenticationException) return "CONNECTION";
        if(e instanceof AuthenticationException) return "AUTHENTICATION";
        if(e instanceof AuthorizationException) return "AUTHORIZATION";
        if(e instanceof org.apache.kafka.common.errors.TimeoutException || e instanceof java.util.concurrent.TimeoutException) return "TIMEOUT";
        if(e instanceof java.net.http.HttpTimeoutException) return "TIMEOUT";
        if(e instanceof java.net.ConnectException || e instanceof javax.net.ssl.SSLException) return "CONNECTION";
        if(e instanceof UnknownTopicOrPartitionException || e instanceof GroupIdNotFoundException) return "NOT_FOUND";
        return "NOSQL_EXECUTION";
    }
    /** The server aborted the handshake over the client certificate: none was presented, or it was not accepted. */
    static boolean clientCertificateRejected(Throwable error) {
        Set<Throwable> seen=Collections.newSetFromMap(new IdentityHashMap<>());
        for(Throwable e=error;e!=null && seen.add(e);e=e.getCause()) {
            String m=e.getMessage();
            if(e instanceof javax.net.ssl.SSLException && m!=null && (m.contains("Received fatal alert: bad_certificate") || m.contains("Received fatal alert: certificate_required") || m.contains("Received fatal alert: unknown_ca"))) return true;
        }
        return false;
    }
    private static ObjectNode obj() { return NoSql.JSON.createObjectNode(); }
    private static String json(ObjectNode n) {
        try { return NoSql.JSON.writeValueAsString(n); }
        catch(Exception e) { throw new IllegalStateException("serialization"); }
    }
    public void close() {
        closed=true;
        Admin a=admin;if(a!=null) { try { a.close(Duration.ofSeconds(1)); } catch(RuntimeException ignored) { } }
        Consumer<byte[],byte[]> c=consumer;if(c!=null) { try { c.close(Duration.ofSeconds(1)); } catch(RuntimeException ignored) { } }
    }

    /** Encrypted, but certificate and hostname validation relaxed; scoped to this client only. */
    public static final class RelaxedEngineFactory implements SslEngineFactory {
        public RelaxedEngineFactory() { }
        public SSLEngine createClientSslEngine(String peerHost,int peerPort,String endpointIdentification) {
            try { SSLEngine e=Adapter.relaxedContext().createSSLEngine(peerHost,peerPort);e.setUseClientMode(true);return e; }
            catch(Exception e) { throw new IllegalStateException("relaxed TLS"); }
        }
        public SSLEngine createServerSslEngine(String peerHost,int peerPort) { throw new UnsupportedOperationException(); }
        public boolean shouldBeRebuilt(Map<String,Object> nextConfigs) { return false; }
        public Set<String> reconfigurableConfigs() { return Set.of(); }
        public java.security.KeyStore keystore() { return null; }
        public java.security.KeyStore truststore() { return null; }
        public void configure(Map<String,?> configs) { }
        public void close() { }
    }
}
