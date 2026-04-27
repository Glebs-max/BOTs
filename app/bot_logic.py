# app/bot_logic.py
import structlog
import hashlib
import json
from datetime import datetime
from .rabbit import publish_to_1c
from .config import settings
from .database import get_session, User, Message, UserStatus, MessageStatus

# MAX API — официальные классы и исключения
from maxapi import Bot
from maxapi.types import CallbackButton, ButtonsPayload, Attachment
from maxapi.exceptions import InvalidToken, MaxApiError

logger = structlog.get_logger()

# Глобальный экземпляр бота
max_bot = Bot(token=settings.MAX_TOKEN)


def _get_hash(data: dict) -> str:
    return hashlib.md5(str(sorted(data.items())).encode()).hexdigest()


async def process_message(message: dict):
    msg_hash = _get_hash(message)

    with get_session() as db:
        # 1. Проверка идемпотентности
        existing = db.query(Message).filter(
            Message.order_id == message.get("order_id"),
            Message.payload_json == json.dumps(message, sort_keys=True)
        ).first()

        if existing and existing.status != MessageStatus.ERROR:
            logger.info("Дубликат, пропускаем", order_id=message.get("order_id"))
            return

        # 2. Проверка пользователя
        user = db.query(User).filter(User.phone == message.get("phone")).first()

        if not user or user.status != UserStatus.APPROVED:
            logger.warning("Пользователь не найден или не активен", phone=message.get("phone"))
            new_msg = Message(
                order_id=message.get("order_id", "UNKNOWN"),
                user_phone=message.get("phone"),
                payload_json=json.dumps(message, ensure_ascii=False),
                status=MessageStatus.ERROR
            )
            db.add(new_msg)
            db.commit()
            return

        # 3. Проверяем user_id (должен быть числом!)
        if not user.chat_id or not user.chat_id.isdigit():
            logger.error("Не указан user_id в БД", phone=message.get("phone"))
            return

        user_id = int(user.chat_id)

        # 4. Формируем клавиатуру через классы maxapi
        try:
            callback_btn = CallbackButton(
                text="Подтвердить",
                payload=f"CONFIRM:{message['order_id']}"
            )

            buttons_payload = ButtonsPayload(
                buttons=[[callback_btn]]
            )

            keyboard_attachment = Attachment(
                type="inline_keyboard",
                payload=buttons_payload
            )

        except Exception as e:
            logger.error("Ошибка формирования клавиатуры", error=str(e), exc_info=True)
            return

        # 5. ОТПРАВКА ЧЕРЕЗ MAXAPI
        # ОТЛАДКА: посмотрим, что формирует maxapi
        '''logger.debug(
            "Кнопка перед отправкой",
            callback_btn_type=type(callback_btn).__name__,
            callback_btn_text=getattr(callback_btn, 'text', None),
            callback_btn_payload=getattr(callback_btn, 'payload', None),
            buttons_payload=buttons_payload,
            attachment_type=getattr(keyboard_attachment, 'type', None)
        )'''
        try:
            sent_message = await max_bot.send_message(
                user_id=user_id,
                text=message["message"],
                attachments=[keyboard_attachment]
            )

            new_msg = Message(
                order_id=message.get("order_id"),
                user_phone=message.get("phone"),
                payload_json=json.dumps(message, ensure_ascii=False),
                status=MessageStatus.SENT,
                callback_data=f"CONFIRM:{message['order_id']}"
            )
            db.add(new_msg)
            db.commit()

            logger.info(
                "Отправлено в MAX",
                message_id=getattr(sent_message, 'id', 'unknown'),
                order_id=message.get("order_id")
            )

        except InvalidToken:
            logger.error("Неверный токен MAX API")
            _save_error(db, message, "InvalidToken")

        except MaxApiError as e:
            logger.error("Ошибка MAX API", error=str(e))
            _save_error(db, message, f"MaxApiError: {e}")

        except Exception as e:
            logger.error("Неизвестная ошибка", error=str(e), exc_info=True)
            _save_error(db, message, f"{type(e).__name__}: {e}")


def _save_error(db, message: dict, reason: str):
    """Вспомогательная функция для сохранения ошибки в БД"""
    new_msg = Message(
        order_id=message.get("order_id", "UNKNOWN"),
        user_phone=message.get("phone"),
        payload_json=json.dumps(message, ensure_ascii=False),
        status=MessageStatus.ERROR,
        callback_data=reason
    )
    db.add(new_msg)
    db.commit()


# app/bot_logic.py

# ИСПРАВЛЕНИЕ 3: добавляем callback_id и отвечаем на нажатие
async def handle_callback(callback_data: str, message_id: int, callback_id: str = ""):
    logger.info("Нажата кнопка", callback_data=callback_data, callback_id=callback_id)

    order_id = callback_data.split(":")[1] if ":" in callback_data else "UNKNOWN"

    # Получаем user_id чтобы отправить сообщение в чат
    user_id = None

    with get_session() as db:
        msg = db.query(Message).filter(Message.order_id == order_id).first()
        if msg:
            # Берём user_id из БД через телефон пользователя
            user = db.query(User).filter(User.phone == msg.user_phone).first()
            if user and user.chat_id and user.chat_id.isdigit():
                user_id = int(user.chat_id)

            msg.status = MessageStatus.CONFIRMED
            msg.confirmed_at = datetime.utcnow()
            msg.callback_data = callback_data
            db.commit()
            logger.info("Статус обновлён в БД", order_id=order_id)
        else:
            logger.warning("Заказ не найден в БД", order_id=order_id)

    # 1. Всплывающее уведомление (появляется поверх чата на пару секунд)
    if callback_id:
        try:
            await max_bot.send_callback(
                callback_id=callback_id,
                notification="Подтверждение принято"
            )
            logger.info("Ответ на callback отправлен", callback_id=callback_id)
        except Exception as e:
            logger.warning("Не удалось ответить на callback", error=str(e))

    # 2. Отдельное сообщение в чат — пользователь видит подтверждение
    if user_id:
        try:
            await max_bot.send_message(
                user_id=user_id,
                text=(
                    f"Заказ {order_id} подтверждён\n"
                    f"Время: {datetime.utcnow().strftime('%d.%m.%Y %H:%M')} UTC\n"
                    f"Спасибо!"
                )
            )
            logger.info("Сообщение-подтверждение отправлено пользователю", user_id=user_id)
        except Exception as e:
            logger.warning("Не удалось отправить сообщение пользователю", error=str(e))

    # 3. Отправляем подтверждение в 1С
    response = {
        "order_id": order_id,
        "status": "confirmed",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    await publish_to_1c(response)
    logger.info("Ответ отправлен в 1С", response=response)


# === Команды бота ===

async def register_user(phone: str, email: str, chat_id: str) -> dict:
    """Регистрация нового пользователя через /start"""
    with get_session() as db:
        existing = db.query(User).filter(User.phone == phone).first()
        if existing:
            return {
                "ok": False,
                "message": f"Пользователь {phone} уже зарегистрирован (статус: {existing.status})"
            }

        new_user = User(
            phone=phone,
            email=email,
            chat_id=chat_id,
            status=UserStatus.PENDING
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        logger.info("Новая заявка на регистрацию", phone=phone, email=email)
        return {
            "ok": True,
            "message": "Заявка отправлена на согласование админу",
            "user_id": new_user.id
        }


async def list_pending_users() -> list:
    """Список заявок на согласование (для админа)"""
    with get_session() as db:
        users = db.query(User).filter(User.status == UserStatus.PENDING).all()
        return [
            {"id": u.id, "phone": u.phone, "email": u.email, "chat_id": u.chat_id, "created_at": u.created_at}
            for u in users
        ]


async def approve_user(phone: str) -> dict:
    """Согласование заявки админом"""
    with get_session() as db:
        user = db.query(User).filter(User.phone == phone).first()
        if not user:
            return {"ok": False, "message": f"Пользователь {phone} не найден"}

        user.status = UserStatus.APPROVED
        db.commit()
        logger.info(" Пользователь согласован", phone=phone)
        return {"ok": True, "message": f"Пользователь {phone} активирован"}