package ma.medrestore.demo;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoConfig {
    @Bean
    FilterRegistrationBean<Wire.CorrelationFilter> correlationFilter() {
        var filter = new FilterRegistrationBean<>(new Wire.CorrelationFilter());
        filter.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return filter;
    }

    @Bean
    @Order(1)
    SecurityFilterChain internalSecurity(HttpSecurity http) throws Exception {
        // Internal controllers validate the caller's service token and owner.
        return http.securityMatcher("/internal/v1/**")
                .csrf(csrf -> csrf.disable())
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain demoSecurity(HttpSecurity http, ObjectProvider<JwtDecoder> decoders) throws Exception {
        JwtDecoder decoder = decoders.getIfAvailable();
        http.csrf(csrf -> csrf.disable()).sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        http.authorizeHttpRequests(auth -> {
            auth.requestMatchers("/actuator/health/**", "/actuator/prometheus", "/v3/api-docs/**").permitAll();
            if (decoder != null) auth.requestMatchers("/api/**").authenticated();
            auth.anyRequest().denyAll();
        });
        var unauthorized = Wire.problem(401, "UNAUTHORIZED", "Sign in to continue.");
        http.exceptionHandling(errors -> errors
                .authenticationEntryPoint((req, res, ex) -> Wire.writeProblem(res, unauthorized))
                .accessDeniedHandler((req, res, ex) -> Wire.writeProblem(res, unauthorized)));
        if (decoder != null) {
            http.oauth2ResourceServer(oauth -> oauth
                    .authenticationEntryPoint((req, res, ex) -> Wire.writeProblem(res, unauthorized))
                    .jwt(jwt -> jwt.decoder(decoder)));
        }
        return http.build();
    }
}
