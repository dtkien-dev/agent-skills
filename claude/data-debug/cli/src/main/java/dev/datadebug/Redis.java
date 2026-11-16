package dev.datadebug;

import com.fasterxml.jackson.databind.JsonNode;
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.charset.*;
import java.util.*;
import javax.net.ssl.*;

/** A single standalone RESP2 connection. No reconnect, redirect, pipeline, Lua or command passthrough. */
final class Redis implements NoSql.Session {
    private final Options o;
    private final NoSql.Target target;
    private volatile Socket socket;
    private volatile boolean closed;
    private InputStream in;
    private OutputStream out;
    private int responseBytes;
    Redis(Options o,NoSql.Target target) { this.o=o;this.target=target; }
    static void check(Options o,JsonNode r) throws Failure {
        String operation=NoSql.text(r,"operation");
        Set<String> reads=Set.of("ping","get","type","ttl","pttl","strlen","exists","hget","hlen","lrange","zrange","dbsize","info");
        Set<String> writes=Set.of("set","del","hset","expire");
        if(!reads.contains(operation) && !(o.mode.equals("write") && writes.contains(operation))) throw new Failure("NOSQL_READ_ONLY");
        switch(operation) {
            case "ping","dbsize" -> NoSql.fields(r,"operation");
            case "info" -> { NoSql.fields(r,"operation","section");if(!Set.of("server","stats","keyspace").contains(NoSql.text(r,"section"))) throw new Failure("NOSQL_INPUT"); }
            case "get","type","ttl","pttl","strlen","exists","hlen","del" -> NoSql.fields(r,"operation","key");
            case "hget" -> { NoSql.fields(r,"operation","key","field");NoSql.text(r,"field"); }
            case "lrange","zrange" -> { NoSql.fields(r,"operation","key","start");NoSql.integer(r,"start",0,Integer.MAX_VALUE-o.rows-1); }
            case "set" -> { NoSql.fields(r,"operation","key","value");value(r); }
            case "hset" -> { NoSql.fields(r,"operation","key","field","value");NoSql.text(r,"field");value(r); }
            case "expire" -> { NoSql.fields(r,"operation","key","seconds");if(!r.has("seconds") || NoSql.integer(r,"seconds",0,Integer.MAX_VALUE)==0) throw new Failure("NOSQL_INPUT"); }
            default -> throw new Failure("NOSQL_INPUT");
        }
        if(!Set.of("ping","dbsize","info").contains(operation)) NoSql.text(r,"key");
    }
    private static String value(JsonNode r) throws Failure {
        if(!r.has("value") || !r.get("value").isTextual() || r.get("value").textValue().length()>4096) throw new Failure("NOSQL_INPUT");
        return r.get("value").textValue();
    }
    static List<String> command(Options o,JsonNode r) throws Failure {
        String op=NoSql.text(r,"operation");List<String> cmd=new ArrayList<>(List.of(op.toUpperCase(Locale.ROOT)));
        if(r.has("key")) cmd.add(NoSql.text(r,"key"));
        if(r.has("field")) cmd.add(NoSql.text(r,"field"));
        if(r.has("value")) cmd.add(value(r));
        if(r.has("seconds")) cmd.add(""+NoSql.integer(r,"seconds",0,Integer.MAX_VALUE));
        if(r.has("section")) cmd.add(NoSql.text(r,"section"));
        if(op.equals("lrange") || op.equals("zrange")) { int start=NoSql.integer(r,"start",0,Integer.MAX_VALUE-o.rows-1);cmd.add(""+start);cmd.add(""+(start+o.rows)); }
        return cmd;
    }
    public void connect() throws Exception {
        if(closed) throw new Failure("TIMEOUT");
        Socket raw=new Socket();socket=raw;
        if(closed) { raw.close();throw new Failure("TIMEOUT"); }
        raw.connect(new InetSocketAddress(target.host(),target.port()),o.timeout*1000);raw.setSoTimeout(o.timeout*1000);
        if(!o.tls.equals("plaintext")) {
            SSLContext context=o.tls.equals("relaxed")?Adapter.relaxedContext():SSLContext.getDefault();
            SSLSocket ssl=(SSLSocket)context.getSocketFactory().createSocket(raw,target.host(),target.port(),true);socket=ssl;
            if(closed) { ssl.close();throw new Failure("TIMEOUT"); }
            ssl.setSoTimeout(o.timeout*1000);
            SSLParameters parameters=ssl.getSSLParameters();parameters.setEndpointIdentificationAlgorithm(o.tls.equals("verified")?"HTTPS":null);ssl.setSSLParameters(parameters);ssl.startHandshake();
        }
        in=new BufferedInputStream(socket.getInputStream());out=socket.getOutputStream();
        if(o.auth.equals("password")) {
            List<String> auth=target.user()==null?List.of("AUTH",target.password()):List.of("AUTH",target.user(),target.password());
            try { if(!"OK".equals(send(auth))) throw new Failure("AUTHENTICATION"); }
            catch(Failure e) { throw new Failure("AUTHENTICATION"); }
        }
        if(!"OK".equals(send(List.of("SELECT",target.database())))) throw new Failure("NOSQL_EXECUTION");
    }
    public List<String> execute(JsonNode r) throws Exception {
        Object value=send(command(o,r));
        List<String> result=new ArrayList<>();
        if(value instanceof List<?> list) { for(Object item:list) result.add(item==null?null:item.toString()); }
        else result.add(value==null?null:value.toString());
        return result;
    }
    private Object send(List<String> command) throws Exception {
        if(closed || Thread.currentThread().isInterrupted()) throw new Failure("TIMEOUT");
        out.write(("*"+command.size()+"\r\n").getBytes(StandardCharsets.US_ASCII));
        for(String arg:command) {
            byte[] bytes=arg.getBytes(StandardCharsets.UTF_8);out.write(("$"+bytes.length+"\r\n").getBytes(StandardCharsets.US_ASCII));out.write(bytes);out.write('\r');out.write('\n');
        }
        out.flush();responseBytes=0;return response(0);
    }
    private int readByte() throws Exception {
        if(++responseBytes>Json.OUTPUT_LIMIT) throw new Failure("OUTPUT_LIMIT");
        int c=in.read();if(c<0) throw new EOFException();return c;
    }
    private String line() throws Exception {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        while(true) { int c=readByte();if(c=='\r') { if(readByte()!='\n') throw new Failure("RESP_PROTOCOL");break; }if(bytes.size()>=4096) throw new Failure("OUTPUT_LIMIT");bytes.write(c); }
        return utf8(bytes.toByteArray());
    }
    private static String utf8(byte[] bytes) throws Failure {
        try { return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString(); }
        catch(CharacterCodingException e) { return "[binary omitted]"; }
    }
    private int length() throws Exception {
        try { int n=Integer.parseInt(line());if(n < -1) throw new Failure("RESP_PROTOCOL");return n; }
        catch(NumberFormatException e) { throw new Failure("RESP_PROTOCOL"); }
    }
    private Object response(int depth) throws Exception {
        if(depth>4) throw new Failure("RESP_PROTOCOL");
        return switch(readByte()) {
            case '+' -> line();
            case '-' -> { line();throw new Failure("REDIS_ERROR"); }
            case ':' -> { String n=line();try { Long.parseLong(n); } catch(NumberFormatException e) { throw new Failure("RESP_PROTOCOL"); }yield n; }
            case '$' -> {
                int size=length();if(size==-1) yield null;
                if(size>Json.OUTPUT_LIMIT-responseBytes-2) throw new Failure("OUTPUT_LIMIT");
                byte[] bytes=new byte[size];for(int i=0;i<size;i++) bytes[i]=(byte)readByte();
                if(readByte()!='\r' || readByte()!='\n') throw new Failure("RESP_PROTOCOL");yield utf8(bytes);
            }
            case '*' -> {
                int size=length();if(size==-1) yield null;
                if(size>o.rows+1) throw new Failure("OUTPUT_LIMIT");
                List<Object> items=new ArrayList<>();for(int i=0;i<size;i++) items.add(response(depth+1));yield items;
            }
            default -> throw new Failure("RESP_PROTOCOL");
        };
    }
    public void close() { closed=true;Socket s=socket;if(s!=null) { try { s.close(); } catch(IOException ignored) { } } }
}
