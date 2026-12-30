import os
import asyncio
from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pyrogram import Client

API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
RAW_CHANNELS = os.environ.get("CHANNEL_ID", "hiresindo")

def parse_channel(ch: str):
    ch = ch.strip().lstrip("@")
    if ch.lstrip("-").isdigit():
        return int(ch)
    return ch

CHANNELS = [parse_channel(c) for c in RAW_CHANNELS.split(",") if c.strip()]

app = FastAPI(title="Nocturne Multi-Channel Navidrome Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

tg = Client(
    "nocturne_session",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
    no_updates=True
)

tracks_cache = []

async def refresh_tracks():
    global tracks_cache
    if not tg.is_connected:
        await tg.start()
    items = []
    for ch in CHANNELS:
        ch_str = str(ch)
        try:
            async for msg in tg.get_chat_history(ch, limit=100):
                audio = msg.audio or (
                    msg.document if (msg.document and msg.document.mime_type and msg.document.mime_type.startswith("audio/")) else None
                )
                if audio:
                    title = getattr(audio, "title", None) or (
                        os.path.splitext(audio.file_name)[0] if getattr(audio, "file_name", None) else f"Track {msg.id}"
                    )
                    artist = getattr(audio, "performer", None) or "Unknown Artist"
                    duration = getattr(audio, "duration", 0) or 0
                    mime = getattr(audio, "mime_type", None) or "audio/flac"
                    suffix = "flac" if "flac" in mime else "mp3"
                    items.append({
                        "id": f"{ch_str}:{msg.id}",
                        "parent": ch_str,
                        "isDir": False,
                        "title": title,
                        "album": ch_str,
                        "artist": artist,
                        "track": msg.id,
                        "duration": duration,
                        "size": getattr(audio, "file_size", 0) or 0,
                        "contentType": mime,
                        "suffix": suffix,
                        "bitRate": 1411 if suffix == "flac" else 320,
                        "isVideo": False,
                        "type": "music",
                    })
        except Exception as e:
            print(f"Gagal membaca channel {ch_str}: {e}")
    tracks_cache = items
    return items

@app.on_event("startup")
async def startup_event():
    try:
        await tg.start()
        asyncio.create_task(refresh_tracks())
    except Exception as e:
        print(f"Startup Telegram warning: {e}")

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
    return {
        "status": "online",
        "service": "Nocturne Multi-Channel Navidrome Bridge",
        "channels": [str(c) for c in CHANNELS],
        "tracks_loaded": len(tracks_cache)
    }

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
    folders = [{"id": idx + 1, "name": str(ch)} for idx, ch in enumerate(CHANNELS)]
    return subsonic_response({"musicFolders": {"musicFolder": folders}})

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
    albums = []
    for ch in CHANNELS:
        ch_str = str(ch)
        ch_songs = [t for t in tracks_cache if t["album"] == ch_str]
        albums.append({
            "id": f"album-{ch_str}",
            "name": ch_str,
            "artist": "Telegram Channel",
            "songCount": len(ch_songs),
            "duration": sum(t["duration"] for t in ch_songs),
            "created": "2026-01-01T00:00:00Z"
        })
    return subsonic_response({"albumList2": {"album": albums}})

@app.api_route("/rest/getAlbum", methods=["GET", "POST"])
@app.api_route("/rest/getAlbum.view", methods=["GET", "POST"])
async def get_album(id: str = Query("")):
    if not tracks_cache:
        await refresh_tracks()
    ch_str = id.replace("album-", "")
    ch_songs = [t for t in tracks_cache if t["album"] == ch_str] if ch_str else tracks_cache
    return subsonic_response({
        "album": {
            "id": f"album-{ch_str}",
            "name": ch_str or "All Channels",
            "artist": "Telegram Channel",
            "songCount": len(ch_songs),
            "duration": sum(t["duration"] for t in ch_songs),
            "created": "2026-01-01T00:00:00Z",
            "song": ch_songs
        }
    })

@app.api_route("/rest/search3", methods=["GET", "POST"])
@app.api_route("/rest/search3.view", methods=["GET", "POST"])
async def search3(query: str = Query("")):
    if not tracks_cache:
        await refresh_tracks()
    q = query.strip().strip('"').lower()
    matched = tracks_cache if not q else [
        t for t in tracks_cache
        if q in t["title"].lower() or q in t["artist"].lower() or q in t["album"].lower()
    ]
    return subsonic_response({"searchResult3": {"song": matched}})

@app.api_route("/rest/getRandomSongs", methods=["GET", "POST"])
@app.api_route("/rest/getRandomSongs.view", methods=["GET", "POST"])
async def get_random_songs(size: int = Query(50)):
    if not tracks_cache:
        await refresh_tracks()
    return subsonic_response({"randomSongs": {"song": tracks_cache[:size]}})

@app.api_route("/rest/scrobble", methods=["GET", "POST"])
@app.api_route("/rest/scrobble.view", methods=["GET", "POST"])
async def scrobble():
    return subsonic_response()

@app.api_route("/rest/stream", methods=["GET", "POST"])
@app.api_route("/rest/stream.view", methods=["GET", "POST"])
@app.api_route("/rest/download", methods=["GET", "POST"])
@app.api_route("/rest/download.view", methods=["GET", "POST"])
async def stream_audio(request: Request, id: str = Query(...)):
    if not tg.is_connected:
        await tg.start()
    if ":" in id:
        raw_ch, raw_msg_id = id.split(":", 1)
        target_ch = parse_channel(raw_ch)
        msg_id = int(raw_msg_id)
    else:
        target_ch = CHANNELS[0]
        msg_id = int(id)

    msg = await tg.get_messages(target_ch, msg_id)
    audio = msg.audio or (
        msg.document if (msg.document and msg.document.mime_type and msg.document.mime_type.startswith("audio/")) else None
    )
    if not audio:
        raise HTTPException(status_code=404, detail="Audio not found")

    file_size = audio.file_size
    mime_type = audio.mime_type or "audio/flac"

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
    chunk_size = 1024 * 1024
    start_chunk = start // chunk_size
    skip_bytes = start % chunk_size

    async def file_iterator():
        nonlocal skip_bytes
        bytes_sent = 0
        async for chunk in tg.stream_media(msg, offset=start_chunk):
            if skip_bytes > 0:
                chunk = chunk[skip_bytes:]
                skip_bytes = 0
            if not chunk:
                continue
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
