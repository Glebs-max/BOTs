# app/main.py
from fastapi import FastAPI, Request, HTTPException
from contextlib import asynccontextmanager
from .rabbit import get_channel
from .bot_logic import process_message, handle_callback, register_user, list_pending_users, approve_user, max_bot
from .config import settings
import aio_pika
import json
import asyncio
import structlog
import httpx  # нужен для get_ngrok_url
from maxapi.exceptions import InvalidToken
from maxapi.enums.update import UpdateType # нужен для subscribe_webhook

logger = structlog.get_logger()


# Функция перенесена сюда из config.py — здесь её место
async def get_ngrok_url() -> str | None:
    """Получает текущий публичный URL ngrok автоматически"""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get("http://localhost:4040/api/tunnels", timeout=3)
            tunnels = resp.json().get("tunnels", [])
            for tunnel in tunnels:
                if tunnel.get("proto") == "https":
                    return tunnel["public_url"]
    except Exception:
        return None


async def rabbit_consumer():
    try:
        channel = await get_channel()
        queue = await channel.declare_queue(settings.QUEUE_IN, durable=True)
        logger.info("Consumer запущен", queue=queue.name)

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    try:
                        payload = json.loads(message.body)
                        await process_message(payload)
                    except Exception as e:
                        logger.error("Ошибка обработки сообщения", error=str(e), exc_info=True)
    except Exception as e:
        logger.error("Ошибка запуска consumer", error=str(e), exc_info=True)
        raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        if settings.MAX_TOKEN:
            me = await max_bot.get_me()
            logger.info("MAX Bot API подключён", bot=getattr(me, 'username', 'unknown'))

            # Пробуем получить ngrok URL, иначе берём из настроек
            webhook_url = await get_ngrok_url() or settings.WEBHOOK_URL

            await max_bot.subscribe_webhook(
                url=f"{webhook_url}/max/webhook",
                update_types=[UpdateType.MESSAGE_CALLBACK, UpdateType.MESSAGE_CREATED]
            )
            logger.info("Вебхук зарегистрирован", url=f"{webhook_url}/max/webhook")

    except InvalidToken:
        logger.error("Неверный токен MAX API — отправка не будет работать")
    except Exception as e:
        logger.warning("Не удалось проверить MAX API", error=str(e))

    await get_channel()
    asyncio.create_task(rabbit_consumer())
    yield


app = FastAPI(title="MAX Bot Bridge", lifespan=lifespan)


@app.post("/max/webhook")
async def webhook(request: Request):
    data = await request.json()
    logger.info("Входящий webhook от MAX", data=data)  # смотрим реальную структуру

    update_type = data.get("update_type")

    if update_type == "message_callback":
        cb = data.get("callback", {})
        callback_data = cb.get("payload", "")
        callback_id = cb.get("callback_id", "")
        message_id = cb.get("message", {}).get("body", {}).get("mid", 0)

        if callback_data:
            await handle_callback(
                callback_data=callback_data,
                message_id=message_id,
                callback_id=callback_id
            )
        else:
            logger.warning("Пустой callback payload", raw=data)

    elif update_type == "message_created":
        # Логика обработки текстовых сообщений прямо здесь — без отдельной функции
        message = data.get("message", {})
        body = message.get("body", {})
        text = body.get("text", "").strip()
        sender = message.get("sender", {})
        user_id = sender.get("user_id")
        phone = sender.get("phone")

        if not user_id:
            logger.warning("user_id не найден в message_created", data=data)
            return {"ok": True}

        if text and ("@" in text or text.startswith("+")):
            email = text if "@" in text else None
            reg_phone = text if text.startswith("+") else phone

            result = await register_user(
                phone=reg_phone or phone,
                email=email,
                chat_id=str(user_id)
            )
            try:
                await max_bot.send_message(
                    user_id=int(user_id),
                    text=result.get("message", "Статус обновлён")
                )
            except Exception as e:
                logger.warning("Не удалось отправить ответ пользователю", error=str(e))
        else:
            try:
                await max_bot.send_message(
                    user_id=int(user_id),
                    text="Для регистрации отправьте:\n• Ваш корпоративный email ИЛИ\n• Номер телефона в формате +7..."
                )
            except Exception as e:
                logger.warning("Не удалось отправить подсказку", error=str(e))

    return {"ok": True}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "max_bot_bridge"}


@app.post("/bot/command/start")
async def cmd_start(request: Request):
    data = await request.json()
    result = await register_user(
        phone=data.get("phone"),
        email=data.get("email"),
        chat_id=data.get("chat_id")
    )
    return result


@app.get("/bot/command/admin/list")
async def cmd_admin_list(token: str):
    if token != settings.MAX_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")
    users = await list_pending_users()
    return {"pending_users": users}


@app.post("/bot/command/admin/approve")
async def cmd_admin_approve(request: Request, token: str):
    if token != settings.MAX_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")
    data = await request.json()
    result = await approve_user(phone=data.get("phone"))
    return result