-- Read-only inspection. Run against a staging database first.
SELECT current_user AS app_role, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles WHERE rolname = current_user;

SELECT
    has_schema_privilege(current_user, 'harmony_sweets', 'USAGE') AS schema_usage,
    has_schema_privilege(current_user, 'harmony_sweets', 'CREATE') AS schema_create;

SELECT table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'harmony_sweets' AND grantee = current_user
ORDER BY table_name, privilege_type;
