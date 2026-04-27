from fastapi import FastAPI
import uvicorn

app = FastAPI()

@app.post("/bot/sendMessage")
async def send_message(payload: dict):
    print(f"MAX Stub: отправлено {payload.get('chat_id')} → {payload.get('text')}")
    print(f"   Кнопка: {payload.get('reply_markup', {}).get('inline_keyboard')}")
    return {"ok": True, "result": {"message_id": 1001}}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)