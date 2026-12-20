package ma.medrestore.demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.HexFormat;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

public final class Wire {
    public static final String CORRELATION = "X-Correlation-ID";
    public static final String OWNER = "X-Owner-ID";
    public static final String KEY = "Idempotency-Key";
    public static final String PREPROCESSING = "gray64-v1";
    public static final ObjectMapper JSON = new ObjectMapper();
    public static final ObjectNode METRIC_CONFIG = object()
            .put("version", "metrics-v1").put("dataRange", 1).put("winSize", 7)
            .put("gaussianWeights", false).put("useSampleCovariance", false)
            .put("k1", .01).put("k2", .03).put("channelAxis", "none")
            .put("quantization", "uint8-half-up").put("resolution", 64);

    private Wire() {}

    public static ObjectNode object() { return JSON.createObjectNode(); }

    public static ObjectNode parse(String value) {
        try {
            return (ObjectNode) JSON.readTree(value);
        } catch (IOException ex) {
            throw new IllegalStateException("Invalid stored JSON", ex);
        }
    }

    public static UUID uuid(String value) {
        if (value != null && value.length() == 36) {
            try {
                return UUID.fromString(value);
            } catch (IllegalArgumentException ignored) { }
        }
        throw problem(400, "INVALID_UUID", "Expected a UUID.");
    }

    public static UUID owner(Jwt principal) {
        if (principal == null) throw problem(401, "UNAUTHORIZED", "Sign in to continue.");
        try {
            return uuid(principal.getSubject());
        } catch (Fault ex) {
            throw problem(401, "UNAUTHORIZED", "The token has no valid workspace identity.");
        }
    }

    public static String text(JsonNode node, String field) {
        if (!node.path(field).isTextual() || node.path(field).asText().isBlank()) {
            throw problem(422, "INVALID_REQUEST", "Expected a value for " + field + ".");
        }
        return node.get(field).asText();
    }

    public static byte[] fromBase64(String text, int maxChars) {
        if (text.length() > maxChars) throw problem(413, "BODY_TOO_LARGE", "Image exceeds the encoded limit.");
        try {
            return Base64.getDecoder().decode(text);
        } catch (IllegalArgumentException ex) {
            throw problem(422, "INVALID_IMAGE", "Invalid base64 image.");
        }
    }

    public static String base64(byte[] data) { return Base64.getEncoder().encodeToString(data); }

    public static String hash(byte[] value) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    public static String hash(String value) { return hash(value.getBytes(StandardCharsets.UTF_8)); }

    public static void authenticate(String header, String token) {
        if (token.isBlank() || header == null || !MessageDigest.isEqual(header.getBytes(StandardCharsets.UTF_8),
                ("Bearer " + token).getBytes(StandardCharsets.UTF_8))) {
            throw problem(401, "UNAUTHORIZED", "Service authentication required.");
        }
    }

    public static Fault missing() { return problem(404, "RESOURCE_NOT_FOUND", "The requested resource is unavailable."); }

    public static Fault problem(int status, String code, String detail) { return new Fault(status, code, detail); }

    public static String correlation() {
        String value = MDC.get(CORRELATION);
        return value == null ? UUID.randomUUID().toString() : value;
    }

    public static ObjectNode envelope(Fault fault) {
        return object().put("type", "urn:medrestore:problem:" + fault.code().toLowerCase(java.util.Locale.ROOT))
                .put("title", fault.code()).put("status", fault.status()).put("detail", fault.getMessage())
                .put("code", fault.code()).put("correlationId", correlation());
    }

    public static void writeProblem(HttpServletResponse response, Fault fault) throws IOException {
        response.setStatus(fault.status());
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        JSON.writeValue(response.getOutputStream(), envelope(fault));
    }

    public static final class Fault extends RuntimeException {
        private final int status;
        private final String code;

        Fault(int status, String code, String detail) {
            super(detail);
            this.status = status;
            this.code = code;
        }

        public int status() { return status; }
        public String code() { return code; }
        public boolean retryable() { return status == 429 || status >= 500; }
    }

    @RestControllerAdvice
    public static class Errors {
        @ExceptionHandler(Fault.class)
        ResponseEntity<ObjectNode> domain(Fault ex) {
            return ResponseEntity.status(ex.status()).contentType(MediaType.APPLICATION_PROBLEM_JSON).body(envelope(ex));
        }

        @ExceptionHandler({HttpMessageNotReadableException.class, ServletRequestBindingException.class,
                org.springframework.web.method.annotation.MethodArgumentTypeMismatchException.class,
                org.springframework.web.multipart.MultipartException.class})
        ResponseEntity<ObjectNode> badRequest(Exception ex) {
            return domain(problem(400, "INVALID_REQUEST", "Check the request syntax and required fields."));
        }

        @ExceptionHandler(MaxUploadSizeExceededException.class)
        ResponseEntity<ObjectNode> tooLarge() {
            return domain(problem(413, "BODY_TOO_LARGE", "The upload exceeds 5 MiB."));
        }

        @ExceptionHandler(NoResourceFoundException.class)
        ResponseEntity<ObjectNode> notFound() { return domain(missing()); }

        @ExceptionHandler(Exception.class)
        ResponseEntity<ObjectNode> unexpected(Exception ex) {
            org.slf4j.LoggerFactory.getLogger(Errors.class).error("Request failed ({})", correlation(), ex);
            return domain(problem(500, "INTERNAL_ERROR", "The request could not be processed."));
        }
    }

    public static class CorrelationFilter extends OncePerRequestFilter {
        @Override
        protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                        jakarta.servlet.FilterChain chain)
                throws IOException, jakarta.servlet.ServletException {
            String value;
            try {
                value = uuid(request.getHeader(CORRELATION)).toString();
            } catch (Fault ex) {
                value = UUID.randomUUID().toString();
            }
            response.setHeader(CORRELATION, value);
            try (MDC.MDCCloseable ignored = MDC.putCloseable(CORRELATION, value)) {
                chain.doFilter(request, response);
            }
        }
    }
}
