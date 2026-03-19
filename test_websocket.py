"""
WebSocket Test Script for Live Classroom
=========================================
Usage:
    python3 test_websocket.py

Before running:
  1. Server must be running: uvicorn main:app --reload --port 8000
  2. Fill in TOKEN and CLASSROOM_ID below from your /docs flow
"""

import asyncio
import json
import websockets

# ── Fill these in before running ──────────────────────────────────────────────
TOKEN       = "paste_your_jwt_token_here"          # from POST /auth/login
CLASSROOM_ID = "paste_your_classroom_id_here"       # from POST /classrooms
# ──────────────────────────────────────────────────────────────────────────────

WS_URL = f"ws://localhost:8000/classrooms/{CLASSROOM_ID}/ws?token={TOKEN}"


async def test_websocket():
    print(f"\n🔌 Connecting to: {WS_URL}\n")

    async with websockets.connect(WS_URL) as ws:
        print("✅ Connected!\n")

        # ── Test 1: Receive the "user_connected" event ─────────────────────
        event = await asyncio.wait_for(ws.recv(), timeout=5)
        data = json.loads(event)
        print(f"📥 Event received: {data['event']}")
        print(f"   User: {data.get('user_name')}")
        print(f"   Participants online: {data.get('participants_online')}\n")

        # ── Test 2: Send a chat message ────────────────────────────────────
        msg = {"message": "Hello from WebSocket test! 👋"}
        await ws.send(json.dumps(msg))
        print(f"📤 Sent: {msg}")

        # ── Test 3: Receive our own chat message echoed back ───────────────
        echo = await asyncio.wait_for(ws.recv(), timeout=5)
        data = json.loads(echo)
        print(f"\n📥 Event received: {data['event']}")
        print(f"   From: {data.get('from_user_name')}")
        print(f"   Message: {data.get('message')}\n")

        # ── Test 4: Send a few more messages ──────────────────────────────
        for i in range(1, 4):
            msg = {"message": f"Test message #{i}"}
            await ws.send(json.dumps(msg))
            resp = await asyncio.wait_for(ws.recv(), timeout=5)
            data = json.loads(resp)
            print(f"✅ Message {i} echoed back: {data.get('message')}")

        print("\n🔒 Closing connection...")

    print("✅ WebSocket test complete! Disconnected cleanly.\n")


if __name__ == "__main__":
    asyncio.run(test_websocket())
