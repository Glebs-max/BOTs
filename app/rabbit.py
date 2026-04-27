# app/rabbit.py
import aio_pika
from .config import settings
import structlog
import json

logger = structlog.get_logger()

_connection = None
_channel = None


async def get_connection():
    global _connection
    if _connection is None or _connection.is_closed:
        url = f"amqp://{settings.RABBIT_USER}:{settings.RABBIT_PASS}@{settings.RABBIT_HOST}:{settings.RABBIT_PORT}/"
        try:
            _connection = await aio_pika.connect_robust(url)
            logger.info("RabbitMQ подключён", url=url)
        except Exception as e:
            logger.error("Ошибка подключения к RabbitMQ", error=str(e))
            raise
    return _connection


async def get_channel():
    global _channel
    if _channel is None or _channel.is_closed:
        conn = await get_connection()
        _channel = await conn.channel()

        queue_in = await _channel.declare_queue(
            settings.QUEUE_IN,
            durable=True,
            auto_delete=False
        )
        queue_out = await _channel.declare_queue(
            settings.QUEUE_OUT,
            durable=True,
            auto_delete=False
        )

        logger.info(
            "Очереди созданы",
            queue_in=queue_in.name,
            queue_out=queue_out.name,
            messages_in=queue_in.declaration_result.message_count,
            messages_out=queue_out.declaration_result.message_count
        )

    return _channel


# app/rabbit.py

async def publish_to_1c(payload: dict):
    channel = await get_channel()
    await channel.default_exchange.publish(
        #  Было: str(payload).encode() — создавало невалидный Python-строку вместо JSON
        # Стало: json.dumps() — правильный JSON с двойными кавычками
        aio_pika.Message(
            body=json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ),
        routing_key=settings.QUEUE_OUT
    )
    logger.info("Ответ отправлен в 1С", payload=payload)