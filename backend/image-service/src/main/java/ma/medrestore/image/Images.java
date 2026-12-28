package ma.medrestore.image;

import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.http.HttpServletRequest;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.awt.image.Raster;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import ma.medrestore.demo.Provider;
import ma.medrestore.demo.Wire;

@RestController
@EnableScheduling
class Images {
    private static final int MAX_UPLOAD = 5 * 1024 * 1024;
    private final JdbcTemplate db;
    private final String restorationToken;
    private final String comparisonToken;
    private final Provider restoration;
    private final Provider comparison;

    Images(JdbcTemplate db, DiscoveryClient discoveryClient,
           @Value("${demo.restoration-token:}") String restorationToken,
           @Value("${demo.comparison-token:}") String comparisonToken,
           @Value("${demo.image-token:}") String imageToken,
           @Value("${demo.restoration-url:http://localhost:8082}") String restorationUrl,
           @Value("${demo.comparison-url:http://localhost:8083}") String comparisonUrl) {
        this.db = db;
        this.restorationToken = restorationToken;
        this.comparisonToken = comparisonToken;
        this.restoration = new Provider(restorationUrl, imageToken, 2, discoveryClient);
        this.comparison = new Provider(comparisonUrl, imageToken, 2, discoveryClient);
    }

    @PostMapping(path = "/api/data/import", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<ObjectNode> upload(@AuthenticationPrincipal Jwt jwt, @RequestHeader(Wire.KEY) String key,
                                      HttpServletRequest request) throws Exception {
        UUID owner = Wire.owner(jwt);
        UUID uploadKey = Wire.uuid(key);
        var parts = request.getParts();
        if (parts.size() != 1 || !parts.iterator().next().getName().equals("file")
                || parts.iterator().next().getSubmittedFileName() == null) {
            throw Wire.problem(400, "INVALID_MULTIPART", "Provide exactly one file part named file.");
        }
        var file = parts.iterator().next();
        if (file.getSize() > MAX_UPLOAD) throw Wire.problem(413, "BODY_TOO_LARGE", "The upload exceeds 5 MiB.");
        byte[] raw;
        try (var input = file.getInputStream()) {
            raw = input.readNBytes(MAX_UPLOAD + 1);
        }
        if (raw.length > MAX_UPLOAD) throw Wire.problem(413, "BODY_TOO_LARGE", "The upload exceeds 5 MiB.");
        String signature = Wire.hash(raw);
        PixelData sanitized = sanitize(raw, file.getContentType(), false);
        ObjectNode result = insert(owner, "import/" + uploadKey, signature, "SOURCE", sanitized, null, null);
        return ResponseEntity.created(java.net.URI.create("/api/images/" + result.path("imageId").asText())).body(result);
    }

    @GetMapping("/api/images/{id}")
    ObjectNode publicMetadata(@AuthenticationPrincipal Jwt jwt, @PathVariable String id) {
        return read(Wire.owner(jwt), Wire.uuid(id), false).metadata();
    }

    @GetMapping("/api/images/{id}/content")
    ResponseEntity<byte[]> publicContent(@AuthenticationPrincipal Jwt jwt, @PathVariable String id) {
        return png(Wire.owner(jwt), Wire.uuid(id));
    }

    @GetMapping("/internal/v1/images/{id}")
    ObjectNode metadata(@RequestHeader("Authorization") String auth, @RequestHeader(Wire.OWNER) String owner,
                        @PathVariable String id) {
        authenticateReader(auth);
        return read(Wire.uuid(owner), Wire.uuid(id), false).metadata();
    }

    @GetMapping("/internal/v1/images/{id}/content")
    ResponseEntity<byte[]> content(@RequestHeader("Authorization") String auth, @RequestHeader(Wire.OWNER) String owner,
                                   @PathVariable String id) {
        authenticateReader(auth);
        return png(Wire.uuid(owner), Wire.uuid(id));
    }

    @PostMapping("/internal/v1/images/derived")
    ResponseEntity<ObjectNode> derived(@RequestHeader("Authorization") String auth,
                                       @RequestHeader(Wire.OWNER) String ownerHeader, @RequestBody ObjectNode body) {
        UUID owner = Wire.uuid(ownerHeader);
        String producer = Wire.text(body, "producerType");
        String kind = Wire.text(body, "kind");
        switch (producer) {
            case "RESTORATION" -> {
                Wire.authenticate(auth, restorationToken);
                if (!List.of("MODEL_INPUT", "RESTORED").contains(kind)) throw invalidDerived();
            }
            case "COMPARISON" -> {
                Wire.authenticate(auth, comparisonToken);
                if (!List.of("REFERENCE", "ERROR_MAP").contains(kind)) throw invalidDerived();
            }
            default -> throw invalidDerived();
        }
        UUID producerId = Wire.uuid(Wire.text(body, "producerId"));
        UUID sourceId = Wire.uuid(Wire.text(body, "sourceImageId"));
        String slot = Wire.text(body, "slot");
        if (slot.length() > 80 || !Wire.PREPROCESSING.equals(Wire.text(body, "preprocessingVersion"))) {
            throw invalidDerived();
        }
        read(owner, sourceId, false);
        byte[] raw = Wire.fromBase64(Wire.text(body, "pngBase64"), 32768);
        PixelData validated = sanitize(raw, "image/png", true);
        String signature = Wire.hash(sourceId + "|" + kind + "|" + Wire.hash(raw));
        ObjectNode result = insert(owner, producer + "/" + producerId + "/" + slot, signature,
                kind, validated, sourceId, Wire.PREPROCESSING);
        return ResponseEntity.status(201).body(result);
    }

    private void authenticateReader(String auth) {
        try {
            Wire.authenticate(auth, restorationToken);
        } catch (Wire.Fault ex) {
            Wire.authenticate(auth, comparisonToken);
        }
    }

    private static Wire.Fault invalidDerived() {
        return Wire.problem(422, "INVALID_DERIVED_IMAGE", "Invalid derived image attributes.");
    }

    private ResponseEntity<byte[]> png(UUID owner, UUID id) {
        return ResponseEntity.ok().contentType(MediaType.IMAGE_PNG).header("Cache-Control", "private, no-store")
                .body(read(owner, id, true).png());
    }

    private ObjectNode insert(UUID owner, String key, String signature, String kind,
                              PixelData data, UUID source, String preprocessing) {
        UUID id = UUID.randomUUID();
        Instant now = Instant.now();
        Instant expiry = now.plusSeconds(30L * 86400);
        ObjectNode meta = Wire.object().put("imageId", id.toString()).put("kind", kind)
                .put("width", data.width()).put("height", data.height()).put("channels", data.channels())
                .put("sourceMime", data.mime()).put("storedMime", "image/png")
                .put("storedBytes", data.png().length).put("sha256", Wire.hash(data.png()))
                .put("contentPath", "/api/images/" + id + "/content").put("createdAt", now.toString())
                .put("expiresAt", expiry.toString()).put("preprocessingVersion", preprocessing);
        db.update("""
                insert into image(id,owner_id,request_key,signature,source_id,expires_at,metadata,png)
                values (?,?,?,?,?,?,cast(? as jsonb),?) on conflict(owner_id,request_key) do nothing
                """, id, owner, key, signature, source, java.sql.Timestamp.from(expiry), meta.toString(), data.png());
        return db.queryForObject("select signature,metadata,png is null as deleted from image where owner_id=? and request_key=?",
                (row, index) -> {
                    if (!signature.equals(row.getString("signature"))) {
                        throw Wire.problem(409, "IDEMPOTENCY_CONFLICT", "The key is already associated with different content.");
                    }
                    if (row.getBoolean("deleted")) throw expired();
                    return Wire.parse(row.getString("metadata"));
                }, owner, key);
    }

    private Stored read(UUID owner, UUID id, boolean content) {
        String columns = content ? "metadata,png,png is null as deleted" : "metadata,null::bytea as png,png is null as deleted";
        var rows = db.query("select " + columns + " from image where id=? and owner_id=?", (row, index) -> {
            if (row.getBoolean("deleted")) throw expired();
            return new Stored(Wire.parse(row.getString("metadata")), row.getBytes("png"));
        }, id, owner);
        if (rows.isEmpty()) throw Wire.missing();
        return rows.getFirst();
    }

    private static Wire.Fault expired() { return Wire.problem(410, "IMAGE_EXPIRED", "The image has expired."); }

    @Scheduled(fixedDelay = 60000, initialDelay = 60000)
    void purge() {
        var candidates = db.query("""
                select id,owner_id from image where png is not null and expires_at<=now()
                order by expires_at limit 25
                """, (row, i) -> new UUID[]{row.getObject(1, UUID.class), row.getObject(2, UUID.class)});
        for (UUID[] entry : candidates) {
            UUID id = entry[0];
            UUID owner = entry[1];
            try {
                boolean retained = restoration.get("/internal/v1/restoration/image-references/" + id, owner)
                        .path("referenced").asBoolean(true) ||
                        comparison.get("/internal/v1/comparison/image-references/" + id, owner)
                                .path("referenced").asBoolean(true);
                if (!retained) {
                    db.update("""
                            update image set png=null where id=? and owner_id=?
                            and not exists(select 1 from image derived where derived.source_id=? and derived.png is not null)
                            """, id, owner, id);
                }
            } catch (Wire.Fault ex) {
                // Keep the bytes when a dependency cannot confirm that the image can be removed.
            }
        }
    }

    private static PixelData sanitize(byte[] raw, String declaredMime, boolean canonical) {
        if (raw.length == 0) throw Wire.problem(422, "INVALID_IMAGE", "The image is empty.");
        try (var input = ImageIO.createImageInputStream(new ByteArrayInputStream(raw))) {
            var readers = ImageIO.getImageReaders(input);
            if (!readers.hasNext()) throw unsupported();
            ImageReader reader = readers.next();
            try {
                String format = reader.getFormatName().toLowerCase(Locale.ROOT);
                String mime = switch (format) {
                    case "png" -> "image/png";
                    case "jpeg" -> "image/jpeg";
                    default -> throw unsupported();
                };
                if (!mime.equalsIgnoreCase(declaredMime)) throw unsupported();
                reader.setInput(input);
                if (format.equals("png") && animatedPng(raw)) throw invalidDerived();
                int width = reader.getWidth(0);
                int height = reader.getHeight(0);
                if (width < 64 || height < 64 || width > 2048 || height > 2048) {
                    throw Wire.problem(422, "INVALID_DIMENSIONS", "Each dimension must be between 64 and 2048 pixels.");
                }
                BufferedImage decoded = reader.read(0);
                var color = decoded.getColorModel();
                int channels = color.getNumColorComponents();
                boolean grayscale = channels == 1 && color.getComponentSize(0) == 8;
                if (color.hasAlpha() || !(grayscale || channels == 3) || color.getComponentSize(0) > 8) {
                    throw Wire.problem(422, "INVALID_IMAGE_MODE", "Use an 8-bit grayscale or RGB image without alpha.");
                }
                if (canonical) {
                    if (width != 64 || height != 64 || !grayscale || !mime.equals("image/png")) throw invalidDerived();
                    return new PixelData(width, height, 1, mime, raw);
                }
                BufferedImage stripped = new BufferedImage(width, height,
                        grayscale ? BufferedImage.TYPE_BYTE_GRAY : BufferedImage.TYPE_3BYTE_BGR);
                if (grayscale) {
                    Raster pixels = decoded.getRaster();
                    stripped.getRaster().setRect(pixels);
                } else {
                    Graphics2D graphics = stripped.createGraphics();
                    try { graphics.drawImage(decoded, 0, 0, null); }
                    finally { graphics.dispose(); }
                }
                var output = new ByteArrayOutputStream();
                ImageIO.write(stripped, "png", output);
                return new PixelData(width, height, grayscale ? 1 : 3, mime, output.toByteArray());
            } finally {
                reader.dispose();
            }
        } catch (IOException | IllegalArgumentException ex) {
            throw Wire.problem(422, "INVALID_IMAGE", "The image could not be decoded.");
        }
    }

    private static boolean animatedPng(byte[] png) {
        var bytes = java.nio.ByteBuffer.wrap(png);
        bytes.position(8);
        while (bytes.remaining() >= 12) {
            int length = bytes.getInt();
            int type = bytes.getInt();
            if (type == 0x6163544c) return true;
            if (length < 0 || length > bytes.remaining() - 4) return false;
            bytes.position(bytes.position() + length + 4);
        }
        return false;
    }

    private static Wire.Fault unsupported() {
        return Wire.problem(415, "UNSUPPORTED_IMAGE", "Upload a PNG or JPEG with the matching media type.");
    }

    private record Stored(ObjectNode metadata, byte[] png) {}
    private record PixelData(int width, int height, int channels, String mime, byte[] png) {}
}
