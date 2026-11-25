-- SCRUM-54: Keycloak keeps its users, roles and sessions in its own database
-- on the shared Postgres server. Keycloak creates and upgrades its own tables
-- on first start, so we never write SQL against this database.
CREATE DATABASE keycloak;
