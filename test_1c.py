import pika
import json
import time

conn = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
ch = conn.channel()
ch.queue_declare(queue='from_1c_to_bot', durable=True)

msg = {
    "phone": "+79000724710",
    "order_id": "ORD-001",
    "message": "Машина на месте. Подтвердите получение груза.",
    "timestamp": "2026-04-16T10:00:00Z"
}

print("Имитатор 1С запущен. Отправляю тестовые сообщения раз в 10 сек...")

while True:
    ch.basic_publish(
        exchange='',
        routing_key='from_1c_to_bot',
        body=json.dumps(msg),
        properties=pika.BasicProperties(delivery_mode=2)
    )
    print(f"1С -> очередь: {msg['order_id']}")
    time.sleep(60)