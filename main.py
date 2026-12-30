import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from pyrogram import Client

API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION_STRING = os.environ.get("SESSION_STRING")
CHANNEL_ID = os.environ.get("CHANNEL_ID")

tg = Client(
    "music_bridge",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await tg.start()
    yield
    await tg.stop()

app = FastAPI(lifespan=lifespan)

def get_target():
    return int(CHANNEL_ID) if CHANNEL_ID.lstrip("-").isdigit() else CHANNEL_ID

@app.get("/")
async def root():
    return {"status": "online", "service": "Nocturne Music Bridge"}

@app.get("/tracks")
async def get_tracks(limit: int = 50):
    tracks = []
    async for msg in tg.get_chat_history(get_target(), limit=limit):
        if msg.audio:
            tracks.append({
                "id": msg.id,
                "title": msg.audio.title or msg.audio.file_name or "Unknown Title",
                "artist": msg.audio.performer or "Unknown Artist",
                "duration": msg.audio.duration,
                "mime_type": msg.audio.mime_type,
                "file_size": msg.audio.file_size
            })
    return {"tracks": tracks}

@app.get("/stream/{message_id}")
async def stream_audio(message_id: int, request: Request):
    msg = await tg.get_messages(get_target(), message_id)
    if not msg or not msg.audio:
        raise HTTPException(status_code=404, detail="Audio tidak ditemukan")

    file_size = msg.audio.file_size
    mime_type = msg.audio.mime_type or "audio/flac"
    range_header = request.headers.get("range")

    start = 0
    end = file_size - 1
    status_code = 200

    if range_header:
        status_code = 206
        byte_range = range_header.replace("bytes=", "").split("-")
        start = int(byte_range[0]) if byte_range[0] else 0
        end = int(byte_range[1]) if len(byte_range) > 1 and byte_range[1] else file_size - 1

    content_length = end - start + 1
    chunk_size = 1024 * 1024
    offset = start // chunk_size
    skip_bytes = start % chunk_size

    async def file_streamer():
        nonlocal skip_bytes
        bytes_sent = 0
        async for chunk in tg.stream_media(msg, offset=offset):
            if skip_bytes > 0:
                chunk = chunk[skip_bytes:]
                skip_bytes = 0
            if bytes_sent + len(chunk) > content_length:
                chunk = chunk[:content_length - bytes_sent]
            yield chunk
            bytes_sent += len(chunk)
            if bytes_sent >= content_length:
                break

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Content-Type": mime_type,
    }
    return StreamingResponse(file_streamer(), status_code=status_code, headers=headers)
