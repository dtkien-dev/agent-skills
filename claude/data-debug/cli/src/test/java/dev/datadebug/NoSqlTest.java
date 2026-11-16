package dev.datadebug;

import org.junit.jupiter.api.Test;
import java.util.*;
import java.util.concurrent.atomic.*;
import static org.junit.jupiter.api.Assertions.*;

class NoSqlTest {
    static Options options(String engine,String... extra) throws Failure {
        List<String> args=new ArrayList<>(List.of("--engine",engine));
        if(engine.equals("mongodb") && !List.of(extra).contains("--mongo-server-version")) args.addAll(List.of("--mongo-server-version","3.4"));
        args.addAll(List.of(extra));return Options.parse(args.toArray(String[]::new));
    }
    static Map<String,String> fields(String engine) { return Map.of("host","localhost","database",engine.equals("redis")?"0":"sample","user","user","password","SENTINEL"); }
    @Test void privateConfigAndExplicitAuthentication() throws Exception {
        for(String engine:List.of("mongodb","redis")) {
            Options o=options(engine,"--host-key","H","--database-key","D","--password-key","P");
            if(engine.equals("mongodb")) o.keys.put("user","U");
            Config c=Config.parse("H=localhost\nD="+(engine.equals("mongodb")?"sample":"0")+"\nU=user\nP=SENTINEL\n");
            assertEquals("SENTINEL",o.resolve(c).get("password"));
            o.keys.put("url","URL");assertThrows(Failure.class,()->o.resolve(c));o.keys.remove("url");
            o.auth="none";assertThrows(Failure.class,()->o.resolve(c));o.keys.remove("user");o.keys.remove("password");assertFalse(o.resolve(c).containsKey("password"));
        }
        Options mongo=options("mongodb");assertTrue(NoSql.target(mongo,fields("mongodb")).toString().contains("redacted"));
        for(String db:List.of("-1","65536","0;AUTH","SENTINEL")) { var f=new HashMap<>(fields("redis"));f.put("database",db);assertThrows(Failure.class,()->NoSql.target(options("redis"),f)); }
        assertThrows(Failure.class,()->options("postgresql","--auth","none"));
    }
    @Test void noConnectionOnInvalidOrExecutableRequests() throws Exception {
        for(String engine:List.of("mongodb","redis")) {
            AtomicInteger opens=new AtomicInteger();
            for(String input:List.of("", "[]", "{\"operation\":\"ping\",\"operation\":\"ping\"}","{\"operation\":\"ping\"} {}","{\"operation\":\"eval\"}","{\"operation\":\"ping\",\"password\":\"SENTINEL\"}")) {
                Failure f=assertThrows(Failure.class,()->NoSql.run(options(engine),fields(engine),input,(o,t)->{opens.incrementAndGet();throw new IllegalStateException("SENTINEL");}));assertFalse(f.json().contains("SENTINEL"));
            }
            assertEquals(0,opens.get());
        }
        Options mongo=options("mongodb");
        for(String input:List.of("{\"operation\":\"find\",\"collection\":\"x\",\"filter\":{\"$where\":\"evil\"}}","{\"operation\":\"find\",\"collection\":\"x\",\"filter\":{\"x\":{\"$code\":\"evil\"}}}","{\"operation\":\"insertOne\",\"collection\":\"x\",\"document\":{}}")) assertThrows(Failure.class,()->NoSql.request(mongo,input));
        assertNotNull(NoSql.request(mongo,"{\"operation\":\"find\",\"collection\":\"x\",\"filter\":{\"_id\":{\"$oid\":\"507f1f77bcf86cd799439011\"}}}"));
    }
    @Test void exactWritesOnlyAndBoundedRedisRanges() throws Exception {
        Options mongo=options("mongodb","--mode","write");
        assertNotNull(NoSql.request(mongo,"{\"operation\":\"updateOne\",\"collection\":\"x\",\"filter\":{\"id\":1},\"update\":{\"$set\":{\"name\":\"x\"}}}"));
        for(String input:List.of("{\"operation\":\"dropDatabase\"}","{\"operation\":\"deleteOne\",\"collection\":\"x\"}","{\"operation\":\"updateOne\",\"collection\":\"x\",\"filter\":{},\"update\":{\"$rename\":{\"x\":\"y\"}}}")) assertThrows(Failure.class,()->NoSql.request(mongo,input));
        Options redis=options("redis","--max-rows","2");
        assertEquals(List.of("LRANGE","x","5","7"),Redis.command(redis,NoSql.request(redis,"{\"operation\":\"lrange\",\"key\":\"x\",\"start\":5}")));
        for(String input:List.of("{\"operation\":\"flushall\"}","{\"operation\":\"get\",\"key\":\"x\",\"extra\":1}","{\"operation\":\"lrange\",\"key\":\"x\",\"start\":-1}","{\"operation\":\"set\",\"key\":\"x\",\"value\":\"a\"}")) assertThrows(Failure.class,()->NoSql.request(redis,input));
    }
    @Test void driverPoliciesPreserveLegacyAndDoNotReplay() throws Exception {
        Options o=options("mongodb");var settings=new Mongo(o,NoSql.target(o,fields("mongodb"))).settings();
        assertFalse(settings.getRetryReads());assertFalse(settings.getRetryWrites());assertTrue(settings.getSslSettings().isEnabled());assertFalse(settings.getSslSettings().isInvalidHostNameAllowed());
        assertEquals("5.13.0",com.mongodb.internal.build.MongoDriverVersion.VERSION);
        assertEquals("4.7.2",dev.datadebug.mongo.legacy.com.mongodb.internal.build.MongoDriverVersion.VERSION);
        var legacy=new LegacyMongo(o,NoSql.target(o,fields("mongodb"))).settings();
        assertFalse(legacy.getRetryReads());assertFalse(legacy.getRetryWrites());assertTrue(legacy.getSslSettings().isEnabled());assertFalse(legacy.getSslSettings().isInvalidHostNameAllowed());
        o.tls="relaxed";settings=new Mongo(o,NoSql.target(o,fields("mongodb"))).settings();assertTrue(settings.getSslSettings().isEnabled());assertTrue(settings.getSslSettings().isInvalidHostNameAllowed());assertNotNull(settings.getSslSettings().getContext());
        o.tls="plaintext";assertFalse(new Mongo(o,NoSql.target(o,fields("mongodb"))).settings().getSslSettings().isEnabled());
        AtomicInteger executions=new AtomicInteger();
        Failure e=assertThrows(Failure.class,()->NoSql.run(options("redis","--mode","write"),fields("redis"),"{\"operation\":\"set\",\"key\":\"x\",\"value\":\"y\"}",(opts,t)->new NoSql.Session(){public void connect(){}public List<String> execute(com.fasterxml.jackson.databind.JsonNode r){executions.incrementAndGet();throw new IllegalStateException("SENTINEL");}public void close(){}}));
        assertEquals(1,executions.get());assertEquals("unknown",e.transaction);assertFalse(e.json().contains("SENTINEL"));
    }
    @Test void timeoutClosesAndOutputIsBounded() throws Exception {
        AtomicBoolean closed=new AtomicBoolean();
        Failure e=assertThrows(Failure.class,()->NoSql.run(options("redis","--timeout","1"),fields("redis"),"{\"operation\":\"ping\"}",(o,t)->new NoSql.Session(){public void connect(){}public List<String> execute(com.fasterxml.jackson.databind.JsonNode r)throws Exception{Thread.sleep(3000);return List.of("late");}public void close(){closed.set(true);}}));
        assertEquals("TIMEOUT",e.code);
        for(int i=0;i<100&&!closed.get();i++) Thread.sleep(10);assertTrue(closed.get());
        Options o=options("mongodb","--max-rows","10000");String output=NoSql.output(o,"verified-encrypted","read-only-no-transaction",Collections.nCopies(10001,"x".repeat(5000)));assertTrue(Json.bytes(output)<Json.OUTPUT_LIMIT);assertTrue(output.contains("\"truncated\":true"));assertNotNull(NoSql.JSON.readTree(output));
    }
}
