# Databricks notebook source
# MAGIC %pip install -q "psycopg[binary]" "databricks-sdk>=0.70" --upgrade
# MAGIC dbutils.library.restartPython()

# COMMAND ----------
# Least privilege for the app's service principal: read/write the operational tables only.
import psycopg
from databricks.sdk import WorkspaceClient
EP = "projects/dsoncall-febar/branches/production/endpoints/primary"
APP_ROLE = dbutils.widgets.get("app_role") if "app_role" in [w.name for w in dbutils.widgets.getAll()] else "2951bc3a-ebc5-4d15-a944-fcec54721811"
w = WorkspaceClient()
host = w.postgres.get_endpoint(name=EP).status.hosts.host
tok = w.postgres.generate_database_credential(endpoint=EP).token
with psycopg.connect(host=host, dbname="databricks_postgres", user=w.current_user.me().user_name, password=tok, sslmode="require", autocommit=True) as c:
    c.execute(f'GRANT USAGE ON SCHEMA oncall TO "{APP_ROLE}"')
    c.execute(f'GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA oncall TO "{APP_ROLE}"')
    c.execute(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA oncall TO "{APP_ROLE}"')
    print(c.execute("SELECT grantee, table_name, string_agg(privilege_type, ',') FROM information_schema.role_table_grants "
                    "WHERE table_schema='oncall' AND grantee=%s GROUP BY 1,2 ORDER BY 2", (APP_ROLE,)).fetchall())
