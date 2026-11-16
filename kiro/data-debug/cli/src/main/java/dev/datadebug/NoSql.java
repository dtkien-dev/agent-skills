package dev.datadebug;

import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.util.*;
import java.util.concurrent.*;

/** No credentials, arbitrary commands, or executable language syntax enter the request envelope. */
final class NoSql {
    static final ObjectMapper JSON = JsonMapper.builder(JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .streamReadConstraints(StreamReadConstraints.builder().maxNestingDepth(32).maxStringLength(Config.INPUT_LIMIT).build()).build())
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS).build();
    static final String HOST = "(?:[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?|\\[[0-9A-Fa-f:]+\\])";
    record Target(String host, int port, String database, String user, String password, String authDatabase) {
        @Override public String toString() { return "NoSqlTarget[redacted]"; }
    }
    interface Session extends AutoCloseable {
        void connect() throws Exception;
        List<String> execute(JsonNode request) throws Exception;
        @Override void close();
    }
    @FunctionalInterface interface Factory { Session open(Options options, Target target) throws Exception; }
    static Map<String,String> targetFields(Options o, Config c) throws Failure {
        if (o.engine.equals("kafka")) Kafka.mapping(o);
        else {
            Set<String> allowed = o.engine.equals("mongodb") ? Set.of("host","port","database","user","password","auth-database") : Set.of("host","port","database","user","password");
            if (!allowed.containsAll(o.keys.keySet()) || !o.keys.containsKey("host") || !o.keys.containsKey("database")) throw new Failure("MAPPING");
            if (o.auth.equals("none")) {
                if (o.keys.containsKey("user") || o.keys.containsKey("password") || o.keys.containsKey("auth-database")) throw new Failure("MAPPING");
            } else if (!o.keys.containsKey("password") || (o.engine.equals("mongodb") && !o.keys.containsKey("user"))) throw new Failure("MAPPING");
        }
        if (new HashSet<>(o.keys.values()).size() != o.keys.size()) throw new Failure("MAPPING");
        Map<String,String> fields = new HashMap<>();
        for (var e : o.keys.entrySet()) fields.put(e.getKey(),c.required(e.getValue(), e.getKey().equals("password")));
        return fields;
    }
    static Target target(Options o, Map<String,String> f) throws Failure {
        if (o.engine.equals("mongodb")) MongoDrivers.select(o);
        if (o.engine.equals("kafka")) return Kafka.target(o,f);
        String host=f.get("host"), db=f.get("database"), authDb=f.getOrDefault("auth-database",db);
        if (host==null || !host.matches(HOST)) throw new Failure("TARGET_FORMAT");
        if (o.engine.equals("mongodb")) {
            if (db==null || !db.matches("[A-Za-z0-9_-]{1,63}") || authDb==null || !authDb.matches("[A-Za-z0-9_-]{1,63}")) throw new Failure("TARGET_FORMAT");
        } else {
            if (db==null || !db.matches("[0-9]{1,5}")) throw new Failure("TARGET_FORMAT");
            try { if (Integer.parseInt(db)>65535) throw new Failure("TARGET_FORMAT"); }
            catch (NumberFormatException e) { throw new Failure("TARGET_FORMAT"); }
        }
        return new Target(host.startsWith("[") ? host.substring(1,host.length()-1) : host,
            Options.number(f.getOrDefault("port",o.engine.equals("mongodb")?"27017":"6379"),65535),db,f.get("user"),f.get("password"),authDb);
    }
    static JsonNode request(Options o, String input) throws Failure {
        try {
            JsonNode r=JSON.readTree(input);
            if (r==null || !r.isObject()) throw new Failure("NOSQL_INPUT");
            if (o.engine.equals("mongodb")) MongoDrivers.check(o,r); else if (o.engine.equals("kafka")) Kafka.check(o,r); else Redis.check(o,r);
            return r;
        } catch (Failure e) { throw e; }
        catch (Exception e) { throw new Failure("NOSQL_INPUT"); }
    }
    static void fields(JsonNode r, String... allowed) throws Failure {
        Set<String> names=Set.of(allowed);
        Iterator<String> it=r.fieldNames();
        while(it.hasNext()) if(!names.contains(it.next())) throw new Failure("NOSQL_INPUT");
    }
    static String text(JsonNode r, String key) throws Failure {
        JsonNode v=r.get(key);
        if(v==null || !v.isTextual() || v.textValue().isEmpty() || v.textValue().length()>4096) throw new Failure("NOSQL_INPUT");
        return v.textValue();
    }
    static int integer(JsonNode r, String key, int fallback, int max) throws Failure {
        JsonNode v=r.get(key);
        if(v==null) return fallback;
        if(!v.isIntegralNumber() || !v.canConvertToInt() || v.intValue()<0 || v.intValue()>max) throw new Failure("NOSQL_INPUT");
        return v.intValue();
    }
    static void object(JsonNode r, String key, boolean required) throws Failure {
        if((required && !r.has(key)) || (r.has(key) && !r.get(key).isObject())) throw new Failure("NOSQL_INPUT");
    }
    static String run(Options o, Map<String,String> fields, String input) throws Failure {
        return run(o,fields,input,(opts,t)-> opts.engine.equals("mongodb") ? MongoDrivers.open(opts,t) : opts.engine.equals("kafka") ? new Kafka(opts,t) : new Redis(opts,t));
    }
    static String run(Options o, Map<String,String> fields, String input, Factory factory) throws Failure {
        Target target=target(o,fields); JsonNode r=request(o,input);
        State state=new State();
        ExecutorService worker=Executors.newSingleThreadExecutor(task->{Thread t=new Thread(task,"data-debug-nosql");t.setDaemon(true);return t;});
        Future<String> future=worker.submit(()-> {
            try {
                state.active();
                try(Session session=factory.open(o,target)) {
                    state.session=session; state.active(); session.connect(); state.active();
                    state.transport=o.tls.equals("plaintext")?"plaintext":o.tls+"-encrypted";
                    state.outcome=o.mode.equals("write")?"unknown":"read-only-no-transaction";
                    state.active();
                    List<String> values=session.execute(r);
                    if(o.mode.equals("write")) state.outcome="acknowledged-no-rollback";
                    state.active();
                    return output(o,state.transport,state.outcome,values);
                }
            } catch(Exception e) {
                String code=e instanceof Failure f?f.code:Adapter.certificateFailure(e)?Adapter.tlsFailure(e):e instanceof java.net.SocketTimeoutException?"TIMEOUT":MongoDrivers.errorCode(e);
                throw new Failure(code,state.transport,state.outcome);
            }
        });
        try { return future.get(o.timeout,TimeUnit.SECONDS); }
        catch(TimeoutException | InterruptedException e) {
            state.cancelled=true; future.cancel(true);
            Session session=state.session;
            if(session!=null) { Thread close=new Thread(session::close,"data-debug-nosql-close");close.setDaemon(true);close.start(); }
            if(e instanceof InterruptedException) Thread.currentThread().interrupt();
            throw new Failure("TIMEOUT",state.transport,state.outcome);
        } catch(ExecutionException e) {
            if(e.getCause() instanceof Failure f) throw f;
            throw new Failure("NOSQL_EXECUTION",state.transport,state.outcome);
        } finally { worker.shutdownNow(); }
    }
    static final class State {
        volatile Session session;
        volatile boolean cancelled;
        volatile String transport="not-connected", outcome="not-started";
        void active() throws Failure { if(cancelled || Thread.currentThread().isInterrupted()) throw new Failure("TIMEOUT"); }
    }
    static String output(Options o,String transport,String outcome,List<String> values) throws Failure {
        StringBuilder rows=new StringBuilder(); boolean truncated=values.size()>o.rows; int count=0, bytes=0;
        for(String v:values) {
            if(count==o.rows) break;
            if("[binary omitted]".equals(v)) truncated=true;
            if(v!=null && v.length()>4096) { v=v.substring(0,4096);truncated=true; }
            String row="["+(v==null?"null":Json.quote(v))+"]";
            if(bytes+Json.bytes(row)+1>Json.OUTPUT_LIMIT-2048) { truncated=true;break; }
            bytes+=Json.bytes(row)+1;
            if(count++>0) rows.append(',');rows.append(row);
        }
        return "{\"engine\":"+Json.quote(o.engine)+",\"mode\":"+Json.quote(o.mode)+MongoDrivers.metadata(o)+",\"transport\":"+Json.quote(transport)+",\"transaction\":"+Json.quote(outcome)+",\"columns\":[{\"label\":\"value\",\"type\":\"text\"}],\"rows\":["+rows+"],\"rowCount\":"+count+",\"truncated\":"+truncated+"}";
    }
}
