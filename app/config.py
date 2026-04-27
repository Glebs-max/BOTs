# app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # RabbitMQ
    RABBIT_HOST: str = "localhost"
    RABBIT_PORT: int = 5672
    RABBIT_USER: str = "guest"
    RABBIT_PASS: str = "guest"
    QUEUE_IN: str = "from_1c_to_bot"
    QUEUE_OUT: str = "from_bot_to_1c"

    # MAX Bot API
    MAX_API_URL: str = "https://platform-api.max.ru"
    MAX_TOKEN: str = ""  # Берётся из .env
    TEST_CHAT_ID: str = "+79000000000"

    # База данных
    DATABASE_URL: str = "postgresql://postgres:1234@localhost:5432/max_bot"

    WEBHOOK_URL: str = "https://your-server.com"  # публичный адрес сервера


settings = Settings()


# Отладка (удалить в продакшене)
if __name__ == "__main__":
    print(f"DEBUG: MAX_API_URL = {settings.MAX_API_URL}")
    print(f"DEBUG: MAX_TOKEN = {'***' + settings.MAX_TOKEN[-10:] if settings.MAX_TOKEN else 'EMPTY'}")
    print(f"DEBUG: TEST_CHAT_ID = {settings.TEST_CHAT_ID}")