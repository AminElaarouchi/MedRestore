package ma.medrestore.gateway;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Collections;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.filter.OncePerRequestFilter;

@Configuration
class GatewaySecurity {
    private static final String CORRELATION = "X-Correlation-ID";

    @Bean
    SecurityFilterChain gatewayFilterChain(HttpSecurity http, ObjectProvider<JwtDecoder> decoders, ObjectMapper json)
            throws Exception {
        JwtDecoder decoder = decoders.getIfAvailable();
        http.csrf(AbstractHttpConfigurer::disable);
        http.sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        http.authorizeHttpRequests(auth -> {
            auth.requestMatchers("/actuator/health", "/actuator/health/**", "/actuator/prometheus",
                    "/swagger-ui/**", "/swagger-ui.html", "/v3/api-docs/**", "/docs/**").permitAll();
            if (decoder != null) {
                auth.requestMatchers("/api/**").authenticated();
            }
            auth.anyRequest().denyAll();
        });
        http.exceptionHandling(errors -> errors
                .authenticationEntryPoint((req, res, ex) -> unauthorized(res, json))
                .accessDeniedHandler((req, res, ex) -> unauthorized(res, json)));
        if (decoder != null) {
            http.oauth2ResourceServer(oauth -> oauth
                    .authenticationEntryPoint((req, res, ex) -> unauthorized(res, json))
                    .jwt(jwt -> jwt.decoder(decoder)));
        }
        return http.build();
    }

    @Bean
    FilterRegistrationBean<OncePerRequestFilter> correlationHeaders() {
        var bean = new FilterRegistrationBean<OncePerRequestFilter>(new OncePerRequestFilter() {
            @Override
            protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                    throws ServletException, IOException {
                String id = correlation(request.getHeader(CORRELATION));
                response.setHeader(CORRELATION, id);
                chain.doFilter(new HttpServletRequestWrapper(request) {
                    @Override
                    public String getHeader(String name) {
                        if (name.equalsIgnoreCase(CORRELATION)) return id;
                        if (name.equalsIgnoreCase("X-Owner-ID")) return null;
                        return super.getHeader(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaders(String name) {
                        if (name.equalsIgnoreCase(CORRELATION)) return Collections.enumeration(java.util.List.of(id));
                        if (name.equalsIgnoreCase("X-Owner-ID")) return Collections.emptyEnumeration();
                        return super.getHeaders(name);
                    }

                    @Override
                    public java.util.Enumeration<String> getHeaderNames() {
                        var names = Collections.list(super.getHeaderNames());
                        names.removeIf(name -> name.equalsIgnoreCase(CORRELATION) || name.equalsIgnoreCase("X-Owner-ID"));
                        names.add(CORRELATION);
                        return Collections.enumeration(names);
                    }
                }, response);
                if (!response.isCommitted()) response.setHeader(CORRELATION, id);
            }
        });
        bean.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return bean;
    }

    private static String correlation(String value) {
        if (value != null && value.length() == 36) {
            try {
                return UUID.fromString(value).toString();
            } catch (IllegalArgumentException ignored) { }
        }
        return UUID.randomUUID().toString();
    }

    private static void unauthorized(HttpServletResponse response, ObjectMapper json) throws IOException {
        response.setStatus(401);
        response.setHeader("WWW-Authenticate", "Bearer");
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        json.writeValue(response.getOutputStream(), json.createObjectNode()
                .put("type", "urn:medrestore:problem:unauthorized").put("title", "UNAUTHORIZED")
                .put("status", 401).put("detail", "Sign in to continue.")
                .put("code", "UNAUTHORIZED").put("correlationId", response.getHeader(CORRELATION)));
    }
}
