# test_rabbit.py
import aio_pika
import asyncio


async def test():
    try:
        print("Подключение к amqp://guest:guest@localhost:5672/ ...")
        connection = await aio_pika.connect_robust("amqp://guest:guest@localhost:5672/")
        print("Подключено!")

        channel = await connection.channel()
        print("Канал создан!")

        queue1 = await channel.declare_queue("from_1c_to_bot", durable=True, auto_delete=False)
        queue2 = await channel.declare_queue("from_bot_to_1c", durable=True, auto_delete=False)
        print("Очереди созданы!")

        await connection.close()
        print("Готово! Обновите RabbitMQ UI")

    except Exception as e:
        print(f"Ошибка: {type(e).__name__}: {e}")


asyncio.run(test())