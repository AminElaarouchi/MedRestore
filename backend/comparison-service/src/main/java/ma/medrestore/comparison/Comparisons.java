package ma.medrestore.comparison;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashSet;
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
class Comparisons implements Jobs.Processor {
    private static final Set<String> REQUEST_FIELDS = Set.of("restorationIds", "referenceImageId", "alignmentAsserted");
    private final Jobs jobs;
    private final Provider images;
    private final Provider predictions;
    private final Provider ai;
    private final String imageToken;

    Comparisons(JdbcTemplate db, DiscoveryClient discoveryClient,
                @Value("${demo.cursor-key}") String cursorKey,
                @Value("${demo.comparison-token:}") String token, @Value("${demo.image-token:}") String imageToken,
                @Value("${demo.image-url:http://localhost:8081}") String imageUrl,
                @Value("${demo.restoration-url:http://localhost:8082}") String restorationUrl,
                @Value("${demo.ai-url:http://localhost:8000}") String aiUrl) {
        this.jobs = new Jobs(db, cursorKey, "comparison");
        this.images = new Provider(imageUrl, token, 10, discoveryClient);
        this.predictions = new Provider(restorationUrl, token, 2, discoveryClient);
        this.ai = new Provider(aiUrl, token, 20, discoveryClient);
        this.imageToken = imageToken;
    }

    @PostMapping("/api/comparisons")
    ResponseEntity<ObjectNode> compare(@AuthenticationPrincipal Jwt jwt, @RequestHeader(Wire.KEY) String idempotency,
                                       @RequestBody ObjectNode request) {
        UUID owner = Wire.owner(jwt);
        UUID key = Wire.uuid(idempotency);
        request.fieldNames().forEachRemaining(field -> {
            if (!REQUEST_FIELDS.contains(field)) throw invalid("Unexpected field " + field + ".");
        });
        JsonNode ids = request.path("restorationIds");
        if (!ids.isArray() || ids.isEmpty() || ids.size() > 4) throw invalid("Select one to four restorations.");
        var restorationIds = new ArrayList<String>();
        for (JsonNode id : ids) restorationIds.add(Wire.uuid(id.asText()).toString());
        if (new HashSet<>(restorationIds).size() != restorationIds.size()) throw invalid("Select distinct restorations.");
        JsonNode reference = request.path("referenceImageId");
        String referenceId = reference.isMissingNode() || reference.isNull() ? null : Wire.uuid(reference.asText()).toString();
        JsonNode alignment = request.path("alignmentAsserted");
        if (!alignment.isMissingNode() && !alignment.isBoolean()) throw invalid("Alignment must be a boolean.");
        boolean aligned = alignment.asBoolean(false);
        if (referenceId != null && !aligned) throw invalid("Confirm alignment with the noisy source.");
        String signature = Wire.hash(restorationIds + "|" + referenceId + "|" + aligned);
        ObjectNode previous = jobs.replay(owner, key, signature);
        if (previous != null) return accepted(previous);

        var results = new ArrayList<ObjectNode>();
        for (String id : restorationIds) {
            ObjectNode result = predictions.get("/internal/v1/predictions/" + id, owner);
            if (!"SUCCEEDED".equals(result.path("status").asText())) {
                throw Wire.problem(409, "PREDICTION_NOT_COMPLETE", "Wait for all selected restorations to complete.");
            }
            results.add(result);
        }
        ObjectNode primary = results.getFirst();
        String source = primary.path("imageId").asText();
        String canonical = primary.path("canonicalInputImageId").asText();
        String canonicalSha = images.image(owner, canonical).path("sha256").asText();
        Set<String> modelIds = new HashSet<>();
        for (ObjectNode result : results) {
            if (!modelIds.add(result.path("modelId").asText())) {
                throw invalid("Select at most one restoration for each model.");
            }
            if (!source.equals(result.path("imageId").asText())
                    || !primary.path("preprocessingVersion").equals(result.path("preprocessingVersion"))
                    || !canonicalSha.equals(images.image(owner, result.path("canonicalInputImageId").asText())
                            .path("sha256").asText())) {
                throw invalid("Select restorations from the same input image and preprocessing version.");
            }
        }
        if (referenceId != null) {
            var noisy = images.image(owner, source);
            var clean = images.image(owner, referenceId);
            if (!"SOURCE".equals(clean.path("kind").asText()) || !noisy.path("width").equals(clean.path("width"))
                    || !noisy.path("height").equals(clean.path("height"))) {
                throw invalid("The clean reference must be an uploaded image with the same dimensions.");
            }
        }
        UUID id = UUID.randomUUID();
        ObjectNode body = Wire.object().put("observationId", id.toString()).put("status", "QUEUED")
                .put("metricsStatus", "PENDING").put("inputImageId", source).put("canonicalInputImageId", canonical)
                .put("referenceImageId", referenceId).putNull("canonicalReferenceImageId").putNull("completedAt")
                .put("createdAt", Instant.now().truncatedTo(ChronoUnit.MICROS).toString());
        body.set("metricConfig", Wire.METRIC_CONFIG);
        var items = body.putArray("items");
        for (ObjectNode result : results) {
            ObjectNode item = items.addObject();
            for (String field : Set.of("restorationId", "modelId", "modelVersion", "restoredImageId", "inferenceMs")) {
                item.set(field, result.path(field));
            }
        }
        return accepted(jobs.accept(owner, key, signature, id, body));
    }

    @GetMapping("/api/observations/{id}")
    ObjectNode observation(@AuthenticationPrincipal Jwt jwt, @PathVariable String id) {
        return publicBody(jobs.find(Wire.owner(jwt), Wire.uuid(id)));
    }

    @GetMapping("/api/observations")
    ObjectNode history(@AuthenticationPrincipal Jwt jwt, @RequestParam(defaultValue = "20") int limit,
                       @RequestParam(required = false) String cursor) {
        ObjectNode page = jobs.page(Wire.owner(jwt), limit, cursor);
        page.path("items").forEach(item -> publicBody((ObjectNode) item));
        return page;
    }

    @GetMapping("/internal/v1/comparison/image-references/{id}")
    ObjectNode references(@RequestHeader("Authorization") String auth, @RequestHeader(Wire.OWNER) String owner,
                          @PathVariable String id) {
        Wire.authenticate(auth, imageToken);
        return Wire.object().put("referenced", jobs.references(Wire.uuid(owner), Wire.uuid(id)));
    }

    @Override
    public ObjectNode run(Jobs.Job job) {
        ObjectNode body = job.body().deepCopy();
        if (body.path("referenceImageId").isNull()) return body.put("metricsStatus", "UNAVAILABLE_NO_REFERENCE");

        UUID owner = job.owner();
        String source = body.path("inputImageId").asText();
        String reference = body.path("referenceImageId").asText();
        ObjectNode request = Wire.object().put("jobId", job.id().toString())
                .put("preprocessingVersion", Wire.PREPROCESSING).put("metricConfigVersion", "metrics-v1")
                .put("referencePngBase64", images.encodedImage(owner, reference))
                .put("canonicalInputPngBase64", images.encodedImage(owner, body.path("canonicalInputImageId").asText()));
        var inputs = request.putArray("restorations");
        for (JsonNode item : body.path("items")) {
            inputs.addObject().put("restorationId", item.path("restorationId").asText())
                    .put("restoredPngBase64", images.encodedImage(owner, item.path("restoredImageId").asText()));
        }
        ObjectNode result = ai.post("/internal/v1/metrics", owner, request);
        JsonNode metrics = result.path("items");
        if (!metrics.isArray() || metrics.size() != inputs.size()
                || !result.path("metricConfig").equals(Wire.METRIC_CONFIG)
                || !result.path("noisyMetrics").isObject()) {
            throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "Metrics did not match the comparison.");
        }
        for (int index = 0; index < metrics.size(); index++) {
            if (!metrics.get(index).path("restorationId").equals(inputs.get(index).path("restorationId"))
                    || !metrics.get(index).path("metrics").isObject()) {
                throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "Metrics did not match the restoration.");
            }
        }
        body.set("canonicalReferenceImageId", derived(job, "reference", reference, "REFERENCE",
                result, "canonicalReferencePngBase64"));
        body.set("noisyErrorMapImageId", derived(job, "noisy-error", source, "ERROR_MAP", result, "noisyErrorMapPngBase64"));
        body.set("noisyMetrics", result.path("noisyMetrics"));
        for (int index = 0; index < metrics.size(); index++) {
            ObjectNode item = (ObjectNode) body.path("items").get(index);
            JsonNode values = metrics.get(index);
            item.set("metrics", values.path("metrics"));
            item.set("errorMapImageId", derived(job, "error-" + index, source, "ERROR_MAP", values, "errorMapPngBase64"));
        }
        return body.put("metricsStatus", "AVAILABLE");
    }

    private JsonNode derived(Jobs.Job job, String slot, String source, String kind, JsonNode body, String png) {
        return images.derived(job.owner(), job.id(), "COMPARISON", slot, source, kind, Wire.text(body, png)).path("imageId");
    }

    private static ObjectNode publicBody(ObjectNode body) {
        body.remove("startedAt");
        return body;
    }

    private static Wire.Fault invalid(String detail) { return Wire.problem(422, "INVALID_COMPARISON", detail); }

    private static ResponseEntity<ObjectNode> accepted(ObjectNode body) {
        return ResponseEntity.accepted().location(URI.create("/api/observations/" + body.path("observationId").asText()))
                .header("Retry-After", "2").body(publicBody(body));
    }
}
