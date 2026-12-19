from alembic import context
from backend.app.db import engine, Base


def render(kind, obj, ctx):
    if kind == "type" and obj.__class__.__name__ == "Private":
        return "sa.LargeBinary()"
    return False


opts = dict(target_metadata=Base.metadata, render_item=render)
if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True, **opts)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, **opts)
        with context.begin_transaction():
            context.run_migrations()
