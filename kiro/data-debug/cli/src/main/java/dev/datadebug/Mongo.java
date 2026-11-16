package dev.datadebug;

import com.fasterxml.jackson.databind.JsonNode;
import com.mongodb.*;
import com.mongodb.client.*;
import com.mongodb.client.model.*;
import org.bson.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

final class Mongo implements NoSql.Session {
    private final Options o;
    private final NoSql.Target target;
    private volatile MongoClient client;
    private volatile boolean closed;
    Mongo(Options o,NoSql.Target target) { this.o=o;this.target=target; }
    static void check(Options o,JsonNode r) throws Failure {
        String operation=NoSql.text(r,"operation");
        Set<String> reads=Set.of("ping","listCollections","listIndexes","find","count","explain");
        Set<String> writes=Set.of("insertOne","updateOne","deleteOne");
        if(!reads.contains(operation) && !(o.mode.equals("write") && writes.contains(operation))) throw new Failure("NOSQL_READ_ONLY");
        switch(operation) {
            case "ping", "listCollections" -> NoSql.fields(r,"operation");
            case "listIndexes" -> NoSql.fields(r,"operation","collection");
            case "find", "explain" -> { NoSql.fields(r,"operation","collection","filter","projection","sort");NoSql.object(r,"filter",false);NoSql.object(r,"projection",false);NoSql.object(r,"sort",false); }
            case "count" -> { NoSql.fields(r,"operation","collection","filter");NoSql.object(r,"filter",false); }
            case "insertOne" -> { NoSql.fields(r,"operation","collection","document");NoSql.object(r,"document",true); }
            case "updateOne" -> {
                NoSql.fields(r,"operation","collection","filter","update");NoSql.object(r,"filter",true);NoSql.object(r,"update",true);
                JsonNode update=r.get("update");
                if(update.isEmpty()) throw new Failure("NOSQL_INPUT");
                Iterator<String> it=update.fieldNames();
                while(it.hasNext()) { String key=it.next();if(!Set.of("$set","$unset","$inc").contains(key) || !update.get(key).isObject()) throw new Failure("NOSQL_INPUT"); }
            }
            case "deleteOne" -> { NoSql.fields(r,"operation","collection","filter");NoSql.object(r,"filter",true); }
            default -> throw new Failure("NOSQL_INPUT");
        }
        if(!Set.of("ping","listCollections").contains(operation) && !NoSql.text(r,"collection").matches("[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}")) throw new Failure("NOSQL_INPUT");
        rejectCode(r);
        // Validate Extended JSON before any connection, including nested BSON values.
        for(String key:List.of("filter","projection","sort","document","update")) if(r.has(key)) bson(r,key);
    }
    private static void rejectCode(JsonNode r) throws Failure {
        if(r.isObject()) {
            Iterator<String> it=r.fieldNames();
            while(it.hasNext()) { String key=it.next();if(Set.of("$where","$function","$accumulator","$code").contains(key)) throw new Failure("NOSQL_INPUT");rejectCode(r.get(key)); }
        } else if(r.isArray()) for(JsonNode v:r) rejectCode(v);
    }
    static BsonDocument bson(JsonNode r,String key) throws Failure {
        try { return r.has(key)?BsonDocument.parse(r.get(key).toString()):new BsonDocument(); }
        catch(RuntimeException e) { throw new Failure("NOSQL_INPUT"); }
    }
    MongoClientSettings settings() throws Exception {
        MongoClientSettings.Builder b=MongoClientSettings.builder()
            .applyToClusterSettings(s->s.hosts(List.of(new ServerAddress(target.host(),target.port()))).serverSelectionTimeout(o.timeout,TimeUnit.SECONDS))
            .applyToSocketSettings(s->s.connectTimeout(o.timeout,TimeUnit.SECONDS).readTimeout(o.timeout,TimeUnit.SECONDS))
            .applyToConnectionPoolSettings(s->s.maxSize(1).maxWaitTime(o.timeout,TimeUnit.SECONDS))
            .applyToSslSettings(s->{s.enabled(!o.tls.equals("plaintext")).invalidHostNameAllowed(o.tls.equals("relaxed"));if(o.tls.equals("relaxed")) { try { s.context(Adapter.relaxedContext()); } catch(java.sql.SQLException e) { throw new IllegalStateException(); } }})
            .retryReads(false).retryWrites(false).readPreference(ReadPreference.primary()).writeConcern(WriteConcern.ACKNOWLEDGED);
        if(o.auth.equals("password")) b.credential(MongoCredential.createCredential(target.user(),target.authDatabase(),target.password().toCharArray()));
        return b.build();
    }
    public void connect() throws Exception {
        if(closed) throw new Failure("TIMEOUT");
        client=MongoClients.create(settings());
        if(closed || Thread.currentThread().isInterrupted()) { close();throw new Failure("TIMEOUT"); }
        client.getDatabase(target.database()).runCommand(new BsonDocument("ping",new BsonInt32(1)));
    }
    public List<String> execute(JsonNode r) throws Exception {
        if(closed || Thread.currentThread().isInterrupted()) throw new Failure("TIMEOUT");
        MongoDatabase db=client.getDatabase(target.database());
        String operation=NoSql.text(r,"operation");
        if(operation.equals("ping")) return List.of(db.runCommand(new BsonDocument("ping",new BsonInt32(1))).toJson());
        if(operation.equals("listCollections")) return collect(db.listCollections(BsonDocument.class).maxTime(o.timeout,TimeUnit.SECONDS).batchSize(Math.min(o.rows+1,100)));
        MongoCollection<BsonDocument> c=db.getCollection(NoSql.text(r,"collection"),BsonDocument.class);
        switch(operation) {
            case "listIndexes": return collect(c.listIndexes(BsonDocument.class).maxTime(o.timeout,TimeUnit.SECONDS).batchSize(Math.min(o.rows+1,100)));
            case "find": {
                FindIterable<BsonDocument> query=c.find(bson(r,"filter")).limit(o.rows+1).batchSize(Math.min(o.rows+1,100)).maxTime(o.timeout,TimeUnit.SECONDS);
                if(r.has("projection")) query.projection(bson(r,"projection"));
                if(r.has("sort")) query.sort(bson(r,"sort"));
                return collect(query);
            }
            case "count": return List.of(Long.toString(c.countDocuments(bson(r,"filter"),new CountOptions().maxTime(o.timeout,TimeUnit.SECONDS))));
            case "explain": {
                BsonDocument command=new BsonDocument("find",new BsonString(c.getNamespace().getCollectionName())).append("filter",bson(r,"filter")).append("limit",new BsonInt32(o.rows));
                if(r.has("projection")) command.append("projection",bson(r,"projection"));
                if(r.has("sort")) command.append("sort",bson(r,"sort"));
                return List.of(db.runCommand(new BsonDocument("explain",command).append("verbosity",new BsonString("queryPlanner")).append("maxTimeMS",new BsonInt32(o.timeout*1000))).toJson());
            }
            case "insertOne": c.insertOne(bson(r,"document"));return List.of("inserted:1");
            case "updateOne": { var result=c.updateOne(bson(r,"filter"),bson(r,"update"),new UpdateOptions().upsert(false));return List.of("matched:"+result.getMatchedCount()+",modified:"+result.getModifiedCount()); }
            case "deleteOne": return List.of("deleted:"+c.deleteOne(bson(r,"filter")).getDeletedCount());
            default: throw new Failure("NOSQL_INPUT");
        }
    }
    private List<String> collect(MongoIterable<BsonDocument> query) throws Failure {
        List<String> values=new ArrayList<>();int bytes=0;
        try(MongoCursor<BsonDocument> cursor=query.iterator()) {
            while(values.size()<=o.rows && cursor.hasNext()) {
                if(closed || Thread.currentThread().isInterrupted()) throw new Failure("TIMEOUT");
                String value=cursor.next().toJson();
                // Each BSON document is server-capped; retain only bounded text, preserving a truncation signal.
                if(value.length()>4097) value=value.substring(0,4097);
                values.add(value);bytes+=Json.bytes(value);
                if(bytes>Json.OUTPUT_LIMIT) { while(values.size()<=o.rows) values.add(null);break; }
            }
        }
        return values;
    }
    public void close() { closed=true;MongoClient c=client;if(c!=null)c.close(); }
}
