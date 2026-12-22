
import os
import asyncio
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from google import genai
from google.genai import types

load_dotenv()
app = FastAPI()

@app.get("/")
async def home():
    return FileResponse("index.html")


@app.websocket("/ws")
async def voice_call(websocket: WebSocket):
    await websocket.accept()

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        await websocket.send_json({"type": "error", "message": "Gemini API key missing."})
        await websocket.close()
        return

    client = genai.Client(
        api_key=key,
        http_options=types.HttpOptions(api_version="v1beta")
    )

    config = {
        "response_modalities": ["AUDIO"],
        "system_instruction": (
            "You are a friendly Urdu-English English teacher. "
            "Teach beginners using simple English and Urdu explanations. "
            "Correct grammar politely and practise conversations."
        )
    }

    try:
        async with client.aio.live.connect(
            model="gemini-3.8-live",
            config=config
        ) as session:

            await websocket.send_json({"type": "ready"})

            async def send_audio():
                while True:
                    data = await websocket.receive_bytes()
                    await session.send_realtime_input(
                        audio=types.Blob(
                            data=data,
                            mime_type="audio/pcm;rate=16000"
                        )
                    )

            async def receive_audio():
                while True:
                    async for response in session.receive():
                        content = response.server_content
                        if not content:
                            continue

                        if content.interrupted:
                            await websocket.send_json(
                                {"type": "interrupted"}
                            )

                        if content.model_turn:
                            for part in content.model_turn.parts:
                                if part.inline_data:
                                    audio = part.inline_data.data
                                    if isinstance(audio, bytes):
                                        await websocket.send_bytes(audio)

                    # Start receiving again after a completed turn.
                    await asyncio.sleep(0.01)

            tasks = [
                asyncio.create_task(send_audio()),
                asyncio.create_task(receive_audio())
            ]

            done, pending = await asyncio.wait(
                tasks,
                return_when=asyncio.FIRST_COMPLETED
            )

            for task in pending:
                task.cancel()

            await asyncio.gather(*pending, return_exceptions=True)

            for task in done:
                task.result()

    except WebSocketDisconnect:
        print("Browser disconnected.")

    except Exception as error:
        print("Gemini connection error:", repr(error))
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(error)
            })
        except Exception:
            pass
