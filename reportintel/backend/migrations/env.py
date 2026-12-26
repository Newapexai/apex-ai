import asyncio

from alembic import context
from reportintel.config import settings
from reportintel.models import Base
from sqlalchemy.ext.asyncio import create_async_engine


def _run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _online():
    engine = create_async_engine(settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
        await connection.commit()
    await engine.dispose()


asyncio.run(_online())
