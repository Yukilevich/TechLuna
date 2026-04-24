import uuid

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import verify_api_key
from app.db.session import get_db_session
from app.schemas.payment import PaymentCreateRequest, PaymentCreateResponse, PaymentResponse
from app.services.payments import create_payment, get_payment_by_id

router = APIRouter(prefix="/api/v1/payments", tags=["payments"], dependencies=[Depends(verify_api_key)])


@router.post("", response_model=PaymentCreateResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_payment_endpoint(
    request: PaymentCreateRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    session: AsyncSession = Depends(get_db_session),
) -> PaymentCreateResponse:
    payment = await create_payment(session=session, request=request, idempotency_key=idempotency_key)
    return PaymentCreateResponse(payment_id=payment.id, status=payment.status, created_at=payment.created_at)


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment_endpoint(
    payment_id: uuid.UUID,
    session: AsyncSession = Depends(get_db_session),
) -> PaymentResponse:
    payment = await get_payment_by_id(session=session, payment_id=payment_id)
    return PaymentResponse.model_validate(payment)
