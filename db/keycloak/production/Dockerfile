FROM quay.io/keycloak/keycloak:26.0.7

ENV KC_DB=postgres KC_HEALTH_ENABLED=true KC_METRICS_ENABLED=true
RUN /opt/keycloak/bin/kc.sh build

# Only the production realm is shipped; passwords remain environment placeholders.
COPY --chown=keycloak:keycloak retedai-realm.json /opt/keycloak/data/import/retedai-realm.json
COPY --chown=keycloak:keycloak start-production.sh /opt/keycloak/bin/start-production.sh

ENTRYPOINT ["/bin/bash", "/opt/keycloak/bin/start-production.sh"]
CMD ["start", "--optimized", "--import-realm"]
