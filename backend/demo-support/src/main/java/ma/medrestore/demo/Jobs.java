package ma.medrestore.demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.slf4j.MDC;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

public final class Jobs {
    public record Job(UUID id, UUID owner, String correlation, String signature, int attempts, ObjectNode body) {}

    public interface Processor {
        ObjectNode run(Job job);
    }

    private final JdbcTemplate db;
    private final byte[] cursorKey;
    private final String kind;

    public Jobs(JdbcTemplate db, String cursorKey, String kind) {
        this.db = db;
        this.cursorKey = cursorKey.getBytes(StandardCharsets.UTF_8);
        this.kind = kind;
    }

    public ObjectNode replay(UUID owner, UUID key, String signature) {
        var rows = db.query("select * from job where owner_id=? and request_key=?", Jobs::row, owner, key);
        if (rows.isEmpty()) return null;
        Job job = rows.getFirst();
        if (!job.signature().equals(signature)) {
            throw Wire.problem(409, "IDEMPOTENCY_CONFLICT", "This key has already been used for a different request.");
        }
        return job.body();
    }

    public ObjectNode accept(UUID owner, UUID key, String signature, UUID id, ObjectNode body) {
        db.update("""
                insert into job(id,owner_id,request_key,signature,correlation,created_at,body)
                values (?,?,?,?,?,?,cast(? as jsonb)) on conflict(owner_id, request_key) do nothing
                """, id, owner, key, signature, Wire.correlation(), Timestamp.from(Instant.parse(body.path("createdAt").asText())),
                body.toString());
        return replay(owner, key, signature);
    }

    public ObjectNode find(UUID owner, UUID id) {
        var rows = db.query("select * from job where id=? and owner_id=?", Jobs::row, id, owner);
        if (rows.isEmpty()) throw Wire.missing();
        return rows.getFirst().body();
    }

    public boolean references(UUID owner, UUID image) {
        String field = kind.equals("restoration") ? "imageId" : "inputImageId";
        return Boolean.TRUE.equals(db.queryForObject("""
                select exists(select 1 from job where owner_id=? and (
                    body->>? = ? or body->>'canonicalInputImageId' = ? or body->>'restoredImageId' = ?
                    or body->>'referenceImageId' = ? or body->>'canonicalReferenceImageId' = ?
                    or body->>'noisyErrorMapImageId' = ?
                    or exists (select 1 from jsonb_array_elements(coalesce(body->'items','[]'::jsonb)) item
                               where item->>'restoredImageId'=? or item->>'errorMapImageId'=?)))
                """, Boolean.class, owner, field, image.toString(), image.toString(), image.toString(),
                image.toString(), image.toString(), image.toString(), image.toString(), image.toString()));
    }

    public ObjectNode page(UUID owner, int limit, String cursor) {
        if (limit < 1 || limit > 100) throw Wire.problem(400, "INVALID_LIMIT", "Limit must be between 1 and 100.");
        List<Job> rows;
        if (cursor == null) {
            rows = db.query("select * from job where owner_id=? order by created_at desc,id desc limit ?",
                    Jobs::row, owner, limit + 1);
        } else {
            String[] fields = decode(owner, cursor);
            rows = db.query("""
                    select * from job where owner_id=? and (created_at,id)<(?,?)
                    order by created_at desc,id desc limit ?
                    """, Jobs::row, owner, Timestamp.from(Instant.parse(fields[2])), UUID.fromString(fields[3]), limit + 1);
        }
        ObjectNode response = Wire.object().putNull("nextCursor");
        var items = response.putArray("items");
        rows.stream().limit(limit).map(Job::body).forEach(items::add);
        if (rows.size() > limit) {
            Job last = rows.get(limit - 1);
            String payload = owner + "|" + kind + "|" + last.body().path("createdAt").asText() + "|" + last.id()
                    + "|" + Instant.now().plusSeconds(86400).getEpochSecond();
            response.put("nextCursor", Base64.getUrlEncoder().withoutPadding().encodeToString(
                    payload.getBytes(StandardCharsets.UTF_8)) + "." + sign(payload));
        }
        return response;
    }

    private String[] decode(UUID owner, String cursor) {
        try {
            if (cursor.length() > 512) throw new IllegalArgumentException();
            String[] parts = cursor.split("\\.", -1);
            if (parts.length != 2) throw new IllegalArgumentException();
            String payload = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
            if (!MessageDigest.isEqual(sign(payload).getBytes(StandardCharsets.UTF_8),
                    parts[1].getBytes(StandardCharsets.UTF_8))) throw new IllegalArgumentException();
            String[] fields = payload.split("\\|", -1);
            if (fields.length != 5 || !owner.toString().equals(fields[0]) || !kind.equals(fields[1])
                    || Long.parseLong(fields[4]) < Instant.now().getEpochSecond()) throw new IllegalArgumentException();
            return fields;
        } catch (IllegalArgumentException ex) {
            throw Wire.problem(400, "INVALID_CURSOR", "The history cursor is invalid or expired.");
        }
    }

    private String sign(String payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(cursorKey, "HmacSHA256"));
            return Base64.getUrlEncoder().withoutPadding().encodeToString(mac.doFinal(payload.getBytes(StandardCharsets.UTF_8)));
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static Job row(ResultSet rs, int index) throws SQLException {
        return new Job(rs.getObject("id", UUID.class), rs.getObject("owner_id", UUID.class),
                rs.getString("correlation"), rs.getString("signature"), rs.getInt("attempts"),
                Wire.parse(rs.getString("body")));
    }

    @Configuration
    @EnableScheduling
    @ConditionalOnProperty(name = "demo.queue")
    public static class QueueConfig {
        @Bean
        DirectExchange jobExchange() { return new DirectExchange("medrestore.jobs.v1"); }

        @Bean
        DirectExchange deadExchange() { return new DirectExchange("medrestore.jobs.dead.v1"); }

        @Bean
        Queue jobQueue(@Value("${demo.queue}") String name, @Value("${demo.event}") String event) {
            return QueueBuilder.durable(name).deadLetterExchange("medrestore.jobs.dead.v1")
                    .deadLetterRoutingKey(event).build();
        }

        @Bean
        Queue deadQueue(@Value("${demo.queue}") String name) {
            return QueueBuilder.durable(name.replace(".requests.", ".dead.")).build();
        }

        @Bean
        Binding jobBinding(@Qualifier("jobQueue") Queue queue, @Qualifier("jobExchange") DirectExchange exchange,
                           @Value("${demo.event}") String event) {
            return BindingBuilder.bind(queue).to(exchange).with(event);
        }

        @Bean
        Binding deadBinding(@Qualifier("deadQueue") Queue queue, @Qualifier("deadExchange") DirectExchange exchange,
                            @Value("${demo.event}") String event) {
            return BindingBuilder.bind(queue).to(exchange).with(event);
        }

        @Bean
        Worker jobWorker(JdbcTemplate db, RabbitTemplate rabbit, Processor processor, @Value("${demo.event}") String event) {
            return new Worker(db, rabbit, processor, event);
        }
    }

    public static final class Worker {
        private static final org.slf4j.Logger LOG = org.slf4j.LoggerFactory.getLogger(Worker.class);
        private final JdbcTemplate db;
        private final RabbitTemplate rabbit;
        private final Processor processor;
        private final String event;
        private final String jobIdField;

        Worker(JdbcTemplate db, RabbitTemplate rabbit, Processor processor, String event) {
            this.db = db;
            this.rabbit = rabbit;
            this.processor = processor;
            this.event = event;
            this.jobIdField = event.startsWith("restoration.") ? "restorationId" : "observationId";
        }

        @Scheduled(fixedDelay = 1000)
        public void dispatch() {
            db.update("""
                    update job set state='FAILED', lease_id=null,
                        body=jsonb_set(jsonb_set(body,'{status}','"FAILED"'),'{completedAt}',to_jsonb(now())) ||
                            jsonb_build_object('failure',jsonb_build_object(
                            'code','JOB_TIMEOUT','message','The job exceeded its processing deadline.','retryable',true)) ||
                            case when body ? 'metricsStatus' then '{"metricsStatus":"FAILED"}'::jsonb else '{}'::jsonb end
                    where state in ('QUEUED','RUNNING') and created_at<=now()-interval '180 seconds'
                    """);
            List<Job> ready = db.query("""
                    select * from job where state in ('QUEUED','RUNNING') and next_dispatch<=now()
                    and (lease_until is null or lease_until<=now()) order by created_at limit 10
                    """, Jobs::row);
            for (Job job : ready) {
                UUID id = job.id();
                try {
                    var confirm = new CorrelationData(id.toString());
                    ObjectNode message = Wire.object().put("eventId", id.toString()).put("type", event)
                            .put("occurredAt", job.body().path("createdAt").asText())
                            .put("correlationId", job.correlation()).put("ownerId", job.owner().toString());
                    message.putObject("payload").put(jobIdField, id.toString());
                    rabbit.convertAndSend("medrestore.jobs.v1", event, message.toString(), confirm);
                    if (confirm.getFuture().get(2, java.util.concurrent.TimeUnit.SECONDS).isAck()
                            && confirm.getReturned() == null) {
                        db.update("update job set next_dispatch=now()+interval '10 seconds' where id=? and lease_id is null",
                                id);
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                } catch (Exception ex) {
                    LOG.warn("Job dispatch delayed for {}", id);
                    return;
                }
            }
        }

        @RabbitListener(queues = "${demo.queue}")
        public void work(String messageText) {
            ObjectNode message = Wire.parse(messageText);
            if (!event.equals(message.path("type").asText())) throw new IllegalArgumentException("Invalid job event");
            UUID id = Wire.uuid(Wire.text(message.path("payload"), jobIdField));
            UUID owner = Wire.uuid(Wire.text(message, "ownerId"));
            UUID lease = UUID.randomUUID();
            var claimed = db.query("""
                    update job set lease_id=?, lease_until=now()+interval '90 seconds', state='RUNNING', attempts=attempts+1,
                        body=jsonb_set(jsonb_set(body,'{status}','"RUNNING"'),'{startedAt}',
                        case when body->>'startedAt' is null then to_jsonb(now()) else body->'startedAt' end, true)
                    where id=? and owner_id=? and state in ('QUEUED','RUNNING') and created_at>now()-interval '180 seconds'
                    and (lease_until is null or lease_until<=now()) and next_attempt<=now()
                    returning *
                    """, Jobs::row, lease, id, owner);
            if (claimed.isEmpty()) return;
            Job job = claimed.getFirst();
            try (MDC.MDCCloseable ignored = MDC.putCloseable(Wire.CORRELATION, job.correlation())) {
                ObjectNode result = processor.run(job);
                finish(id, lease, "SUCCEEDED", result);
            } catch (Wire.Fault ex) {
                if (ex.retryable() && job.attempts() < (ex.status() == 429 ? 8 : 2)) {
                    db.update("""
                            update job set lease_id=null,lease_until=null,next_dispatch=now()+interval '2 seconds',
                              next_attempt=now()+interval '2 seconds' where id=? and lease_id=?
                            """, id, lease);
                } else {
                    fail(job, lease, ex);
                }
            } catch (RuntimeException ex) {
                LOG.error("Worker failed for {}", id, ex);
                fail(job, lease, Wire.problem(500, "PROCESSING_ERROR", "The job could not complete."));
            }
        }

        private void fail(Job job, UUID lease, Wire.Fault fault) {
            ObjectNode body = job.body().deepCopy();
            if (body.has("metricsStatus")) body.put("metricsStatus", "FAILED");
            body.putObject("failure").put("code", fault.code()).put("message", fault.getMessage())
                    .put("retryable", fault.retryable());
            finish(job.id(), lease, "FAILED", body);
        }

        private void finish(UUID id, UUID lease, String status, ObjectNode body) {
            body.put("status", status).put("completedAt", Instant.now().toString());
            db.update("""
                    update job set state=?,body=cast(? as jsonb),lease_id=null,lease_until=null
                    where id=? and lease_id=? and created_at>now()-interval '180 seconds'
                    """, status, body.toString(), id, lease);
        }
    }
}
