package dev.datadebug;

import org.junit.jupiter.api.Test;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class MongoDriverTest {
    @Test void explicitTargetSelectsIsolatedNamespacesBeforeConnection() throws Exception {
        for(String version:List.of("2.6","3.4","3.4.24","3.6","4.0")) {
            Options o=NoSqlTest.options("mongodb","--mongo-server-version",version);
            assertEquals(MongoDrivers.Profile.LEGACY,MongoDrivers.select(o));assertInstanceOf(LegacyMongo.class,MongoDrivers.open(o,NoSql.target(o,NoSqlTest.fields("mongodb"))));
        }
        for(String version:List.of("4.2","4.4","6.0","7.0","8.0.12","9.0","99.0")) {
            Options o=NoSqlTest.options("mongodb","--mongo-server-version",version);
            assertEquals(MongoDrivers.Profile.MODERN,MongoDrivers.select(o));assertInstanceOf(Mongo.class,MongoDrivers.open(o,NoSql.target(o,NoSqlTest.fields("mongodb"))));
        }
        assertFalse(org.bson.BsonDocument.class.isAssignableFrom(dev.datadebug.mongo.legacy.org.bson.BsonDocument.class));
        assertEquals("4.7.2",MongoDrivers.Profile.LEGACY.version);assertEquals("5.13.0",MongoDrivers.Profile.MODERN.version);
    }
    @Test void absentOrInvalidTargetFailsBeforeOpeningAndDoesNotEchoValues() throws Exception {
        AtomicInteger opens=new AtomicInteger();Options missing=Options.parse(new String[]{"--engine","mongodb"});
        Failure e=assertThrows(Failure.class,()->NoSql.run(missing,NoSqlTest.fields("mongodb"),"{\"operation\":\"ping\"}",(o,t)->{opens.incrementAndGet();throw new IllegalStateException();}));
        assertEquals("MONGODB_TARGET",e.code);assertEquals(0,opens.get());
        for(String value:List.of("SENTINEL","modern","3","3.4;echo","0.0","9999.1","8.0.1.2","-1.2")) {
            Failure failure=assertThrows(Failure.class,()->NoSqlTest.options("mongodb","--mongo-server-version",value));assertFalse(failure.json().contains("SENTINEL"));
        }
        assertThrows(Failure.class,()->NoSqlTest.options("redis","--mongo-server-version","8.0"));
    }
    @Test void policiesAndInputValidationMatchAcrossDrivers() throws Exception {
        Options legacy=NoSqlTest.options("mongodb","--mongo-server-version","3.4"),modern=NoSqlTest.options("mongodb","--mongo-server-version","8.0");
        for(String tls:List.of("verified","relaxed","plaintext")) {
            legacy.tls=tls;modern.tls=tls;
            var l=new LegacyMongo(legacy,NoSql.target(legacy,NoSqlTest.fields("mongodb"))).settings();var m=new Mongo(modern,NoSql.target(modern,NoSqlTest.fields("mongodb"))).settings();
            assertEquals(l.getRetryReads(),m.getRetryReads());assertFalse(l.getRetryReads());assertEquals(l.getRetryWrites(),m.getRetryWrites());assertFalse(l.getRetryWrites());
            assertEquals(l.getSslSettings().isEnabled(),m.getSslSettings().isEnabled());assertEquals(!tls.equals("plaintext"),m.getSslSettings().isEnabled());
            assertEquals(l.getSslSettings().isInvalidHostNameAllowed(),m.getSslSettings().isInvalidHostNameAllowed());assertEquals(tls.equals("relaxed"),m.getSslSettings().isInvalidHostNameAllowed());
        }
        for(Options o:List.of(legacy,modern)) {
            assertNotNull(NoSql.request(o,"{\"operation\":\"find\",\"collection\":\"x\",\"filter\":{\"_id\":{\"$oid\":\"507f1f77bcf86cd799439011\"}}}"));
            assertThrows(Failure.class,()->NoSql.request(o,"{\"operation\":\"find\",\"collection\":\"x\",\"filter\":{\"$where\":\"SENTINEL\"}}"));
            assertThrows(Failure.class,()->NoSql.request(o,"{\"operation\":\"deleteOne\",\"collection\":\"x\",\"filter\":{}}"));
        }
    }
}
