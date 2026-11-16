package dev.datadebug;

import com.fasterxml.jackson.databind.JsonNode;

/** The target selects exactly one namespace before connection. Failures never select another driver. */
final class MongoDrivers {
    enum Profile {
        LEGACY("legacy",dev.datadebug.mongo.legacy.com.mongodb.internal.build.MongoDriverVersion.VERSION),
        MODERN("modern",com.mongodb.internal.build.MongoDriverVersion.VERSION);
        final String label,version;
        Profile(String label,String version) { this.label=label;this.version=version; }
        String json() { return "{\"profile\":"+Json.quote(label)+",\"version\":"+Json.quote(version)+"}"; }
    }
    static Profile select(Options o) throws Failure {
        String version=o.mongoServerVersion;
        if(version==null) throw new Failure("MONGODB_TARGET");
        if(!version.matches("[1-9][0-9]{0,2}\\.[0-9]{1,3}(?:\\.[0-9]{1,5})?")) throw new Failure("ARGUMENTS");
        String[] parts=version.split("\\.");int major=Integer.parseInt(parts[0]),minor=Integer.parseInt(parts[1]);
        return major>4 || (major==4 && minor>=2) ? Profile.MODERN : Profile.LEGACY;
    }
    static NoSql.Session open(Options o,NoSql.Target target) throws Failure {
        return select(o)==Profile.LEGACY ? new LegacyMongo(o,target) : new Mongo(o,target);
    }
    static void check(Options o,JsonNode request) throws Failure {
        if(select(o)==Profile.LEGACY) LegacyMongo.check(o,request);else Mongo.check(o,request);
    }
    static String metadata(Options o) throws Failure {
        if(!"mongodb".equals(o.engine)) return "";
        return ",\"mongoTargetVersion\":"+Json.quote(o.mongoServerVersion)+",\"mongoDriver\":"+select(o).json();
    }
    static String catalog() { return "["+Profile.LEGACY.json()+","+Profile.MODERN.json()+"]"; }
    static String errorCode(Exception e) {
        if(e instanceof com.mongodb.MongoTimeoutException || e instanceof dev.datadebug.mongo.legacy.com.mongodb.MongoTimeoutException) return "TIMEOUT";
        if(e instanceof com.mongodb.MongoSecurityException || e instanceof dev.datadebug.mongo.legacy.com.mongodb.MongoSecurityException) return "AUTHENTICATION";
        return "NOSQL_EXECUTION";
    }
}
