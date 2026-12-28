package ma.medrestore.demo;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.time.Duration;
import java.net.URI;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public final class Provider {
    private final RestClient client;
    private final String token;
    private final String baseUrl;
    private final DiscoveryClient discoveryClient;
    private final AtomicInteger instanceCursor = new AtomicInteger();

    public Provider(String baseUrl, String token, int seconds, DiscoveryClient discoveryClient) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2));
        factory.setReadTimeout(Duration.ofSeconds(seconds));
        this.client = RestClient.builder().requestFactory(factory).build();
        this.baseUrl = baseUrl;
        this.token = token;
        this.discoveryClient = discoveryClient;
    }

    public ObjectNode get(String path, UUID owner) { return call(path, owner, null, ObjectNode.class); }

    public byte[] png(String path, UUID owner) { return call(path, owner, null, byte[].class); }

    public ObjectNode post(String path, UUID owner, ObjectNode body) { return call(path, owner, body, ObjectNode.class); }

    public ObjectNode image(UUID owner, String id) { return get("/internal/v1/images/" + id, owner); }

    public String encodedImage(UUID owner, String id) {
        return Wire.base64(png("/internal/v1/images/" + id + "/content", owner));
    }

    public ObjectNode derived(UUID owner, UUID producerId, String producerType, String slot, String source,
                              String kind, String png) {
        return post("/internal/v1/images/derived", owner, Wire.object()
                .put("producerId", producerId.toString()).put("producerType", producerType).put("slot", slot)
                .put("sourceImageId", source).put("kind", kind).put("preprocessingVersion", Wire.PREPROCESSING)
                .put("pngBase64", png));
    }

    private <T> T call(String path, UUID owner, ObjectNode body, Class<T> type) {
        try {
            URI uri = resolve(path);
            RestClient.RequestHeadersSpec<?> request = body == null ? client.get().uri(uri) :
                    client.post().uri(uri).contentType(MediaType.APPLICATION_JSON).body(body);
            request.header(Wire.CORRELATION, Wire.correlation()).headers(headers -> {
                headers.setBearerAuth(token);
                if (owner != null) headers.set(Wire.OWNER, owner.toString());
                headers.setAccept(java.util.List.of(type == byte[].class ? MediaType.IMAGE_PNG : MediaType.APPLICATION_JSON));
            });
            T result = request.retrieve().body(type);
            if (result == null) throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "The provider returned an empty response.");
            return result;
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 404) throw Wire.missing();
            if (status == 410) throw Wire.problem(410, "IMAGE_EXPIRED", "The image has expired.");
            if (status == 429) throw Wire.problem(429, "AI_BUSY", "The compute slot is occupied.");
            if (status == 422 || status == 409) {
                throw Wire.problem(status, "PROVIDER_REJECTED_REQUEST", "A provider rejected the job input.");
            }
            throw Wire.problem(status == 503 ? 503 : 502, "PROVIDER_UNAVAILABLE", "A required provider could not complete the request.");
        } catch (ResourceAccessException ex) {
            throw Wire.problem(503, "PROVIDER_UNAVAILABLE", "A required provider could not be reached.");
        } catch (RestClientException ex) {
            throw Wire.problem(502, "INVALID_PROVIDER_RESPONSE", "A provider returned an invalid response.");
        }
    }

    private URI resolve(String path) {
        if (!baseUrl.startsWith("lb://")) return URI.create(baseUrl + path);
        String serviceId = baseUrl.substring("lb://".length());
        var instances = discoveryClient.getInstances(serviceId);
        if (instances.isEmpty()) {
            throw Wire.problem(503, "PROVIDER_UNAVAILABLE", "A required service is not registered in Eureka.");
        }
        int index = Math.floorMod(instanceCursor.getAndIncrement(), instances.size());
        ServiceInstance instance = instances.get(index);
        return instance.getUri().resolve(path);
    }
}
