import os
import mimetypes
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from pyrogram import Client

API_ID = int(os.environ.get("API_ID", "33088177"))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "HIRESINDO")

app = FastAPI()
tg = Client(
    "nocturne_bridge",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True
)

@app.on_event("startup")
async def startup_event():
    await tg.start()

@app.on_event("shutdown")
async def shutdown_event():
    await tg.stop()

def subsonic_response(data: dict):
    base = {"status": "ok", "version": "1.16.1", "type": "nocturne-bridge", "serverVersion": "1.0.0"}
    base.update(data)
    return JSONResponse({"subsonic-response": base})

async def fetch_telegram_tracks(limit: int = 50, query: str = ""):
    tracks = []
    if query:
        iterator = tg.search_messages(CHANNEL_ID, query=query, limit=limit)
    else:
        iterator = tg.get_chat_history(CHANNEL_ID, limit=limit)

    async for message in iterator:
        media = message.audio or message.document
        if media and (message.audio or (media.mime_type and "audio" in media.mime_type)):
            title = getattr(media, "title", None) or getattr(media, "file_name", None) or f"Track {message.id}"
            artist = getattr(media, "performer", None) or "HIRESINDO"
            duration = getattr(media, "duration", 0) or 0
            mime = getattr(media, "mime_type", None) or "audio/flac"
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
    msg = await tg.get_messages(CHANNEL_ID, message_ids=int(id))
    if not msg or not (msg.audio or msg.document):
        raise HTTPException(status_code=404, detail="Audio not found")
    
    media = msg.audio or msg.document
    mime = getattr(media, "mime_type", None) or "audio/flac"

    async def file_generator():
        async for chunk in tg.stream_media(msg):
            yield chunk

    return StreamingResponse(file_generator(), media_type=mime)
