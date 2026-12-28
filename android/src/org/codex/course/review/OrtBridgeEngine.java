package org.codex.course.review;

import ai.onnxruntime.OnnxJavaType;
import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OnnxValue;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtException;
import ai.onnxruntime.OrtProvider;
import ai.onnxruntime.OrtSession;
import ai.onnxruntime.TensorInfo;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Pure-Java ONNX Runtime multi-model, multi-type tensor inference engine with a
 * zero-Base64 binary HTTP/1.1 loopback bridge (127.0.0.1:<ephemeralPort>).
 *
 * Wire format ("ORT1") for POST /run request & response bodies:
 *   [0..3]  ASCII "ORT1"
 *   [4..7]  uint32 little-endian headerLength (padded with trailing spaces so (8 + headerLength) % 8 == 0)
 *   [8..8+headerLength-1] UTF-8 JSON header
 *   [8+headerLength..]    8-byte aligned raw little-endian tensor payloads
 *
 * Supports float32, int64, int32, uint8, int8, bool named inputs & named outputs.
 */
final class OrtBridgeEngine {
    static final String ALLOWED_ORIGIN = "https://appassets.androidplatform.net";
    private static final int MAX_BODY_BYTES = 64 * 1024 * 1024;
    private static final int MAX_HEADER_BYTES = 1024 * 1024;
    private static final int MAX_TENSORS = 32;

    interface ModelSource {
        File resolveModel(String modelName) throws IOException;
    }

    private static final class SessionEntry {
        final OrtSession session;
        final String backend;
        SessionEntry(OrtSession session, String backend) {
            this.session = session;
            this.backend = backend;
        }
    }

    private final ModelSource modelSource;
    private final String token;
    private final byte[] tokenBytes;
    private final Object sessionLock = new Object();
    private final Map<String, SessionEntry> sessions = new HashMap<>();
    private final ExecutorService httpPool = Executors.newCachedThreadPool();

    private volatile OrtEnvironment env;
    private volatile ServerSocket server;
    private volatile int port = -1;
    private volatile int threads = 2;
    private volatile boolean useNnapi = false;
    private volatile boolean nnapiFailed = false;
    private volatile boolean xnnpackFailed = false;
    private volatile String activeBackend = "cpu";
    private volatile boolean closed = false;

    OrtBridgeEngine(ModelSource modelSource) {
        this.modelSource = modelSource;
        byte[] raw = new byte[32];
        new SecureRandom().nextBytes(raw);
        StringBuilder sb = new StringBuilder(64);
        for (byte b : raw) sb.append(String.format(Locale.ROOT, "%02x", b & 0xff));
        this.token = sb.toString();
        this.tokenBytes = ("Bearer " + this.token).getBytes(StandardCharsets.UTF_8);
    }

    int getPort() { return port; }
    String getToken() { return token; }
    String getBackend() { return activeBackend; }
    int getThreads() { return threads; }

    static List<String> availableProviderNames() {
        List<String> out = new ArrayList<>();
        try {
            EnumSet<OrtProvider> providers = OrtEnvironment.getAvailableProviders();
            if (providers != null) {
                for (OrtProvider p : providers) out.add(p.getName());
            }
        } catch (Throwable ignored) {}
        return out;
    }

    synchronized void start(int requestedThreads, boolean enableNnapi, List<String> preloadModels) throws Exception {
        if (closed) throw new IllegalStateException("Engine is closed");
        this.threads = Math.max(1, Math.min(4, requestedThreads));
        this.useNnapi = enableNnapi;
        if (this.env == null) {
            this.env = OrtEnvironment.getEnvironment();
        }
        if (this.server == null) {
            InetAddress loopback = InetAddress.getByAddress(new byte[]{127, 0, 0, 1});
            ServerSocket ss = new ServerSocket(0, 16, loopback);
            this.server = ss;
            this.port = ss.getLocalPort();
            Thread acceptThread = new Thread(this::acceptLoop, "OrtBridgeAccept");
            acceptThread.setDaemon(true);
            acceptThread.start();
        }
        if (preloadModels != null) {
            for (String model : preloadModels) {
                if (model != null && !model.isEmpty()) {
                    SessionEntry entry = getOrCreateSession(model, false);
                    this.activeBackend = entry.backend;
                }
            }
        }
    }

    void resetSessions() {
        synchronized (sessionLock) {
            for (SessionEntry entry : sessions.values()) {
                try { entry.session.close(); } catch (Throwable ignored) {}
            }
            sessions.clear();
        }
    }

    void close() {
        closed = true;
        ServerSocket ss = server;
        server = null;
        port = -1;
        if (ss != null) {
            try { ss.close(); } catch (IOException ignored) {}
        }
        resetSessions();
        httpPool.shutdownNow();
    }

    private SessionEntry getOrCreateSession(String modelName, boolean forceCpu) throws Exception {
        if (modelName == null || !modelName.matches("[A-Za-z0-9_.-]{1,64}")) {
            throw new IllegalArgumentException("Invalid model name");
        }
        synchronized (sessionLock) {
            String key = modelName + (forceCpu ? ":cpu" : "");
            SessionEntry cached = sessions.get(key);
            if (cached != null) return cached;

            File file = modelSource.resolveModel(modelName);
            if (file == null || !file.isFile()) {
                throw new IOException("Model not found: " + modelName);
            }
            if (env == null) env = OrtEnvironment.getEnvironment();

            EnumSet<OrtProvider> providers = null;
            try { providers = OrtEnvironment.getAvailableProviders(); } catch (Throwable ignored) {}
            boolean hasXnnpack = providers != null && providers.contains(OrtProvider.XNNPACK);
            boolean hasNnapi = providers != null && providers.contains(OrtProvider.NNAPI);
            boolean isInt8 = modelName.toLowerCase(Locale.ROOT).contains("int8")
                || file.getName().toLowerCase(Locale.ROOT).contains("int8");

            // Optional NNAPI (off by default, auto-fallback on error)
            if (!forceCpu && useNnapi && !nnapiFailed && hasNnapi && !isInt8) {
                try (OrtSession.SessionOptions opts = baseOptions(threads, false)) {
                    opts.addNnapi();
                    OrtSession s = env.createSession(file.getAbsolutePath(), opts);
                    SessionEntry entry = new SessionEntry(s, "nnapi");
                    sessions.put(key, entry);
                    activeBackend = "nnapi";
                    return entry;
                } catch (Throwable t) {
                    nnapiFailed = true;
                }
            }

            // Default fast path: XNNPACK multi-threaded CPU EP (with automatic CPU fallback)
            if (!forceCpu && !xnnpackFailed && hasXnnpack) {
                try (OrtSession.SessionOptions opts = baseOptions(threads, true)) {
                    opts.addXnnpack(Collections.singletonMap("intra_op_num_threads", String.valueOf(threads)));
                    OrtSession s = env.createSession(file.getAbsolutePath(), opts);
                    SessionEntry entry = new SessionEntry(s, "xnnpack");
                    sessions.put(key, entry);
                    activeBackend = "xnnpack";
                    return entry;
                } catch (Throwable t) {
                    // XNNPACK may reject certain int64/custom graphs; fall back cleanly to CPU EP
                    if (modelName.equals("det") || modelName.equals("rec")) {
                        xnnpackFailed = true;
                    }
                }
            }

            // Stable multi-threaded CPU EP with Arena + Memory Pattern + ALL_OPT
            try (OrtSession.SessionOptions opts = baseOptions(threads, false)) {
                OrtSession s = env.createSession(file.getAbsolutePath(), opts);
                SessionEntry entry = new SessionEntry(s, "cpu");
                sessions.put(key, entry);
                if (!forceCpu) activeBackend = "cpu";
                return entry;
            }
        }
    }

    private static OrtSession.SessionOptions baseOptions(int numThreads, boolean forXnnpack) throws OrtException {
        OrtSession.SessionOptions opts = new OrtSession.SessionOptions();
        opts.setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT);
        opts.setExecutionMode(OrtSession.SessionOptions.ExecutionMode.SEQUENTIAL);
        opts.setIntraOpNumThreads(numThreads);
        opts.setInterOpNumThreads(1);
        opts.setCPUArenaAllocator(true);
        opts.setMemoryPatternOptimization(true);
        if (forXnnpack) {
            try { opts.addConfigEntry("session.intra_op.allow_spinning", "0"); } catch (OrtException ignored) {}
        }
        return opts;
    }

    private void acceptLoop() {
        while (!closed) {
            ServerSocket ss = server;
            if (ss == null || ss.isClosed()) break;
            try {
                Socket sock = ss.accept();
                sock.setTcpNoDelay(true);
                sock.setSoTimeout(30000);
                httpPool.execute(() -> handleConnection(sock));
            } catch (SocketException se) {
                if (closed) break;
            } catch (IOException ignored) {
                if (closed) break;
            }
        }
    }

    private void handleConnection(Socket sock) {
        try (Socket s = sock;
             BufferedInputStream in = new BufferedInputStream(s.getInputStream(), 65536);
             BufferedOutputStream out = new BufferedOutputStream(s.getOutputStream(), 65536)) {
            while (!closed) {
                String requestLine = readLine(in);
                if (requestLine == null) break;
                if (requestLine.isEmpty()) continue;

                String[] parts = requestLine.split(" ");
                if (parts.length < 2) {
                    writeResponse(out, 400, "Bad Request", "text/plain; charset=utf-8",
                        "Bad Request".getBytes(StandardCharsets.UTF_8), null, false);
                    break;
                }
                String method = parts[0];
                String path = parts[1];
                int qIdx = path.indexOf('?');
                if (qIdx >= 0) path = path.substring(0, qIdx);

                Map<String, String> headers = new HashMap<>();
                String line;
                int headerLines = 0;
                while ((line = readLine(in)) != null && !line.isEmpty()) {
                    if (++headerLines > 64) break;
                    int colon = line.indexOf(':');
                    if (colon > 0) {
                        headers.put(line.substring(0, colon).trim().toLowerCase(Locale.ROOT),
                            line.substring(colon + 1).trim());
                    }
                }
                if (line == null) break;

                String origin = headers.get("origin");
                boolean keepAlive = !"close".equalsIgnoreCase(headers.get("connection"));
                int contentLength = 0;
                String cl = headers.get("content-length");
                if (cl != null) {
                    try { contentLength = Integer.parseInt(cl); }
                    catch (NumberFormatException e) { contentLength = -1; }
                }
                if (contentLength < 0 || contentLength > MAX_BODY_BYTES) {
                    writeResponse(out, 413, "Payload Too Large", "text/plain; charset=utf-8",
                        "Payload Too Large".getBytes(StandardCharsets.UTF_8), origin, false);
                    break;
                }

                // Origin guard: only allow our WebView origin (or absent Origin for native/unit tests)
                if (origin != null && !origin.isEmpty() && !ALLOWED_ORIGIN.equals(origin) && !"null".equals(origin)) {
                    drain(in, contentLength);
                    writeResponse(out, 403, "Forbidden", "text/plain; charset=utf-8",
                        "Forbidden origin".getBytes(StandardCharsets.UTF_8), null, false);
                    break;
                }

                if ("OPTIONS".equals(method)) {
                    drain(in, contentLength);
                    writeCorsPreflight(out, origin, keepAlive);
                    if (!keepAlive) break;
                    continue;
                }

                // Constant-time Bearer token check
                String auth = headers.get("authorization");
                byte[] gotAuth = auth == null ? new byte[0] : auth.getBytes(StandardCharsets.UTF_8);
                if (!MessageDigest.isEqual(gotAuth, tokenBytes)) {
                    drain(in, contentLength);
                    writeResponse(out, 403, "Forbidden", "text/plain; charset=utf-8",
                        "Unauthorized".getBytes(StandardCharsets.UTF_8), origin, false);
                    break;
                }

                byte[] body = contentLength > 0 ? readExact(in, contentLength) : new byte[0];

                if ("GET".equals(method) && "/health".equals(path)) {
                    String json = "{\"ok\":true,\"protocol\":2,\"backend\":" + jsonQuote(activeBackend)
                        + ",\"threads\":" + threads + "}";
                    writeResponse(out, 200, "OK", "application/json; charset=utf-8",
                        json.getBytes(StandardCharsets.UTF_8), origin, keepAlive);
                } else if ("POST".equals(method) && "/run".equals(path)) {
                    try {
                        byte[] resp = executeBinaryRun(body);
                        writeResponse(out, 200, "OK", "application/octet-stream", resp, origin, keepAlive);
                    } catch (Throwable t) {
                        String msg = t.getMessage() != null ? t.getMessage() : t.getClass().getSimpleName();
                        String err = "{\"error\":" + jsonQuote(msg) + "}";
                        writeResponse(out, 500, "Internal Server Error", "application/json; charset=utf-8",
                            err.getBytes(StandardCharsets.UTF_8), origin, keepAlive);
                    }
                } else {
                    writeResponse(out, 404, "Not Found", "text/plain; charset=utf-8",
                        "Not Found".getBytes(StandardCharsets.UTF_8), origin, keepAlive);
                }
                if (!keepAlive) break;
            }
        } catch (IOException ignored) {
        }
    }

    /**
     * Executes a single "ORT1" binary request and returns an "ORT1" binary response.
     * Package-private so unit tests can also invoke it directly or over HTTP.
     */
    byte[] executeBinaryRun(byte[] body) throws Exception {
        if (body == null || body.length < 10) {
            throw new IllegalArgumentException("Frame too short");
        }
        if (body[0] != 'O' || body[1] != 'R' || body[2] != 'T' || body[3] != '1') {
            throw new IllegalArgumentException("Invalid ORT1 magic");
        }
        int headerLen = ByteBuffer.wrap(body, 4, 4).order(ByteOrder.LITTLE_ENDIAN).getInt();
        if (headerLen <= 0 || headerLen > MAX_HEADER_BYTES || 8 + headerLen > body.length) {
            throw new IllegalArgumentException("Invalid ORT1 header length");
        }
        int payloadStart = 8 + headerLen;
        int payloadAvailable = body.length - payloadStart;
        String headerStr = new String(body, 8, headerLen, StandardCharsets.UTF_8);
        Map<String, Object> req = asMap(SimpleJson.parse(headerStr));

        String modelName = asString(req.get("model"));
        List<Object> inputsList = asList(req.get("inputs"));
        if (inputsList == null || inputsList.isEmpty() || inputsList.size() > MAX_TENSORS) {
            throw new IllegalArgumentException("Invalid inputs list");
        }
        List<Object> requestedOutputsRaw = asList(req.get("outputs"));
        Set<String> requestedOutputs = null;
        if (requestedOutputsRaw != null && !requestedOutputsRaw.isEmpty()) {
            requestedOutputs = new LinkedHashSet<>();
            for (Object o : requestedOutputsRaw) {
                String s = asString(o);
                if (s != null && !s.isEmpty()) requestedOutputs.add(s);
            }
        }

        boolean hasNonFloat = false;
        for (Object item : inputsList) {
            Map<String, Object> m = asMap(item);
            String type = asString(m.get("type"));
            if (type != null && !"float32".equals(type)) {
                hasNonFloat = true;
                break;
            }
        }

        try {
            return runWithSession(modelName, inputsList, requestedOutputs, body, payloadStart, payloadAvailable, hasNonFloat);
        } catch (OrtException oe) {
            if (hasNonFloat) throw oe;
            // Automatic fallback to CPU EP if NNAPI / XNNPACK fails at runtime
            if (!"cpu".equals(activeBackend)) {
                if ("nnapi".equals(activeBackend)) nnapiFailed = true;
                else if ("xnnpack".equals(activeBackend)) xnnpackFailed = true;
                resetSessions();
                return runWithSession(modelName, inputsList, requestedOutputs, body, payloadStart, payloadAvailable, true);
            }
            throw oe;
        }
    }

    private byte[] runWithSession(
        String modelName,
        List<Object> inputsList,
        Set<String> requestedOutputs,
        byte[] body,
        int payloadStart,
        int payloadAvailable,
        boolean forceCpu
    ) throws Exception {
        SessionEntry entry = getOrCreateSession(modelName, forceCpu);
        OrtSession session = entry.session;
        String firstInputName = null;
        Set<String> inputNames = session.getInputNames();
        if (inputNames != null && !inputNames.isEmpty()) {
            firstInputName = inputNames.iterator().next();
        }

        Map<String, OnnxTensor> feeds = new LinkedHashMap<>();
        try {
            for (Object item : inputsList) {
                Map<String, Object> spec = asMap(item);
                String name = asString(spec.get("name"));
                if ("__first__".equals(name)) name = firstInputName;
                if (name == null || name.isEmpty()) {
                    throw new IllegalArgumentException("Missing input name");
                }
                String typeStr = asString(spec.get("type"));
                if (typeStr == null || typeStr.isEmpty()) typeStr = "float32";
                OnnxJavaType javaType = parseJavaType(typeStr);
                int elemBytes = elementByteSize(javaType);

                List<Object> dimsRaw = asList(spec.get("dims"));
                if (dimsRaw == null || dimsRaw.isEmpty() || dimsRaw.size() > 8) {
                    throw new IllegalArgumentException("Invalid dims for " + name);
                }
                long[] dims = new long[dimsRaw.size()];
                long elemCount = 1;
                for (int i = 0; i < dims.length; i++) {
                    long d = asLong(dimsRaw.get(i));
                    if (d < 0 || d > 16000000L) throw new IllegalArgumentException("Dim out of range");
                    dims[i] = d;
                    elemCount *= d;
                    if (elemCount > 16000000L) throw new IllegalArgumentException("Tensor too large");
                }

                int byteOffset = (int) asLong(spec.get("byteOffset"));
                int byteLength = (int) asLong(spec.get("byteLength"));
                long expectedBytes = elemCount * elemBytes;
                if (byteOffset < 0 || byteLength < 0 || byteLength != expectedBytes
                    || byteOffset + byteLength > payloadAvailable) {
                    throw new IllegalArgumentException("Byte range mismatch for " + name
                        + " expected=" + expectedBytes + " got=" + byteLength);
                }

                ByteBuffer direct = ByteBuffer.allocateDirect(byteLength).order(ByteOrder.LITTLE_ENDIAN);
                direct.put(body, payloadStart + byteOffset, byteLength);
                direct.flip();
                OnnxTensor tensor = OnnxTensor.createTensor(env, direct, dims, javaType);
                feeds.put(name, tensor);
            }

            OrtSession.Result result = (requestedOutputs != null && !requestedOutputs.isEmpty())
                ? session.run(feeds, requestedOutputs)
                : session.run(feeds);

            try {
                ByteArrayOutputStream payloadOut = new ByteArrayOutputStream();
                StringBuilder outJson = new StringBuilder();
                outJson.append("{\"backend\":").append(jsonQuote(entry.backend))
                    .append(",\"threads\":").append(threads)
                    .append(",\"outputs\":[");
                boolean first = true;
                for (Map.Entry<String, OnnxValue> kv : result) {
                    OnnxValue val = kv.getValue();
                    if (!(val instanceof OnnxTensor)) {
                        throw new IllegalStateException("Unsupported non-tensor output: " + kv.getKey());
                    }
                    OnnxTensor outTensor = (OnnxTensor) val;
                    TensorInfo info = outTensor.getInfo();
                    String outType = formatJavaType(info.type);
                    long[] outDims = info.getShape();
                    ByteBuffer bb = outTensor.getByteBuffer();
                    if (bb == null) throw new IllegalStateException("Null byte buffer for " + kv.getKey());
                    int byteLen = bb.remaining();
                    // Align each output tensor to an 8-byte boundary for zero-copy BigInt64Array/Float32Array views in JS
                    while ((payloadOut.size() & 7) != 0) payloadOut.write(0);
                    int byteOffset = payloadOut.size();
                    if (bb.hasArray()) {
                        payloadOut.write(bb.array(), bb.arrayOffset() + bb.position(), byteLen);
                    } else {
                        byte[] tmp = new byte[byteLen];
                        bb.get(tmp);
                        payloadOut.write(tmp);
                    }

                    if (!first) outJson.append(',');
                    first = false;
                    outJson.append("{\"name\":").append(jsonQuote(kv.getKey()))
                        .append(",\"type\":").append(jsonQuote(outType))
                        .append(",\"dims\":[");
                    for (int i = 0; i < outDims.length; i++) {
                        if (i > 0) outJson.append(',');
                        outJson.append(outDims[i]);
                    }
                    outJson.append("],\"byteOffset\":").append(byteOffset)
                        .append(",\"byteLength\":").append(byteLen).append('}');
                }
                outJson.append("]}");

                byte[] headerBytes = outJson.toString().getBytes(StandardCharsets.UTF_8);
                int pad = (8 - ((8 + headerBytes.length) & 7)) & 7;
                int paddedHeaderLen = headerBytes.length + pad;
                byte[] payloadBytes = payloadOut.toByteArray();

                ByteBuffer frame = ByteBuffer.allocate(8 + paddedHeaderLen + payloadBytes.length)
                    .order(ByteOrder.LITTLE_ENDIAN);
                frame.put((byte) 'O').put((byte) 'R').put((byte) 'T').put((byte) '1');
                frame.putInt(paddedHeaderLen);
                frame.put(headerBytes);
                for (int i = 0; i < pad; i++) frame.put((byte) ' ');
                frame.put(payloadBytes);
                return frame.array();
            } finally {
                result.close();
            }
        } finally {
            for (OnnxTensor t : feeds.values()) {
                try { t.close(); } catch (Throwable ignored) {}
            }
        }
    }

    private static OnnxJavaType parseJavaType(String type) {
        switch (type) {
            case "float32": return OnnxJavaType.FLOAT;
            case "int64": return OnnxJavaType.INT64;
            case "int32": return OnnxJavaType.INT32;
            case "uint8": return OnnxJavaType.UINT8;
            case "int8": return OnnxJavaType.INT8;
            case "bool": return OnnxJavaType.BOOL;
            default: throw new IllegalArgumentException("Unsupported tensor type: " + type);
        }
    }

    private static String formatJavaType(OnnxJavaType type) {
        if (type == OnnxJavaType.FLOAT) return "float32";
        if (type == OnnxJavaType.INT64) return "int64";
        if (type == OnnxJavaType.INT32) return "int32";
        if (type == OnnxJavaType.UINT8) return "uint8";
        if (type == OnnxJavaType.INT8) return "int8";
        if (type == OnnxJavaType.BOOL) return "bool";
        throw new IllegalArgumentException("Unsupported output tensor type: " + type);
    }

    private static int elementByteSize(OnnxJavaType type) {
        if (type == OnnxJavaType.FLOAT || type == OnnxJavaType.INT32) return 4;
        if (type == OnnxJavaType.INT64) return 8;
        if (type == OnnxJavaType.UINT8 || type == OnnxJavaType.INT8 || type == OnnxJavaType.BOOL) return 1;
        throw new IllegalArgumentException("Unsupported tensor type size: " + type);
    }

    private static void writeCorsPreflight(OutputStream out, String origin, boolean keepAlive) throws IOException {
        StringBuilder sb = new StringBuilder();
        sb.append("HTTP/1.1 204 No Content\r\n");
        appendCorsHeaders(sb, origin);
        sb.append("Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n");
        sb.append("Access-Control-Allow-Headers: Authorization, Content-Type\r\n");
        sb.append("Access-Control-Allow-Private-Network: true\r\n");
        sb.append("Access-Control-Max-Age: 86400\r\n");
        sb.append("Content-Length: 0\r\n");
        sb.append("Connection: ").append(keepAlive ? "keep-alive" : "close").append("\r\n\r\n");
        out.write(sb.toString().getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }

    private static void writeResponse(
        OutputStream out, int code, String reason, String contentType,
        byte[] body, String origin, boolean keepAlive
    ) throws IOException {
        StringBuilder sb = new StringBuilder();
        sb.append("HTTP/1.1 ").append(code).append(' ').append(reason).append("\r\n");
        appendCorsHeaders(sb, origin);
        sb.append("Content-Type: ").append(contentType).append("\r\n");
        sb.append("Cache-Control: no-store\r\n");
        sb.append("Content-Length: ").append(body.length).append("\r\n");
        sb.append("Connection: ").append(keepAlive ? "keep-alive" : "close").append("\r\n\r\n");
        out.write(sb.toString().getBytes(StandardCharsets.US_ASCII));
        if (body.length > 0) out.write(body);
        out.flush();
    }

    private static void appendCorsHeaders(StringBuilder sb, String origin) {
        if (origin != null && (ALLOWED_ORIGIN.equals(origin) || "null".equals(origin))) {
            sb.append("Access-Control-Allow-Origin: ").append(origin).append("\r\n");
            sb.append("Access-Control-Allow-Private-Network: true\r\n");
            sb.append("Vary: Origin\r\n");
        }
    }

    private static String readLine(InputStream in) throws IOException {
        ByteArrayOutputStream buf = new ByteArrayOutputStream(128);
        int b;
        boolean any = false;
        while ((b = in.read()) != -1) {
            any = true;
            if (b == '\n') break;
            if (b != '\r') {
                buf.write(b);
                if (buf.size() > 8192) throw new IOException("Header line too long");
            }
        }
        if (!any && buf.size() == 0) return null;
        return new String(buf.toByteArray(), StandardCharsets.US_ASCII);
    }

    private static byte[] readExact(InputStream in, int length) throws IOException {
        byte[] data = new byte[length];
        int offset = 0;
        while (offset < length) {
            int n = in.read(data, offset, length - offset);
            if (n < 0) throw new EOFException("Unexpected EOF");
            offset += n;
        }
        return data;
    }

    private static void drain(InputStream in, int length) throws IOException {
        int remaining = length;
        byte[] skip = new byte[4096];
        while (remaining > 0) {
            int n = in.read(skip, 0, Math.min(skip.length, remaining));
            if (n < 0) break;
            remaining -= n;
        }
    }

    static String jsonQuote(String s) {
        if (s == null) return "null";
        StringBuilder sb = new StringBuilder(s.length() + 2);
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) sb.append(String.format(Locale.ROOT, "\\u%04x", (int) c));
                    else sb.append(c);
            }
        }
        sb.append('"');
        return sb.toString();
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> asMap(Object o) {
        if (o instanceof Map) return (Map<String, Object>) o;
        throw new IllegalArgumentException("Expected JSON object");
    }

    @SuppressWarnings("unchecked")
    private static List<Object> asList(Object o) {
        if (o == null) return null;
        if (o instanceof List) return (List<Object>) o;
        throw new IllegalArgumentException("Expected JSON array");
    }

    private static String asString(Object o) {
        return o == null ? null : String.valueOf(o);
    }

    private static long asLong(Object o) {
        if (o instanceof Number) return ((Number) o).longValue();
        throw new IllegalArgumentException("Expected JSON number");
    }

    /** Minimal zero-dependency JSON parser so OrtBridgeEngine runs on both Android ART and standard JVM. */
    static final class SimpleJson {
        private final String s;
        private int pos;
        private SimpleJson(String s) { this.s = s; }

        static Object parse(String text) {
            SimpleJson p = new SimpleJson(text);
            Object v = p.readValue();
            p.skipWs();
            if (p.pos != p.s.length()) throw new IllegalArgumentException("Trailing JSON content");
            return v;
        }

        private void skipWs() {
            while (pos < s.length()) {
                char c = s.charAt(pos);
                if (c == ' ' || c == '\t' || c == '\r' || c == '\n') pos++;
                else break;
            }
        }

        private Object readValue() {
            skipWs();
            if (pos >= s.length()) throw new IllegalArgumentException("Unexpected end of JSON");
            char c = s.charAt(pos);
            if (c == '{') return readObject();
            if (c == '[') return readArray();
            if (c == '"') return readString();
            if (c == 't' && s.startsWith("true", pos)) { pos += 4; return Boolean.TRUE; }
            if (c == 'f' && s.startsWith("false", pos)) { pos += 5; return Boolean.FALSE; }
            if (c == 'n' && s.startsWith("null", pos)) { pos += 4; return null; }
            if (c == '-' || (c >= '0' && c <= '9')) return readNumber();
            throw new IllegalArgumentException("Unexpected JSON char: " + c);
        }

        private Map<String, Object> readObject() {
            pos++; // '{'
            Map<String, Object> map = new LinkedHashMap<>();
            skipWs();
            if (pos < s.length() && s.charAt(pos) == '}') { pos++; return map; }
            while (true) {
                skipWs();
                String key = readString();
                skipWs();
                if (pos >= s.length() || s.charAt(pos) != ':') throw new IllegalArgumentException("Expected ':'");
                pos++;
                map.put(key, readValue());
                skipWs();
                if (pos >= s.length()) throw new IllegalArgumentException("Unterminated object");
                char next = s.charAt(pos++);
                if (next == '}') return map;
                if (next != ',') throw new IllegalArgumentException("Expected ',' or '}'");
            }
        }

        private List<Object> readArray() {
            pos++; // '['
            List<Object> list = new ArrayList<>();
            skipWs();
            if (pos < s.length() && s.charAt(pos) == ']') { pos++; return list; }
            while (true) {
                list.add(readValue());
                skipWs();
                if (pos >= s.length()) throw new IllegalArgumentException("Unterminated array");
                char next = s.charAt(pos++);
                if (next == ']') return list;
                if (next != ',') throw new IllegalArgumentException("Expected ',' or ']'");
            }
        }

        private String readString() {
            if (pos >= s.length() || s.charAt(pos) != '"') throw new IllegalArgumentException("Expected '\"'");
            pos++;
            StringBuilder sb = new StringBuilder();
            while (pos < s.length()) {
                char c = s.charAt(pos++);
                if (c == '"') return sb.toString();
                if (c == '\\') {
                    if (pos >= s.length()) throw new IllegalArgumentException("Unterminated escape");
                    char e = s.charAt(pos++);
                    switch (e) {
                        case '"': case '\\': case '/': sb.append(e); break;
                        case 'b': sb.append('\b'); break;
                        case 'f': sb.append('\f'); break;
                        case 'n': sb.append('\n'); break;
                        case 'r': sb.append('\r'); break;
                        case 't': sb.append('\t'); break;
                        case 'u':
                            if (pos + 4 > s.length()) throw new IllegalArgumentException("Bad unicode escape");
                            sb.append((char) Integer.parseInt(s.substring(pos, pos + 4), 16));
                            pos += 4;
                            break;
                        default: throw new IllegalArgumentException("Bad escape: \\" + e);
                    }
                } else {
                    sb.append(c);
                }
            }
            throw new IllegalArgumentException("Unterminated string");
        }

        private Number readNumber() {
            int start = pos;
            if (s.charAt(pos) == '-') pos++;
            while (pos < s.length() && Character.isDigit(s.charAt(pos))) pos++;
            boolean isFloat = false;
            if (pos < s.length() && s.charAt(pos) == '.') {
                isFloat = true;
                pos++;
                while (pos < s.length() && Character.isDigit(s.charAt(pos))) pos++;
            }
            if (pos < s.length() && (s.charAt(pos) == 'e' || s.charAt(pos) == 'E')) {
                isFloat = true;
                pos++;
                if (pos < s.length() && (s.charAt(pos) == '+' || s.charAt(pos) == '-')) pos++;
                while (pos < s.length() && Character.isDigit(s.charAt(pos))) pos++;
            }
            String num = s.substring(start, pos);
            return isFloat ? Double.valueOf(num) : Long.valueOf(num);
        }
    }
}
