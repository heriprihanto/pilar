from logging.config import fileConfig

from sqlalchemy import text

from alembic import context
from app.core.config import Settings
from app.core.database import Database
from app.models import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=Settings().database_url.get_secret_value(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    database = Database(Settings())
    try:
        with database.engine.connect() as connection:
            # Extension-owned tables (e.g. PostGIS spatial_ref_sys) are managed by
            # PostgreSQL, never by PILAR migrations. Other unknown tables remain
            # visible to autogenerate so genuine schema drift is still reported.
            extension_tables = set(
                connection.execute(
                    text(
                        "SELECT n.nspname, c.relname FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid = c.relnamespace "
                        "JOIN pg_depend d ON d.objid = c.oid "
                        "AND d.classid = 'pg_class'::regclass "
                        "AND d.refclassid = 'pg_extension'::regclass AND d.deptype = 'e' "
                        "WHERE c.relkind IN ('r', 'p')"
                    )
                ).tuples()
            )
            # Finish the introspection transaction before Alembic owns the
            # migration transaction, including actual DDL commits.
            connection.commit()

            def include_object(obj, name, type_, reflected, compare_to):
                return not (
                    type_ == "table"
                    and reflected
                    and compare_to is None
                    and (obj.schema or connection.dialect.default_schema_name, name)
                    in extension_tables
                )

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                include_object=include_object,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        database.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
