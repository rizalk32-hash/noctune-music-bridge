import os
import mimetypes
from fastapi import FastAPI, Query, Request, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.types import DocumentAttributeAudio

API_ID = int(os.environ.get("API_ID", "33088177"))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "HIRESINDO")

app = FastAPI()
client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

@app.on_event("startup")
async def startup_event():
    await client.connect()

@app.on_event("shutdown")
async def shutdown_event():
    await client.disconnect()

def subsonic_response(data: dict):
    base = {"status": "ok", "version": "1.16.1", "type": "nocturne-bridge", "serverVersion": "1.0.0"}
    base.update(data)
    return JSONResponse({"subsonic-response": base})

async def fetch_telegram_tracks(limit: int = 50, query: str = ""):
    tracks = []
    async for message in client.iter_messages(CHANNEL_ID, limit=limit, search=query if query else None):
        if message.audio or (message.document and message.document.mime_type and "audio" in message.document.mime_type):
            title = f"Track {message.id}"
            artist = "HIRESINDO"
            duration = 0
            if message.document:
                for attr in message.document.attributes:
                    if isinstance(attr, DocumentAttributeAudio):
                        title = attr.title or title
                        artist = attr.performer or artist
                        duration = attr.duration or 0
            mime = message.document.mime_type if message.document else "audio/flac"
            ext = mimetypes.guess_extension(mime) or ".flac"
            tracks.append({
                "id": str(message.id),
                "parent": "1",
                "isDir": False,
                "title": title,
                "album": "Telegram Channel",
                "artist": artist,
                "duration": duration,
                "suffix": ext.lstrip("."),
                "contentType": mime,
                "isVideo": False,
                "type": "music"
            })
    return tracks

@app.get("/rest/ping")
@app.get("/rest/ping.view")
async def ping():
    return subsonic_response({})

@app.get("/rest/getLicense")
@app.get("/rest/getLicense.view")
async def get_license():
    return subsonic_response({"license": {"valid": True}})

@app.get("/rest/getAlbumList2")
@app.get("/rest/getAlbumList2.view")
async def get_album_list2():
    return subsonic_response({
        "albumList2": {
            "album": [{
                "id": "1",
                "name": "HIRESINDO Telegram",
                "artist": "Telegram",
                "songCount": 50,
                "duration": 3600
            }]
        }
    })

@app.get("/rest/getAlbum")
@app.get("/rest/getAlbum.view")
async def get_album():
    songs = await fetch_telegram_tracks(limit=50)
    return subsonic_response({
        "album": {
            "id": "1",
            "name": "HIRESINDO Telegram",
            "artist": "Telegram",
            "songCount": len(songs),
            "song": songs
        }
    })

@app.get("/rest/search3")
@app.get("/rest/search3.view")
async def search3(query: str = Query("")):
    clean_query = query.strip('"')
    songs = await fetch_telegram_tracks(limit=50, query=clean_query)
    return subsonic_response({
        "searchResult3": {
            "song": songs
        }
    })

@app.get("/rest/stream")
@app.get("/rest/stream.view")
async def stream(id: str = Query(...)):
    msg = await client.get_messages(CHANNEL_ID, ids=int(id))
    if not msg or not msg.media:
        raise HTTPException(status_code=404, detail="Audio not found")
    
    mime = msg.document.mime_type if msg.document else "audio/flac"

    async def file_generator():
        async for chunk in client.iter_download(msg.media, chunk_size=512 * 1024):
            yield chunk

    return StreamingResponse(file_generator(), media_type=mime)
