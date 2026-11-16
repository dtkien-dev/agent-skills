package dev.datadebug;

import org.junit.jupiter.api.Test;
import org.bson.*;
import java.io.*;
import java.net.*;
import java.nio.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

/** Synthetic MongoDB 3.4 wire version 5 fixture, not a real server certification. */
class MongoWireTest {
    static final class Fixture implements AutoCloseable {
        final ServerSocket listener=new ServerSocket(0,10,InetAddress.getLoopbackAddress());
        final Set<Socket> sockets=ConcurrentHashMap.newKeySet();
        final ExecutorService workers=Executors.newCachedThreadPool(task->{Thread t=new Thread(task,"mongo-fixture");t.setDaemon(true);return t;});
        final AtomicInteger finds=new AtomicInteger();
        final AtomicInteger deletes=new AtomicInteger();
        volatile BsonDocument lastFind;
        volatile boolean closed;
        final int wireVersion;
        Fixture() throws IOException { this(5); }
        Fixture(int wireVersion) throws IOException {
            this.wireVersion=wireVersion;
            workers.submit(()->{while(!closed){try{Socket socket=listener.accept();sockets.add(socket);workers.submit(()->serve(socket));}catch(IOException e){break;}}});
        }
        void serve(Socket socket) {
            try(socket) {
                socket.setSoTimeout(5000);InputStream in=socket.getInputStream();OutputStream out=socket.getOutputStream();
                while(!closed) {
                    byte[] header=in.readNBytes(16);if(header.length!=16)return;ByteBuffer h=ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN);int length=h.getInt(),id=h.getInt();h.getInt();int opcode=h.getInt();
                    if((opcode!=2004 && opcode!=2013) || length<21 || length>Config.INPUT_LIMIT)return;
                    byte[] body=in.readNBytes(length-16);if(body.length!=length-16)return;
                    int offset;
                    if(opcode==2004) { offset=4;while(offset<body.length && body[offset]!=0)offset++;offset+=9; }
                    else { if(body.length<5 || body[4]!=0)return;offset=5; }
                    if(offset>=body.length)return;
                    BsonDocument request=new RawBsonDocument(Arrays.copyOfRange(body,offset,body.length));
                    BsonDocument response;
                    if(request.containsKey("ismaster") || request.containsKey("isMaster") || request.containsKey("hello")) {
                        response=BsonDocument.parse("{\"ok\":1,\"ismaster\":true,\"minWireVersion\":0,\"maxWireVersion\":"+wireVersion+",\"maxBsonObjectSize\":16777216,\"maxMessageSizeBytes\":48000000,\"maxWriteBatchSize\":1000}");
                    } else if(request.containsKey("find")) {
                        finds.incrementAndGet();lastFind=request;response=BsonDocument.parse("{\"ok\":1,\"cursor\":{\"id\":{\"$numberLong\":\"0\"},\"ns\":\"sample.orders\",\"firstBatch\":[{\"n\":1},{\"n\":2}]}}");
                    } else if(request.containsKey("delete")) {
                        deletes.incrementAndGet();response=BsonDocument.parse("{\"ok\":0,\"code\":91,\"errmsg\":\"SENTINEL private diagnostic\"}");
                    } else if(request.containsKey("ping")) response=BsonDocument.parse("{\"ok\":1}");
                    else response=BsonDocument.parse("{\"ok\":0,\"code\":59,\"errmsg\":\"fixture unsupported\"}");
                    byte[] bson=bytes(response);ByteBuffer reply=ByteBuffer.allocate((opcode==2013?21:36)+bson.length).order(ByteOrder.LITTLE_ENDIAN);
                    reply.putInt(reply.capacity()).putInt(1).putInt(id).putInt(opcode==2013?2013:1).putInt(0);
                    if(opcode==2013) reply.put((byte)0);else reply.putLong(0).putInt(0).putInt(1);
                    reply.put(bson);out.write(reply.array());out.flush();
                }
            } catch(Exception ignored) {} finally{sockets.remove(socket);}
        }
        static byte[] bytes(BsonDocument document) {
            try(org.bson.io.BasicOutputBuffer buffer=new org.bson.io.BasicOutputBuffer();BsonBinaryWriter writer=new BsonBinaryWriter(buffer)) {
                new org.bson.codecs.BsonDocumentCodec().encode(writer,document,org.bson.codecs.EncoderContext.builder().build());return buffer.toByteArray();
            }
        }
        public void close(){closed=true;try{listener.close();}catch(IOException ignored){}for(Socket socket:sockets)try{socket.close();}catch(IOException ignored){}workers.shutdownNow();}
    }
    @Test void selectedDriversReadLegacyAndModernWireWithoutReplayAndBoundRows() throws Exception {
        for(String version:List.of("3.4","4.0","4.2","8.0")) try(Fixture fixture=new Fixture(version.equals("3.4")?5:version.equals("4.0")?7:version.equals("4.2")?8:25)) {
            Options o=NoSqlTest.options("mongodb","--mongo-server-version",version,"--auth","none","--tls","plaintext","--timeout","3","--max-rows","1");
            Map<String,String> fields=Map.of("host",fixture.listener.getInetAddress().getHostAddress(),"port",""+fixture.listener.getLocalPort(),"database","sample");
            String result=NoSql.run(o,fields,"{\"operation\":\"find\",\"collection\":\"orders\",\"filter\":{\"status\":\"pending\"}}");
            assertTrue(result.contains(version.equals("3.4") || version.equals("4.0") ? "4.7.2" : "5.13.0"));
            assertEquals(1,fixture.finds.get());assertTrue(result.contains("\"rowCount\":1"));assertTrue(result.contains("\"truncated\":true"));assertTrue(result.contains("read-only-no-transaction"));assertFalse(result.contains("sample"));assertNotNull(NoSql.JSON.readTree(result));
            assertEquals(2,fixture.lastFind.getNumber("limit").intValue());
            assertEquals(3000,fixture.lastFind.getNumber("maxTimeMS").intValue());
            assertEquals("pending",fixture.lastFind.getDocument("filter").getString("status").getValue());
        }
    }
    @Test void failedWritesAreNotReplayedAndDiagnosticsArePrivate() throws Exception {
        for(String version:List.of("3.4","8.0")) try(Fixture fixture=new Fixture(version.equals("3.4")?5:25)) {
            Options o=NoSqlTest.options("mongodb","--mongo-server-version",version,"--auth","none","--tls","plaintext","--timeout","3","--mode","write");
            Map<String,String> fields=Map.of("host",fixture.listener.getInetAddress().getHostAddress(),"port",""+fixture.listener.getLocalPort(),"database","sample");
            Failure failure=assertThrows(Failure.class,()->NoSql.run(o,fields,"{\"operation\":\"deleteOne\",\"collection\":\"orders\",\"filter\":{\"n\":1}}"));
            assertEquals(1,fixture.deletes.get());assertEquals("unknown",failure.transaction);assertFalse(failure.json().contains("SENTINEL"));
        }
    }
    @Test void modernTargetNeverFallsBackToLegacyOnVersionMismatch() throws Exception {
        try(Fixture fixture=new Fixture(5)) {
            Options o=NoSqlTest.options("mongodb","--mongo-server-version","8.0","--auth","none","--tls","plaintext","--timeout","2");
            Map<String,String> fields=Map.of("host",fixture.listener.getInetAddress().getHostAddress(),"port",""+fixture.listener.getLocalPort(),"database","sample");
            assertThrows(Failure.class,()->NoSql.run(o,fields,"{\"operation\":\"find\",\"collection\":\"orders\"}"));
            assertEquals(0,fixture.finds.get());
        }
    }
}
