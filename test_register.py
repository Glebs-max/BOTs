# test_register.py
import httpx
import json

url = "http://127.0.0.1:8080/max/message"
headers = {"Content-Type": "application/json"}
payload = {
    "message": {
        "from": {"id": 740400188249, "phone": "+79000724710"},
        "text": "glebsdv2@gmail.com"
    }
}

with httpx.Client() as client:
    resp = client.post(url, json=payload, headers=headers)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text}")
