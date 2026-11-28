import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from core.config import Settings
from core.db.engine import to_sync_dsn
from core.logging_config import configure_logging, get_logger

MAINTENANCE_DATABASE = "postgres"
AUDIT_WRITER_ROLE = "belo_audit_writer"

logger = get_logger(__name__)


def ensure_database(dsn: str) -> None:
    database_name = conninfo_to_dict(dsn)["dbname"]
    maintenance_dsn = make_conninfo(dsn, dbname=MAINTENANCE_DATABASE)
    with psycopg.connect(maintenance_dsn, autocommit=True) as connection:
        existing_database = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (database_name,)
        ).fetchone()
        if existing_database is not None:
            return
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
    logger.info("database_created", database=database_name)


def ensure_databases(dsns: list[str]) -> None:
    for dsn in dsns:
        ensure_database(to_sync_dsn(dsn))


def ensure_audit_app_role(admin_dsn: str, app_dsn: str) -> None:
    """Create the audit writer group and the app login role that the backend uses.

    The group gets SELECT and INSERT on the audit tables in the audit migration. The login
    role only inherits that, so the backend can never rewrite history even with a bug.
    """
    app_conninfo = conninfo_to_dict(to_sync_dsn(app_dsn))
    app_role = app_conninfo["user"]
    admin_role = conninfo_to_dict(to_sync_dsn(admin_dsn))["user"]
    with psycopg.connect(to_sync_dsn(admin_dsn), autocommit=True) as connection:
        _ensure_role(connection, AUDIT_WRITER_ROLE, login_password=None)
        if app_role == admin_role:
            logger.warning("audit_app_role_is_owner", role=app_role)
            return
        _ensure_role(connection, app_role, login_password=app_conninfo.get("password"))
        connection.execute(
            sql.SQL("GRANT {} TO {}").format(
                sql.Identifier(AUDIT_WRITER_ROLE), sql.Identifier(app_role)
            )
        )
    logger.info("audit_app_role_ready", role=app_role)


def _ensure_role(connection: psycopg.Connection, role: str, login_password: str | None) -> None:
    existing_role = connection.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
    ).fetchone()
    if existing_role is not None:
        return
    if login_password is None:
        connection.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
        return
    connection.execute(
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(role), sql.Literal(login_password)
        )
    )


if __name__ == "__main__":
    settings = Settings()
    configure_logging(settings.log_format)
    ensure_databases([settings.db.product_url, settings.db.agent_url, settings.db.audit_admin_url])
    ensure_audit_app_role(settings.db.audit_admin_url, settings.db.audit_url)
