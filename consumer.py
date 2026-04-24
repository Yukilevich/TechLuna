import asyncio
import random
from datetime import datetime, timezone

import aiohttp
from faststream import FastStream
from faststream.rabbit import ExchangeType, RabbitExchange, RabbitQueue
from sqlalchemy.ext.asyncio import AsyncSession

from app.broker import broker
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.payment import Payment, PaymentStatus

exchange = RabbitExchange(settings.payments_exchange, type=ExchangeType.DIRECT, durable=True)
payments_new_queue = RabbitQueue(
    settings.payments_new_queue,
    durable=True,
    arguments={"x-dead-letter-exchange": settings.payments_exchange, "x-dead-letter-routing-key": settings.payments_dlq_queue},
)
payments_dlq_queue = RabbitQueue(settings.payments_dlq_queue, durable=True)

app = FastStream(broker)


async def notify_webhook(webhook_url: str, payload: dict) -> bool:
    async with aiohttp.ClientSession() as session:
        for attempt in range(1, 4):
            try:
                async with session.post(webhook_url, json=payload, timeout=10) as response:
                    if 200 <= response.status < 300:
                        return True
            except Exception:
                pass
            await asyncio.sleep(2 ** attempt)
    return False


async def process_payment(session: AsyncSession, payment_id: str) -> Payment:
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise ValueError("Payment not found")

    await asyncio.sleep(random.randint(2, 5))
    payment.status = PaymentStatus.succeeded if random.random() <= 0.9 else PaymentStatus.failed
    payment.processed_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(payment)
    return payment


@broker.subscriber(payments_new_queue, exchange=exchange)
async def handle_new_payment(message: dict):
    payment_id = message["payment_id"]
    retry_count = int(message.get("retry_count", 0))

    try:
        async with SessionLocal() as session:
            payment = await process_payment(session=session, payment_id=payment_id)
            ok = await notify_webhook(
                payment.webhook_url,
                {
                    "payment_id": str(payment.id),
                    "status": payment.status.value,
                    "processed_at": payment.processed_at.isoformat() if payment.processed_at else None,
                },
            )
            if not ok:
                raise RuntimeError("Webhook delivery failed")
    except Exception:
        if retry_count >= 2:
            await broker.publish(
                {"payment_id": payment_id, "reason": "processing_failed"},
                queue=settings.payments_dlq_queue,
                exchange=settings.payments_exchange,
            )
            return

        await asyncio.sleep(2 ** (retry_count + 1))
        await broker.publish(
            {"payment_id": payment_id, "retry_count": retry_count + 1},
            queue=settings.payments_new_queue,
            exchange=settings.payments_exchange,
        )


if __name__ == "__main__":
    asyncio.run(app.run())
