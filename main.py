import os
import asyncio
from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.types import DocumentAttributeAudio

API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "hiresindo")

app = FastAPI(title="Nocturne Navidrome Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)
tracks_cache = []

async def refresh_tracks():
    global tracks_cache
    if not client.is_connected():
        await client.connect()
    entity = await client.get_entity(CHANNEL_ID)
    items = []
    async for msg in client.iter_messages(entity, limit=200):
        if msg.audio or (msg.document and msg.document.mime_type and msg.document.mime_type.startswith("audio/")):
            doc = msg.audio or msg.document
            title = f"Track {msg.id}"
            artist = "Unknown Artist"
            duration = 0
            for attr in doc.attributes:
                if isinstance(attr, DocumentAttributeAudio):
                    if attr.title:
                        title = attr.title
                    if attr.performer:
                        artist = attr.performer
                    if attr.duration:
                        duration = attr.duration
            if title == f"Track {msg.id}" and msg.file and msg.file.name:
                title = os.path.splitext(msg.file.name)[0]
            mime = doc.mime_type or "audio/flac"
            suffix = "flac" if "flac" in mime else "mp3"
            items.append({
                "id": str(msg.id),
                "parent": "1",
                "isDir": False,
                "title": title,
                "album": CHANNEL_ID,
                "artist": artist,
                "track": msg.id,
                "duration": duration,
                "size": doc.size,
                "contentType": mime,
                "suffix": suffix,
                "bitRate": 1411 if suffix == "flac" else 320,
                "isVideo": False,
                "type": "music",
            })
    tracks_cache = items
    return items

@app.on_event("startup")
async def startup_event():
    await client.connect()
    asyncio.create_task(refresh_tracks())

def subsonic_response(data: dict = None):
    payload = {
        "subsonic-response": {
            "status": "ok",
            "version": "1.16.1",
            "type": "navidrome",
            "serverVersion": "0.52.0",
            "openSubsonic": True
        }
    }
    if data:
        payload["subsonic-response"].update(data)
    return JSONResponse(content=payload)

@app.get("/")
async def root():
    return {"status": "online", "service": "Nocturne Navidrome Bridge", "tracks_loaded": len(tracks_cache)}

@app.api_route("/rest/ping", methods=["GET", "POST"])
@app.api_route("/rest/ping.view", methods=["GET", "POST"])
async def ping():
    return subsonic_response()

@app.api_route("/rest/getLicense", methods=["GET", "POST"])
@app.api_route("/rest/getLicense.view", methods=["GET", "POST"])
async def get_license():
    return subsonic_response({"license": {"valid": True}})

@app.api_route("/rest/getOpenSubsonicExtensions", methods=["GET", "POST"])
@app.api_route("/rest/getOpenSubsonicExtensions.view", methods=["GET", "POST"])
async def open_subsonic_ext():
    return subsonic_response({"openSubsonicExtensions": []})

@app.api_route("/rest/getMusicFolders", methods=["GET", "POST"])
@app.api_route("/rest/getMusicFolders.view", methods=["GET", "POST"])
async def get_music_folders():
    return subsonic_response({
        "musicFolders": {
            "musicFolder": [{"id": 1, "name": CHANNEL_ID}]
        }
    })

@app.api_route("/rest/getIndexes", methods=["GET", "POST"])
@app.api_route("/rest/getIndexes.view", methods=["GET", "POST"])
async def get_indexes():
    if not tracks_cache:
        await refresh_tracks()
    return subsonic_response({
        "indexes": {
            "lastModified": 1700000000000,
            "ignoredArticles": "The El La Los Las Le Les",
            "child": tracks_cache
        }
    })

@app.api_route("/rest/getAlbumList2", methods=["GET", "POST"])
@app.api_route("/rest/getAlbumList2.view", methods=["GET", "POST"])
async def get_album_list2():
    if not tracks_cache:
        await refresh_tracks()
    return subsonic_response({
        "albumList2": {
            "album": [{
                "id": "album-1",
                "name": CHANNEL_ID,
                "artist": "Telegram Channel",
                "songCount": len(tracks_cache),
                "duration": sum(t["duration"] for t in tracks_cache),
                "created": "2026-01-01T00:00:00Z"
            }]
        }
    })

@app.api_route("/rest/getAlbum", methods=["GET", "POST"])
@app.api_route("/rest/getAlbum.view", methods=["GET", "POST"])
async def get_album():
    if not tracks_cache:
        await refresh_tracks()
    return subsonic_response({
        "album": {
            "id": "album-1",
            "name": CHANNEL_ID,
            "artist": "Telegram Channel",
            "songCount": len(tracks_cache),
            "duration": sum(t["duration"] for t in tracks_cache),
            "created": "2026-01-01T00:00:00Z",
            "song": tracks_cache
        }
    })

@app.api_route("/rest/search3", methods=["GET", "POST"])
@app.api_route("/rest/search3.view", methods=["GET", "POST"])
async def search3(query: str = Query("")):
    if not tracks_cache:
        await refresh_tracks()
    q = query.strip().strip('"').lower()
    if not q:
        matched = tracks_cache
    else:
        matched = [
            t for t in tracks_cache
            if q in t["title"].lower() or q in t["artist"].lower()
        ]
    return subsonic_response({
        "searchResult3": {
            "song": matched
        }
    })

@app.api_route("/rest/getRandomSongs", methods=["GET", "POST"])
@app.api_route("/rest/getRandomSongs.view", methods=["GET", "POST"])
async def get_random_songs(size: int = Query(50)):
    if not tracks_cache:
        await refresh_tracks()
    return subsonic_response({
        "randomSongs": {
            "song": tracks_cache[:size]
        }
    })

@app.api_route("/rest/scrobble", methods=["GET", "POST"])
@app.api_route("/rest/scrobble.view", methods=["GET", "POST"])
async def scrobble():
    return subsonic_response()

@app.api_route("/rest/stream", methods=["GET", "POST"])
@app.api_route("/rest/stream.view", methods=["GET", "POST"])
@app.api_route("/rest/download", methods=["GET", "POST"])
@app.api_route("/rest/download.view", methods=["GET", "POST"])
async def stream_audio(request: Request, id: str = Query(...)):
    if not client.is_connected():
        await client.connect()
    msg_id = int(id)
    entity = await client.get_entity(CHANNEL_ID)
    msg = await client.get_messages(entity, ids=msg_id)
    if not msg or not (msg.audio or msg.document):
        raise HTTPException(status_code=404, detail="Audio not found")

    doc = msg.audio or msg.document
    file_size = doc.size
    mime_type = doc.mime_type or "audio/flac"

    range_header = request.headers.get("range")
    start = 0
    end = file_size - 1
    status_code = 200

    if range_header and range_header.startswith("bytes="):
        parts = range_header.replace("bytes=", "").split("-")
        if parts[0]:
            start = int(parts[0])
        if len(parts) > 1 and parts[1]:
            end = int(parts[1])
        status_code = 206

    content_length = end - start + 1

    async def file_iterator():
        bytes_sent = 0
        async for chunk in client.iter_download(doc, offset=start, request_size=524288):
            if bytes_sent + len(chunk) > content_length:
                yield chunk[: content_length - bytes_sent]
                break
            yield chunk
            bytes_sent += len(chunk)

    headers = {
        "Content-Type": mime_type,
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"

    return StreamingResponse(file_iterator(), status_code=status_code, headers=headers)
