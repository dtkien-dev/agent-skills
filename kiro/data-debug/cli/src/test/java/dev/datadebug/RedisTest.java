package dev.datadebug;

import org.junit.jupiter.api.Test;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;

class RedisTest {
    static final class Fixture implements AutoCloseable {
        final ServerSocket server=new ServerSocket(0,1,InetAddress.getLoopbackAddress());
        final List<List<String>> commands=Collections.synchronizedList(new ArrayList<>());
        final ExecutorService worker=Executors.newSingleThreadExecutor();
        final Future<?> task;
        Fixture(String... responses) throws Exception {
            task=worker.submit(()-> {
                try(Socket socket=server.accept()) {
                    socket.setSoTimeout(3000);InputStream in=socket.getInputStream();OutputStream out=socket.getOutputStream();
                    for(String response:responses) {
                        String header=line(in);if(!header.startsWith("*")) throw new IOException();int count=Integer.parseInt(header.substring(1));List<String> args=new ArrayList<>();
                        for(int i=0;i<count;i++){int length=Integer.parseInt(line(in).substring(1));byte[] bytes=in.readNBytes(length);if(bytes.length!=length || !line(in).isEmpty()) throw new IOException();args.add(new String(bytes,StandardCharsets.UTF_8));}
                        commands.add(args);out.write(response.getBytes(StandardCharsets.UTF_8));out.flush();
                    }
                } catch(Exception e) { throw new IllegalStateException(e); }
            });
        }
        static String line(InputStream in) throws IOException {ByteArrayOutputStream b=new ByteArrayOutputStream();int c;while((c=in.read())!='\r'){if(c<0||b.size()>8192)throw new EOFException();b.write(c);}if(in.read()!='\n')throw new IOException();return b.toString(StandardCharsets.UTF_8);}
        Map<String,String> fields(){return Map.of("host",server.getInetAddress().getHostAddress(),"port",""+server.getLocalPort(),"database","0","user","fixture-user","password","SENTINEL");}
        public void close(){try{server.close();task.get(5,TimeUnit.SECONDS);}catch(Exception ignored){}worker.shutdownNow();}
    }
    @Test void authAndSelectArePrivateAndPingIsSingle() throws Exception {
        try(Fixture f=new Fixture("+OK\r\n","+OK\r\n","+PONG\r\n")) {
            String result=NoSql.run(NoSqlTest.options("redis","--tls","plaintext"),f.fields(),"{\"operation\":\"ping\"}");f.task.get(5,TimeUnit.SECONDS);
            assertEquals(List.of(List.of("AUTH","fixture-user","SENTINEL"),List.of("SELECT","0"),List.of("PING")),f.commands);
            assertTrue(result.contains("PONG"));assertTrue(result.contains("\"transport\":\"plaintext\""));assertFalse(result.contains("SENTINEL"));
        }
    }
    @Test void rangeTruncationAndNil() throws Exception {
        try(Fixture f=new Fixture("+OK\r\n","+OK\r\n","*3\r\n$1\r\na\r\n$-1\r\n$1\r\nc\r\n")) {
            String result=NoSql.run(NoSqlTest.options("redis","--tls","plaintext","--max-rows","2"),f.fields(),"{\"operation\":\"lrange\",\"key\":\"list\"}");f.task.get(5,TimeUnit.SECONDS);
            assertTrue(result.contains("\"rows\":[[\"a\"],[null]]"));assertTrue(result.contains("\"truncated\":true"));assertEquals(List.of("LRANGE","list","0","2"),f.commands.get(2));
        }
    }
    @Test void bulkAndMalformedResponsesAreBoundedWithoutReplay() throws Exception {
        for(String response:List.of("$1048576\r\n","*10002\r\n","$-2\r\n","$1\r\naXX","-ERR SENTINEL redis://secret\r\n")) {
            try(Fixture f=new Fixture("+OK\r\n","+OK\r\n",response)) {
                Failure e=assertThrows(Failure.class,()->NoSql.run(NoSqlTest.options("redis","--tls","plaintext"),f.fields(),"{\"operation\":\"get\",\"key\":\"x\"}"));f.task.get(5,TimeUnit.SECONDS);
                assertEquals(3,f.commands.size());assertFalse(e.json().contains("SENTINEL"));assertFalse(e.json().contains("secret"));
            }
        }
    }
    @Test void authenticationFailureNeverSendsUserCommand() throws Exception {
        try(Fixture f=new Fixture("-WRONGPASS SENTINEL\r\n")) {
            Failure e=assertThrows(Failure.class,()->NoSql.run(NoSqlTest.options("redis","--tls","plaintext"),f.fields(),"{\"operation\":\"ping\"}"));f.task.get(5,TimeUnit.SECONDS);
            assertEquals("AUTHENTICATION",e.code);assertEquals(1,f.commands.size());assertFalse(e.json().contains("SENTINEL"));
        }
    }
}
