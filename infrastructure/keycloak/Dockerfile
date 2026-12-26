FROM quay.io/keycloak/keycloak:26.2

COPY --chown=1000:0 infrastructure/keycloak/medrestore-realm.json /opt/keycloak/data/import/medrestore-realm.json
COPY infrastructure/keycloak/themes/medrestore /opt/keycloak/themes/medrestore
COPY frontend/public/medrestore-mark.png /opt/keycloak/themes/medrestore/login/resources/img/medrestore-mark.png
