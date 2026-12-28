package ma.medrestore.restoration;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

import ma.medrestore.demo.Jobs;
import ma.medrestore.demo.Provider;
import ma.medrestore.demo.Wire;

@RestController
class Restorations implements Jobs.Processor {
    private final Jobs jobs;
    private final Provider images;
    private final Provider aiCatalog;
    private final Provider aiInference;
    private final String compareToken;
    private final String imageToken;

    Restorations(JdbcTemplate db, DiscoveryClient discoveryClient,
                 @Value("${demo.cursor-key}") String cursorKey,
                 @Value("${demo.restoration-token:}") String token,
                 @Value("${demo.comparison-token:}") String compareToken,
                 @Value("${demo.image-token:}") String imageToken,
                 @Value("${demo.image-url:http://localhost:8081}") String imageUrl,
                 @Value("${demo.ai-url:http://localhost:8000}") String aiUrl) {
        this.jobs = new Jobs(db, cursorKey, "restoration");
        this.images = new Provider(imageUrl, token, 10, discoveryClient);
        this.aiCatalog = new Provider(aiUrl, token, 2, discoveryClient);
        this.aiInference = new Provider(aiUrl, token, 65, discoveryClient);
        this.compareToken = compareToken;
        this.imageToken = imageToken;
    }

    @GetMapping("/api/models")
    ObjectNode models(@AuthenticationPrincipal Jwt jwt) {
        Wire.owner(jwt);
        return catalog();
    }

    @PostMapping("/api/predictions")
    ResponseEntity<ObjectNode> predict(@AuthenticationPrincipal Jwt jwt, @RequestHeader(Wire.KEY) String idempotency,
                                       @RequestBody ObjectNode request) {
        UUID owner = Wire.owner(jwt);
        UUID key = Wire.uuid(idempotency);
        String source = Wire.uuid(Wire.text(request, "imageId")).toString();
        String modelId = Wire.text(request, "modelId");
        String version = Wire.text(request, "modelVersion");
        if (request.size() != 3 || !Set.of("gaussian", "autoencoder", "dncnn", "unet").contains(modelId)) {
            throw Wire.problem(422, "INVALID_MODEL", "Select an available model version from the catalog.");
        }
        String signature = Wire.hash(source + "|" + modelId + "|" + version);
        ObjectNode previous = jobs.replay(owner, key, signature);
        if (previous != null) return accepted(previous);
        if (!images.image(owner, source).path("kind").asText().equals("SOURCE")) {
            throw Wire.problem(422, "INVALID_IMAGE_KIND", "Select an uploaded source image.");
        }
        JsonNode selected = null;
        for (JsonNode model : catalog().path("items")) {
            if (modelId.equals(model.path("modelId").asText()) && version.equals(model.path("modelVersion").asText())) {
                selected = model;
                break;
            }
        }
        if (selected == null || !Wire.PREPROCESSING.equals(selected.path("preprocessingVersion").asText())) {
            throw Wire.problem(422, "MODEL_MISMATCH", "The selected version is not in the model catalog.");
        }
        if (!selected.path("available").asBoolean()) {
            throw Wire.problem(503, "MODEL_UNAVAILABLE", "The requested model is unavailable.");
        }

        UUID id = UUID.randomUUID();
        ObjectNode body = Wire.object().put("restorationId", id.toString()).put("imageId", source)
                .put("modelId", modelId).put("modelVersion", version)
                .put("checkpointSha256", Wire.text(selected, "checkpointSha256"))
                .put("preprocessingVersion", Wire.PREPROCESSING).put("status", "QUEUED")
                .put("createdAt", Instant.now().truncatedTo(ChronoUnit.MICROS).toString())
                .putNull("canonicalInputImageId").putNull("restoredImageId").putNull("inferenceMs")
                .putNull("processingMs").putNull("startedAt").putNull("completedAt");
        return accepted(jobs.accept(owner, key, signature, id, body));
    }

    @GetMapping("/api/predictions/{id}")
    ObjectNode prediction(@AuthenticationPrincipal Jwt jwt, @PathVariable String id) {
        return jobs.find(Wire.owner(jwt), Wire.uuid(id));
    }

    @GetMapping("/api/predictions")
    ObjectNode history(@AuthenticationPrincipal Jwt jwt, @RequestParam(defaultValue = "20") int limit,
                       @RequestParam(required = false) String cursor) {
        return jobs.page(Wire.owner(jwt), limit, cursor);
    }

    @GetMapping("/internal/v1/predictions/{id}")
    ObjectNode internalPrediction(@RequestHeader("Authorization") String auth, @RequestHeader(Wire.OWNER) String owner,
                                  @PathVariable String id) {
        Wire.authenticate(auth, compareToken);
        return jobs.find(Wire.uuid(owner), Wire.uuid(id));
    }

    @GetMapping("/internal/v1/restoration/image-references/{id}")
    ObjectNode references(@RequestHeader("Authorization") String auth, @RequestHeader(Wire.OWNER) String owner,
                          @PathVariable String id) {
        Wire.authenticate(auth, imageToken);
        return Wire.object().put("referenced", jobs.references(Wire.uuid(owner), Wire.uuid(id)));
    }

    @Override
    public ObjectNode run(Jobs.Job job) {
        ObjectNode body = job.body().deepCopy();
        String source = body.path("imageId").asText();
        ObjectNode inference = Wire.object().put("jobId", job.id().toString())
                .put("imagePngBase64", images.encodedImage(job.owner(), source));
        String[] pins = {"modelId", "modelVersion", "checkpointSha256", "preprocessingVersion"};
        for (String field : pins) inference.set(field, body.path(field));
        ObjectNode result = aiInference.post("/internal/v1/infer", job.owner(), inference);
        for (String field : pins) {
            if (!inference.path(field).equals(result.path(field))) {
                throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "Inference returned a different model configuration.");
            }
        }
        if (!result.path("inferenceMs").isNumber() || !result.path("processingMs").isNumber()) {
            throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "Inference did not return timing data.");
        }
        var canonical = images.derived(job.owner(), job.id(), "RESTORATION", "input", source, "MODEL_INPUT",
                Wire.text(result, "canonicalInputPngBase64"));
        var restored = images.derived(job.owner(), job.id(), "RESTORATION", "restored", source, "RESTORED",
                Wire.text(result, "restoredPngBase64"));
        body.set("canonicalInputImageId", canonical.path("imageId"));
        body.set("restoredImageId", restored.path("imageId"));
        body.set("inferenceMs", result.path("inferenceMs"));
        body.set("processingMs", result.path("processingMs"));
        return body;
    }

    private ObjectNode catalog() {
        ObjectNode catalog = aiCatalog.get("/internal/v1/models", null);
        if (!catalog.path("items").isArray()) {
            throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "The model catalog was invalid.");
        }
        return catalog;
    }

    private static ResponseEntity<ObjectNode> accepted(ObjectNode body) {
        return ResponseEntity.accepted().location(URI.create("/api/predictions/" + body.path("restorationId").asText()))
                .header("Retry-After", "2").body(body);
    }
}
