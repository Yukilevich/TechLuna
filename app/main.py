import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.payments import router as payments_router
from app.broker import broker
from app.core.config import settings
from app.outbox_publisher import publish_outbox_forever


@asynccontextmanager
async def lifespan(_: FastAPI):
    await broker.connect()
    stop_event = asyncio.Event()
    task = asyncio.create_task(publish_outbox_forever(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await task
        await broker.close()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(payments_router)
