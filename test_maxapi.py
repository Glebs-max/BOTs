# test_maxapi.py
import asyncio
from maxapi import Bot


async def test():
    # Токен из .env (без Bearer!)
    bot = Bot(token="f9LHodD0cOJIVst-Q7FuS1dFdB6GG0O5HxgTPUG9lac_HFyR-6LPzUJpv1hmV6MYr-Ls0lQjWhCxKjMqxxIE")

    try:
        # Получаем информацию о боте - это проверит токен
        me = await bot.get_me()
        print(f"Бот авторизован: {me.username} (id={me.id})")

        await bot.send_message(
            user_id= 243367471,
            text="Тест через maxapi",
        )
        print("Сообщение отправлено!")

    except Exception as e:
        print(f"Ошибка: {type(e).__name__}: {e}")


asyncio.run(test())