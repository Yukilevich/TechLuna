import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.broker import broker
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.outbox import OutboxEvent


async def publish_outbox_forever(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        async with SessionLocal() as session:
            events = (
                await session.scalars(
                    select(OutboxEvent)
                    .where(OutboxEvent.published.is_(False))
                    .order_by(OutboxEvent.created_at.asc())
                    .limit(100)
                )
            ).all()

            for event in events:
                try:
                    await broker.publish(event.payload, queue=event.routing_key, exchange=settings.payments_exchange)
                    event.published = True
                    event.published_at = datetime.now(timezone.utc)
                finally:
                    event.publish_attempts += 1

            if events:
                await session.commit()

        await asyncio.sleep(settings.outbox_poll_interval_seconds)
