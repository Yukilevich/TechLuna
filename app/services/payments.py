import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox import OutboxEvent
from app.models.payment import Payment
from app.schemas.payment import PaymentCreateRequest


async def create_payment(
    session: AsyncSession,
    request: PaymentCreateRequest,
    idempotency_key: str,
) -> Payment:
    existing_payment = await session.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if existing_payment:
        return existing_payment

    payment = Payment(
        amount=request.amount,
        currency=request.currency,
        description=request.description,
        metadata_json=request.metadata,
        idempotency_key=idempotency_key,
        webhook_url=str(request.webhook_url),
    )
    session.add(payment)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        existing_payment = await session.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
        if existing_payment:
            return existing_payment
        raise

    outbox_event = OutboxEvent(
        event_type="payment.created",
        routing_key="payments.new",
        payload={"payment_id": str(payment.id), "created_at": datetime.now(timezone.utc).isoformat()},
    )
    session.add(outbox_event)
    await session.commit()
    await session.refresh(payment)
    return payment


async def get_payment_by_id(session: AsyncSession, payment_id: uuid.UUID) -> Payment:
    payment = await session.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return payment
