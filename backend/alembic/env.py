from importlib import import_module
from logging.config import fileConfig

from sqlalchemy import MetaData, engine_from_config, pool

from alembic import context
from core.config import DbSettings
from core.db import AgentBase, AuditBase, ProductBase, to_sync_dsn

config = context.config

LANGGRAPH_CHECKPOINT_TABLE_PREFIX = "checkpoint"
PRODUCT_SECTION = "product"
AGENT_SECTION = "agent"
AUDIT_SECTION = "audit"
PRODUCT_MODEL_MODULES = (
    "modules.auth.models",
    "modules.belo_gateway.models",
    "modules.mail_gateway.models",
    "modules.statements.models",
    "modules.policy.models",
    "modules.payments.models",
    "modules.agent.models",
    "modules.advisor.models",
    "modules.audit.models",
    "modules.realtime.models",
    "modules.webhooks.models",
    "modules.whatsapp_gateway.models",
    "modules.calendar.models",
    "modules.onboarding.models",
    "modules.bill_intake.models",
)
AUDIT_MODEL_MODULES = ("modules.audit.ledger_models",)
AGENT_MODEL_MODULES = ("modules.memory.models", "modules.financial_memory.models")

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _target_metadata() -> MetaData:
    if config.config_ini_section == AGENT_SECTION:
        for model_module in AGENT_MODEL_MODULES:
            import_module(model_module)
        return AgentBase.metadata
    if config.config_ini_section == AUDIT_SECTION:
        for model_module in AUDIT_MODEL_MODULES:
            import_module(model_module)
        return AuditBase.metadata
    for model_module in PRODUCT_MODEL_MODULES:
        import_module(model_module)
    return ProductBase.metadata


def _section_url() -> str:
    db_settings = DbSettings()
    section_urls = {
        PRODUCT_SECTION: db_settings.product_url,
        AGENT_SECTION: db_settings.agent_url,
        AUDIT_SECTION: db_settings.audit_admin_url,
    }
    return to_sync_dsn(section_urls[config.config_ini_section])


def _include_name(name: str | None, type_: str, parent_names: dict[str, str | None]) -> bool:
    is_langgraph_table = type_ == "table" and (name or "").startswith(
        LANGGRAPH_CHECKPOINT_TABLE_PREFIX
    )
    return not is_langgraph_table


def _version_table() -> str:
    return config.get_main_option("version_table") or "alembic_version"


def run_migrations_offline() -> None:
    context.configure(
        url=_section_url(),
        target_metadata=_target_metadata(),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table=_version_table(),
        include_name=_include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _section_url()
    connectable = engine_from_config(configuration, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=_target_metadata(),
            version_table=_version_table(),
            include_name=_include_name,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
