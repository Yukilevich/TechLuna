# Асинхронный сервис процессинга платежей (FastAPI)

Сервис реализует все требования ТЗ:
- `POST /api/v1/payments` c заголовком `Idempotency-Key` (обязателен)
- `GET /api/v1/payments/{payment_id}`
- статический `X-API-Key` для всех API-эндпоинтов
- модель `Payment` с полями: `id`, `amount`, `currency`, `description`, `metadata`, `status`, `idempotency_key`, `webhook_url`, `created_at`, `processed_at`
- публикация события в `payments.new` через Outbox pattern
- один consumer: обработка платежа, обновление статуса, webhook-уведомление
- retry webhook/процессинга: до 3 попыток с экспоненциальной задержкой
- `payments.dlq` для сообщений, которые не прошли после 3 попыток
- Docker Compose окружение: `postgres`, `rabbitmq`, `migrate`, `api`, `consumer`

## Стек
- FastAPI + Pydantic v2
- SQLAlchemy 2.0 async
- PostgreSQL
- RabbitMQ + FastStream
- Alembic
- Docker Compose

## Запуск
```bash
docker compose up --build
```

API поднимется на `http://localhost:8000`.
RabbitMQ Management: `http://localhost:15672` (`guest` / `guest`).

## Пример создания платежа
```bash
curl -X POST "http://localhost:8000/api/v1/payments" ^
  -H "Content-Type: application/json" ^
  -H "X-API-Key: secret-key" ^
  -H "Idempotency-Key: pay-001" ^
  -d "{\"amount\": 1000.50, \"currency\": \"RUB\", \"description\": \"Order #1\", \"metadata\": {\"order_id\": 1}, \"webhook_url\": \"https://webhook.site/your-id\"}"
```

Пример ответа:
```json
{
  "payment_id": "uuid",
  "status": "pending",
  "created_at": "2026-04-22T12:00:00Z"
}
```

## Пример получения платежа
```bash
curl "http://localhost:8000/api/v1/payments/<payment_id>" ^
  -H "X-API-Key: secret-key"
```

## Поведение consumer
1. Читает сообщение из `payments.new`
2. Эмулирует обработку 2-5 секунд
3. Выставляет статус (`90% succeeded`, `10% failed`)
4. Отправляет webhook с результатом
5. При ошибке делает retry (до 3 попыток)
6. После 3 неуспехов отправляет в `payments.dlq`
