package net.iegy.modocs;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.net.InetAddress;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.security.spec.PKCS8EncodedKeySpec;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;

/**
 * Mo Drop — Powered by Jisr, with the phone as the host: a temporary private room for one browser on the same Wi-Fi.
 * It speaks exactly what src/tools/tool_drop.py speaks on the computer, so the guest's page is the same page.
 * One encrypted listener on one private address. A guest proves a one-time code, then the person allows it on the
 * phone. Every piece and every finished file is checked with SHA-256.
 */
final class DropRoom {
    /** What the room needs from the application around it. */
    interface Phone {
        InputStream page(String name) throws IOException;
        /** Puts a complete, checked file where the person finds it. Never replaces another file. */
        JSONObject keep(File file, String name, String sha256) throws Exception;
    }

    interface Source {
        InputStream open() throws IOException;
        /** Changes when the file does. */
        String stamp() throws IOException;
    }

    private static final int PIECE = 4 * 1024 * 1024;
    private static final long MAX_FILE = 20L << 30, LIFE = 15 * 60_000L;
    private static final SecureRandom RANDOM = new SecureRandom();

    private static class Guest { String id, address, kind; volatile boolean allowed; }
    private static class Offer { String id, name, sha256, stamp; long size; volatile long sent; Source source; }
    private static class Upload { String id, name, guest; long size, done; RandomAccessFile file; File path; MessageDigest hash; }
    private static class Request { String method, path, query; final Map<String, String> headers = new HashMap<>(); InputStream in; OutputStream out; String address; boolean close; }

    final String url;
    private final String host;
    private final Phone phone;
    private final File hold;
    private final SSLServerSocket server;
    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(0, 24, 20, TimeUnit.SECONDS, new SynchronousQueue<>());
    private final Set<SSLSocket> open = Collections.newSetFromMap(new ConcurrentHashMap<>());
    private final Map<String, Guest> guests = new ConcurrentHashMap<>();
    private final Map<String, Offer> offers = Collections.synchronizedMap(new LinkedHashMap<>());
    private final Map<String, Upload> incoming = new ConcurrentHashMap<>();
    private final List<JSONObject> received = Collections.synchronizedList(new ArrayList<>());
    private String secret = token(24), pin = pin();
    private int failures;
    private volatile long touched = System.nanoTime();
    private volatile boolean closed;

    DropRoom(String address, String pem, File hold, Phone phone) throws Exception {
        this.phone = phone;
        this.hold = hold;
        if (!hold.isDirectory() && !hold.mkdirs()) throw new IOException("No place for the room");
        server = (SSLServerSocket) context(pem).getServerSocketFactory().createServerSocket(0, 8, InetAddress.getByName(address));
        List<String> safe = new ArrayList<>();
        for (String protocol : server.getSupportedProtocols()) if (protocol.equals("TLSv1.2") || protocol.equals("TLSv1.3")) safe.add(protocol);
        server.setEnabledProtocols(safe.toArray(new String[0]));
        host = address + ":" + server.getLocalPort();
        url = "https://" + host + "/";
        Thread accept = new Thread(this::accept, "mo-drop"), watch = new Thread(this::watch, "mo-drop-watch");
        accept.setDaemon(true); watch.setDaemon(true);
        accept.start(); watch.start();
    }

    private static SSLContext context(String pem) throws Exception {
        byte[] key = block(pem, "PRIVATE KEY"), own = block(pem, "CERTIFICATE");
        PrivateKey secret = java.security.KeyFactory.getInstance("EC").generatePrivate(new PKCS8EncodedKeySpec(key));
        Certificate certificate = CertificateFactory.getInstance("X.509").generateCertificate(new ByteArrayInputStream(own));
        KeyStore store = KeyStore.getInstance(KeyStore.getDefaultType());
        store.load(null, null);
        store.setKeyEntry("room", secret, new char[0], new Certificate[]{certificate});
        KeyManagerFactory keys = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        keys.init(store, new char[0]);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), null, RANDOM);
        return context;
    }

    private static byte[] block(String pem, String kind) throws IOException {
        String first = "-----BEGIN " + kind + "-----", last = "-----END " + kind + "-----";
        int a = pem.indexOf(first), b = pem.indexOf(last);
        if (a < 0 || b < a) throw new IOException("No " + kind);
        String text = pem.substring(a + first.length(), b).replaceAll("\\s", ""), letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        int bits = 0, value = 0;
        for (char c : text.toCharArray()) {
            if (c == '=') break;
            value = value << 6 | letters.indexOf(c); bits += 6;
            if (bits >= 8) { bits -= 8; bytes.write(value >> bits); value &= (1 << bits) - 1; }
        }
        return bytes.toByteArray();
    }

    private static String token(int size) { byte[] b = new byte[size]; RANDOM.nextBytes(b); return hex(b); }
    private static String pin() { return String.format(Locale.ROOT, "%06d", RANDOM.nextInt(1_000_000)); }
    private static String hex(byte[] bytes) {
        StringBuilder text = new StringBuilder();
        for (byte b : bytes) text.append(Character.forDigit(b >> 4 & 15, 16)).append(Character.forDigit(b & 15, 16));
        return text.toString();
    }
    private static MessageDigest sha() { try { return MessageDigest.getInstance("SHA-256"); } catch (Exception e) { throw new IllegalStateException(e); } }
    private static boolean same(String a, String b) { return MessageDigest.isEqual(a.getBytes(StandardCharsets.UTF_8), b.getBytes(StandardCharsets.UTF_8)); }

    static String safeName(String name) {
        name = name.substring(Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\')) + 1).replaceAll("[:*?\"<>|\\x00-\\x1f\\u202a-\\u202e\\u2066-\\u2069]", "_").trim().replaceAll("^\\.+", "_").replaceAll("[. ]+$", "");
        while (name.getBytes(StandardCharsets.UTF_8).length > 200) { int dot = name.lastIndexOf('.'), cut = dot > 0 && name.length() - dot < 12 ? dot : name.length(); name = name.substring(0, name.offsetByCodePoints(cut, -1)) + name.substring(cut); }
        return name.isEmpty() ? "file" : name;
    }

    // What the person does on the phone -------------------------------------------

    void offer(String name, Source source) throws IOException {
        Offer offer = new Offer();
        offer.id = token(9); offer.name = name; offer.source = source; offer.stamp = source.stamp();
        MessageDigest hash = sha();
        try (InputStream in = source.open()) {
            byte[] part = new byte[262144];
            for (int n; (n = in.read(part)) >= 0; ) { hash.update(part, 0, n); offer.size += n; }
        }
        offer.sha256 = hex(hash.digest());
        offers.put(offer.id, offer);
        touched = System.nanoTime();
    }

    void withdraw(String id) { offers.remove(id); }

    void allow(String id, boolean yes) {
        for (Map.Entry<String, Guest> entry : guests.entrySet()) if (entry.getValue().id.equals(id)) { if (yes) entry.getValue().allowed = true; else guests.remove(entry.getKey()); }
        touched = System.nanoTime();
    }

    boolean closed() { return closed; }

    JSONObject status() throws JSONException {
        JSONArray people = new JSONArray(), out = new JSONArray(), in = new JSONArray(), done = new JSONArray();
        for (Guest g : guests.values()) people.put(new JSONObject().put("id", g.id).put("kind", g.kind).put("address", g.address).put("state", g.allowed ? "allowed" : "waiting"));
        synchronized (offers) { for (Offer o : offers.values()) out.put(new JSONObject().put("id", o.id).put("name", o.name).put("size", o.size).put("sent", o.sent)); }
        for (Upload u : incoming.values()) in.put(new JSONObject().put("name", u.name).put("size", u.size).put("done", u.done));
        synchronized (received) { for (JSONObject r : received) done.put(r); }
        synchronized (this) {
            return new JSONObject().put("url", url).put("link", url + "#" + secret).put("pin", pin).put("left", Math.max(0, (LIFE - (System.nanoTime() - touched) / 1_000_000) / 1000))
                    .put("guests", people).put("offers", out).put("incoming", in).put("received", done);
        }
    }

    void close() {
        synchronized (this) { if (closed) return; closed = true; }
        try { server.close(); } catch (IOException ignored) { }
        for (SSLSocket socket : open) quietly(socket);
        pool.shutdownNow();
        for (Upload upload : incoming.values()) try { upload.file.close(); } catch (IOException ignored) { }
        File[] left = hold.listFiles();
        if (left != null) for (File file : left) file.delete();
        hold.delete();
    }

    private static void quietly(SSLSocket socket) { try { socket.close(); } catch (IOException ignored) { } }

    // The listener ------------------------------------------------------------------

    private void watch() {
        while (!closed) {
            try { Thread.sleep(1000); } catch (InterruptedException e) { return; }
            if ((System.nanoTime() - touched) / 1_000_000 > LIFE) close();
        }
    }

    private void accept() {
        while (!closed) {
            try {
                SSLSocket socket = (SSLSocket) server.accept();
                open.add(socket);
                try { pool.execute(() -> serve(socket)); } catch (RejectedExecutionException busy) { open.remove(socket); quietly(socket); }
            } catch (IOException e) { if (closed) return; }
        }
    }

    private void serve(SSLSocket socket) {
        try {
            socket.setSoTimeout(30_000);
            InputStream in = new BufferedInputStream(socket.getInputStream(), 65536);
            OutputStream out = socket.getOutputStream();
            while (!closed) {
                Request request = head(in);
                if (request == null) return;
                request.in = in; request.out = out; request.address = socket.getInetAddress().getHostAddress();
                try { answer(request); } catch (JSONException | NumberFormatException e) { request.close = true; reply(request, 400, error("bad")); }
                out.flush();
                if (request.close || "close".equalsIgnoreCase(request.headers.get("connection"))) return;
            }
        } catch (Exception e) {
            // A guest that leaves in the middle of a request is not a failure of the room.
        } finally {
            open.remove(socket);
            quietly(socket);
        }
    }

    private static String line(InputStream in, int[] budget) throws IOException {
        ByteArrayOutputStream line = new ByteArrayOutputStream();
        for (int c; (c = in.read()) != '\n'; ) {
            if (c < 0) { if (line.size() == 0) return null; throw new EOFException(); }
            if (--budget[0] < 0) throw new IOException("Too long");
            if (c != '\r') line.write(c);
        }
        return new String(line.toByteArray(), StandardCharsets.ISO_8859_1);
    }

    private static Request head(InputStream in) throws IOException {
        int[] budget = {16384};
        String first = line(in, budget);
        if (first == null) return null;
        String[] words = first.split(" ");
        if (words.length != 3 || !words[2].startsWith("HTTP/1.")) throw new IOException("Not a request");
        Request request = new Request();
        request.method = words[0];
        int mark = words[1].indexOf('?');
        request.path = mark < 0 ? words[1] : words[1].substring(0, mark);
        request.query = mark < 0 ? "" : words[1].substring(mark + 1);
        for (String line; !(line = String.valueOf(line(in, budget))).isEmpty(); ) {
            int colon = line.indexOf(':');
            if (colon < 1) throw new IOException("Not a header");
            request.headers.put(line.substring(0, colon).trim().toLowerCase(Locale.ROOT), line.substring(colon + 1).trim());
        }
        return request;
    }

    private static JSONObject error(String what) throws JSONException { return new JSONObject().put("error", what); }
    private void reply(Request request, int code, JSONObject body) throws IOException { reply(request, code, body.toString().getBytes(StandardCharsets.UTF_8), "application/json; charset=utf-8", ""); }
    private void refuse(Request request, int code, String what) throws IOException, JSONException { request.close = true; reply(request, code, error(what)); }

    private void reply(Request request, int code, byte[] body, String type, String more) throws IOException {
        start(request, code, type, body.length, more);
        if (!request.method.equals("HEAD")) request.out.write(body);
    }

    private void start(Request request, int code, String type, long size, String more) throws IOException {
        request.out.write(("HTTP/1.1 " + code + " MoDrop\r\nServer: MoDrop\r\nContent-Type: " + type + "\r\nContent-Length: " + size + "\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nX-Frame-Options: DENY\r\n"
                + "Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; form-action 'none'; base-uri 'none'\r\n"
                + (request.close ? "Connection: close\r\n" : "") + more + "\r\n").getBytes(StandardCharsets.ISO_8859_1));
    }

    private byte[] body(Request request, int limit) throws IOException, JSONException {
        String length = request.headers.get("content-length");
        long size = length == null ? 0 : Long.parseLong(length);
        if (size < 0 || size > limit || request.headers.containsKey("transfer-encoding")) { refuse(request, 413, "size"); return null; }
        if ("100-continue".equalsIgnoreCase(request.headers.get("expect"))) request.out.write("HTTP/1.1 100 Continue\r\n\r\n".getBytes(StandardCharsets.ISO_8859_1));
        byte[] body = new byte[(int) size];
        for (int at = 0, n; at < body.length; at += n) if ((n = request.in.read(body, at, body.length - at)) < 0) throw new EOFException();
        return body;
    }

    // The same answers as the computer gives ------------------------------------------

    private void answer(Request r) throws Exception {
        String origin = r.headers.get("origin");
        if (!host.equals(r.headers.get("host")) || origin != null && !origin.equals("https://" + host)) { refuse(r, 403, "origin"); return; }
        switch (r.method) {
            case "GET": case "HEAD": get(r); return;
            case "POST": post(r); return;
            case "PUT": put(r); return;
            default: refuse(r, 405, "method");
        }
    }

    private Guest allowed(Request r) throws IOException, JSONException {
        Guest found = null;
        for (String part : String.valueOf(r.headers.get("cookie")).split(";")) {
            String[] pair = part.trim().split("=", 2);
            if (pair.length == 2 && pair[0].equals("modrop")) for (Map.Entry<String, Guest> entry : guests.entrySet()) if (same(entry.getKey(), pair[1])) found = entry.getValue();
        }
        if (found == null || !found.address.equals(r.address)) { refuse(r, 401, "pair"); return null; }
        if (!found.allowed) { r.close = !r.method.equals("GET"); reply(r, 403, error("waiting")); return null; }
        touched = System.nanoTime();
        return found;
    }

    private void get(Request r) throws Exception {
        String type = r.path.equals("/") ? "text/html; charset=utf-8" : r.path.equals("/drop.js") ? "text/javascript; charset=utf-8" : r.path.equals("/drop.css") ? "text/css" : null;
        if (type != null) {
            ByteArrayOutputStream page = new ByteArrayOutputStream();
            try (InputStream in = phone.page(r.path.equals("/") ? "index.html" : r.path.substring(1))) { byte[] part = new byte[8192]; for (int n; (n = in.read(part)) >= 0; ) page.write(part, 0, n); }
            reply(r, 200, page.toByteArray(), type, "");
        } else if (r.path.equals("/state")) {
            if (allowed(r) == null) return;
            JSONArray files = new JSONArray(), done = new JSONArray();
            synchronized (offers) { for (Offer o : offers.values()) files.put(new JSONObject().put("id", o.id).put("name", o.name).put("size", o.size).put("sha256", o.sha256)); }
            synchronized (received) { for (JSONObject f : received) done.put(new JSONObject().put("name", f.getString("name")).put("size", f.getLong("size")).put("sha256", f.getString("sha256"))); }
            reply(r, 200, new JSONObject().put("files", files).put("received", done));
        } else if (r.path.startsWith("/file/")) {
            if (allowed(r) != null) send(r, offers.get(r.path.substring(6)));
        } else reply(r, 404, error("missing"));
    }

    private void send(Request r, Offer offer) throws Exception {
        if (offer == null) { reply(r, 404, error("missing")); return; }
        InputStream file;
        try {
            if (!offer.stamp.equals(offer.source.stamp())) { reply(r, 410, error("changed")); return; }
            file = offer.source.open();
        } catch (IOException | SecurityException e) { reply(r, 410, error("gone")); return; }
        try (InputStream in = file) {
            long first = 0, last = offer.size - 1;
            String span = r.headers.get("range"), more = "";
            if (span != null) {
                String[] ends = span.replaceFirst("^bytes=", "").split("-", 2);
                try {
                    first = ends[0].isEmpty() ? Math.max(0, offer.size - Long.parseLong(ends[1])) : Long.parseLong(ends[0]);
                    if (!ends[0].isEmpty() && ends.length > 1 && !ends[1].isEmpty()) last = Math.min(last, Long.parseLong(ends[1]));
                } catch (RuntimeException e) { first = offer.size; }
                if (first < 0 || first > last) { reply(r, 416, error("range")); return; }
                more = "Content-Range: bytes " + first + "-" + last + "/" + offer.size + "\r\n";
            }
            start(r, span == null ? 200 : 206, "application/octet-stream", Math.max(0, last - first + 1), more + "Accept-Ranges: bytes\r\nX-SHA256: " + offer.sha256
                    + "\r\nContent-Disposition: attachment; filename*=UTF-8''" + URLEncoder.encode(offer.name, "UTF-8").replace("+", "%20") + "\r\n");
            if (r.method.equals("HEAD")) return;
            for (long left = first; left > 0; ) { long n = in.skip(left); if (n <= 0) { if (in.read() < 0) throw new EOFException(); n = 1; } left -= n; }
            byte[] part = new byte[262144];
            for (long left = last - first + 1; left > 0; ) {
                int n = in.read(part, 0, (int) Math.min(part.length, left));
                if (n < 0 || closed) throw new EOFException();
                r.out.write(part, 0, n);
                left -= n;
                offer.sent = Math.max(offer.sent, last + 1 - left);
                touched = System.nanoTime();
            }
        }
    }

    private synchronized String join(String proof, String address, String agent) {
        if (failures >= 5 || closed) return null;
        if (!(same(proof, secret) | same(proof, pin))) {
            if (++failures >= 5) { Thread end = new Thread(this::close); end.setDaemon(true); end.start(); }
            return null;
        }
        Guest guest = new Guest();
        guest.id = token(4); guest.address = address;
        guest.kind = agent.contains("iPhone") ? "iPhone" : agent.contains("iPad") ? "iPad" : agent.contains("Android") ? "Android" : agent.contains("Windows") ? "Windows" : agent.contains("Mac OS") ? "Mac" : "Browser";
        String token = token(32);
        guests.put(token, guest);
        // A used code never works twice.
        pin = pin(); secret = token(24);
        return token;
    }

    private void post(Request r) throws Exception {
        if (r.path.equals("/pair")) {
            byte[] data = body(r, 1024);
            if (data == null) return;
            String proof = new JSONObject(new String(data, StandardCharsets.UTF_8)).getString("proof");
            String token = join(proof.substring(0, Math.min(100, proof.length())), r.address, String.valueOf(r.headers.get("user-agent")));
            if (token == null) { Thread.sleep(600); reply(r, 403, error("code").put("left", Math.max(0, 5 - failures))); return; }
            reply(r, 200, "{\"ok\": true}".getBytes(StandardCharsets.UTF_8), "application/json; charset=utf-8", "Set-Cookie: modrop=" + token + "; Secure; HttpOnly; SameSite=Strict; Path=/\r\n");
            return;
        }
        Guest guest = allowed(r);
        if (guest == null) return;
        if (!r.path.equals("/begin")) { refuse(r, 404, "missing"); return; }
        byte[] data = body(r, 4096);
        if (data == null) return;
        JSONObject wanted = new JSONObject(new String(data, StandardCharsets.UTF_8));
        String name = safeName(wanted.getString("name"));
        long size = wanted.getLong("size");
        if (size < 0 || size > MAX_FILE) { reply(r, 413, error("size")); return; }
        String id = hex(sha().digest((guest.id + "|" + name + "|" + size + "|" + wanted.optString("stamp")).getBytes(StandardCharsets.UTF_8))).substring(0, 24);
        Upload upload;
        synchronized (incoming) {
            upload = incoming.get(id);
            if (upload == null) {
                // The file is kept twice for a moment: here until it is complete, then in its own place.
                if (size > (hold.getUsableSpace() - (256L << 20)) / 2) { reply(r, 507, error("space")); return; }
                if (incoming.size() >= 20) { reply(r, 429, error("busy")); return; }
                upload = new Upload();
                upload.id = id; upload.name = name; upload.size = size; upload.guest = guest.id; upload.path = new File(hold, id); upload.file = new RandomAccessFile(upload.path, "rw"); upload.hash = sha();
                upload.file.setLength(0);
                incoming.put(id, upload);
            }
        }
        reply(r, 200, new JSONObject().put("id", id).put("offset", upload.done).put("piece", PIECE));
    }

    private void put(Request r) throws Exception {
        Guest guest = allowed(r);
        if (guest == null) return;
        Upload upload = r.path.startsWith("/up/") ? incoming.get(r.path.substring(4)) : null;
        if (upload == null || !upload.guest.equals(guest.id)) { refuse(r, 404, "missing"); return; }
        byte[] data = body(r, PIECE);
        if (data == null) return;
        long offset = r.query.startsWith("offset=") ? Long.parseLong(r.query.substring(7)) : -1;
        String whole;
        synchronized (upload) {
            if (offset != upload.done || offset + data.length > upload.size) { reply(r, 409, new JSONObject().put("offset", upload.done)); return; }
            if (!hex(sha().digest(data)).equalsIgnoreCase(r.headers.get("x-sha256"))) { reply(r, 422, error("digest").put("offset", upload.done)); return; }
            upload.file.seek(offset);
            upload.file.write(data);
            upload.hash.update(data);
            upload.done += data.length;
            touched = System.nanoTime();
            if (upload.done < upload.size) { reply(r, 200, new JSONObject().put("offset", upload.done)); return; }
            upload.file.getFD().sync();
            upload.file.close();
            whole = hex(upload.hash.digest());
            try { received.add(phone.keep(upload.path, upload.name, whole).put("sha256", whole)); }
            finally { incoming.remove(upload.id); upload.path.delete(); }
        }
        reply(r, 200, new JSONObject().put("offset", upload.done).put("sha256", whole));
    }
}
