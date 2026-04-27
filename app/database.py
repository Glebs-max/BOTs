# app/database.py
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.sql import func
import enum
from .config import settings

Base = declarative_base()


# Статусы пользователя
class UserStatus(str, enum.Enum):
    PENDING = "pending"      # Заявка на регистрацию
    APPROVED = "approved"    # Доступ разрешён
    REJECTED = "rejected"    # Отказано


# Статусы сообщения
class MessageStatus(str, enum.Enum):
    SENT = "sent"
    DELIVERED = "delivered"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    ERROR = "error"


# Таблица пользователей
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(20), unique=True, nullable=False, index=True)
    email = Column(String(120), nullable=True)
    chat_id = Column(String(100), nullable=True)  # Внутренний user_id в MAX (число как строка)
    status = Column(Enum(UserStatus), default=UserStatus.PENDING)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<User(phone='{self.phone}', status='{self.status}')>"


# Таблица сообщений (история)
class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(100), nullable=False, index=True)
    user_phone = Column(String(20), nullable=False)
    payload_json = Column(Text, nullable=False)  # Полный JSON от 1С
    status = Column(Enum(MessageStatus), default=MessageStatus.SENT)
    callback_data = Column(String(200), nullable=True)  # Данные от кнопки
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<Message(order_id='{self.order_id}', status='{self.status}')>"


# Подключение к БД
def get_engine():
    return create_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_pre_ping=True
    )


# Сессия для работы с БД
def get_session() -> Session:
    engine = get_engine()
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return SessionLocal()


# Инициализация БД
def init_db():
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    print("База данных инициализирована")