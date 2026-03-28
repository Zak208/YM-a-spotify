#!/usr/bin/env python3

# python transfer.py "https://music.youtube.com/playlist?list="


# =========================================================
#  TRANSFERIDOR DE PLAYLISTS YOUTUBE MUSIC → SPOTIFY
#  TODO EN UN SOLO ARCHIVO - SIN .env - SOLO CONSOLA
# =========================================================

import sys
import time
import re
from urllib.parse import urlparse, parse_qs
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from ytmusicapi import YTMusic
from difflib import SequenceMatcher

# =========================================================
# CONFIGURA AQUÍ TU CLIENT ID Y CLIENT SECRET NUEVOS
# (LOS QUE REGENERES AHORA MISMO EN SPOTIFY DEVELOPER)
# =========================================================
SPOTIPY_CLIENT_ID = ""
SPOTIPY_CLIENT_SECRET = ""
SPOTIPY_REDIRECT_URI = "http://127.0.0.1:8888/callback"

SPOTIFY_SCOPE = "playlist-modify-public playlist-modify-private user-read-private"

# =========================================================
# AUTENTICACIÓN SPOTIFY
# =========================================================

sp = Spotify(auth_manager=SpotifyOAuth(
    client_id=SPOTIPY_CLIENT_ID,
    client_secret=SPOTIPY_CLIENT_SECRET,
    redirect_uri=SPOTIPY_REDIRECT_URI,
    scope=SPOTIFY_SCOPE
))

me = sp.current_user()
USER_ID = me["id"]
print(f"✔ Conectado con Spotify como: {me['display_name']} ({USER_ID})")

# =========================================================
# INICIALIZAR YTMUSIC (sin login para playlists públicas)
# =========================================================

yt = YTMusic()

# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def extract_playlist_id(url):
    """Extrae list=XXXX de URLs de YouTube Music."""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "list" in qs:
        return qs["list"][0]
    m = re.search(r"list=([A-Za-z0-9_\-]+)", url)
    if m:
        return m.group(1)
    raise ValueError("No pude extraer el ID de la playlist.")

def similar(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def search_spotify_track(title, artist=None):
    """Devuelve la URI de la mejor coincidencia en Spotify."""
    if artist:
        q = f"track:{title} artist:{artist}"
    else:
        q = f"track:{title}"

    results = sp.search(q, limit=5, type="track")
    items = results.get("tracks", {}).get("items", [])

    best = None
    best_score = 0
    for it in items:
        name = it["name"]
        artists = ", ".join([a["name"] for a in it["artists"]])
        score = max(similar(title, name), similar(artist or "", artists))
        if score > best_score:
            best_score = score
            best = it

    if best and best_score > 0.40:  # umbral aceptable
        return best["uri"]

    return None

# =========================================================
# TRANSFERENCIA PLAYLIST
# =========================================================

def transfer_playlist(url):
    pid = extract_playlist_id(url)
    print(f"\n🎵 Procesando playlist YT: {url} (ID={pid})")

    pl = yt.get_playlist(pid)
    title = pl.get("title", "YT Playlist")
    desc = pl.get("description") or ""  # <-- Corregido: si es None usa ""

    print(f"   → Título: {title}")
    print(f"   → Canciones detectadas: {len(pl['tracks'])}")

    if not pl.get("tracks"):
        print("❌ No se encontraron canciones en esta playlist. Asegúrate de que sea pública.")
        return

    # Crear playlist en Spotify
    new_sp_pl = sp.user_playlist_create(
        user=USER_ID,
        name=title,
        public=True,
        description=desc[:300]
    )
    sp_id = new_sp_pl["id"]
    print(f"✔ Creada en Spotify: {title} (ID={sp_id})")

    batch = []
    not_found = []
    total = 0

    for t in pl["tracks"]:
        name = t.get("title") or t.get("videoTitle")
        artists = t.get("artists", [])
        artist = artists[0]["name"] if artists else None

        uri = search_spotify_track(name, artist)
        if uri:
            batch.append(uri)
        else:
            not_found.append((name, artist))

        if len(batch) >= 80:
            sp.playlist_add_items(sp_id, batch)
            total += len(batch)
            print(f"   Añadidas {total} canciones...")
            batch = []
            time.sleep(0.2)

    if batch:
        sp.playlist_add_items(sp_id, batch)
        total += len(batch)

    print(f"✔ Transferencia completa: {total} canciones añadidas.")
    print(f"❗ No encontradas: {len(not_found)}")
    if not_found:
        print("Ejemplos de canciones no encontradas (hasta 100):")
        for n, a in not_found[:100]:
            print(f" - {n} — {a}")

    return sp_id

# =========================================================
# MAIN
# =========================================================

if len(sys.argv) < 2:
    print("Uso: python transfer.py URL_PLAYLIST_YOUTUBE_MUSIC")
    sys.exit(1)

for url in sys.argv[1:]:
    transfer_playlist(url)

print("\n✔ Finalizado.")
