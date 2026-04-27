# test_single.py
import pika
import json

conn = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
ch = conn.channel()
ch.queue_declare(queue='from_1c_to_bot', durable=True)

msg = {
    "phone": "+79000724710",
    "order_id": "TEST-SINGLE",
    "message": "Тестовое уведомление (одно сообщение)",
    "timestamp": "2026-04-23T12:00:00Z"
}

ch.basic_publish(
    exchange='',
    routing_key='from_1c_to_bot',
    body=json.dumps(msg),
    properties=pika.BasicProperties(delivery_mode=2)
)
print("Одно сообщение отправлено в очередь")
conn.close()