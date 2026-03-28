#!/usr/bin/env python3

# =========================================================
#  TRANSFERIDOR DE CANCIONES DE JSON → SPOTIFY
#  TODO EN UN SOLO ARCHIVO - SIN .env - SOLO CONSOLA
# =========================================================

import json
import time
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth
from difflib import SequenceMatcher

# =========================================================
# CONFIGURA AQUÍ TU CLIENT ID Y CLIENT SECRET NUEVOS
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
# CARGAR CANCIONES DESDE JSON
# =========================================================
try:
    with open("musica.json", "r", encoding="utf-8") as f:
        songs = json.load(f)
except Exception as e:
    print(f"❌ Error cargando musica.json: {e}")
    exit(1)

print(f"✔ Cargadas {len(songs)} canciones desde musica.json")

# =========================================================
# FUNCIONES AUXILIARES
# =========================================================
def similar(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def search_spotify_track(title, artists=None):
    """Devuelve la URI de la mejor coincidencia en Spotify."""
    if artists:
        artist_query = " ".join(artists)
        q = f"track:{title} artist:{artist_query}"
    else:
        q = f"track:{title}"

    results = sp.search(q, limit=5, type="track")
    items = results.get("tracks", {}).get("items", [])

    best = None
    best_score = 0
    for it in items:
        name = it["name"]
        artists_str = ", ".join([a["name"] for a in it["artists"]])
        score = max(similar(title, name), similar(artist_query if artists else "", artists_str))
        if score > best_score:
            best_score = score
            best = it

    if best and best_score > 0.40:
        return best["uri"]

    return None

# =========================================================
# CREAR PLAYLIST NUEVA
# =========================================================
playlist_name = "YT Likes"
playlist_description = "Canciones que me gustan en YouTube Music"
new_sp_pl = sp.user_playlist_create(
    user=USER_ID,
    name=playlist_name,
    public=True,
    description=playlist_description
)
sp_id = new_sp_pl["id"]
print(f"✔ Playlist creada en Spotify: {playlist_name} (ID={sp_id})")

# =========================================================
# AÑADIR CANCIONES A LA PLAYLIST
# =========================================================
batch = []
not_found = []
total_added = 0

for song in songs:
    title = song.get("title")
    artists = song.get("artists")
    uri = search_spotify_track(title, artists)
    if uri:
        batch.append(uri)
    else:
        not_found.append({"title": title, "artists": artists})

    if len(batch) >= 80:
        sp.playlist_add_items(sp_id, batch)
        total_added += len(batch)
        print(f"   Añadidas {total_added} canciones...")
        batch = []
        time.sleep(0.2)

# Añadir el resto que quede
if batch:
    sp.playlist_add_items(sp_id, batch)
    total_added += len(batch)

# =========================================================
# RESULTADOS FINALES
# =========================================================
print(f"\n✔ Transferencia completa: {total_added} canciones añadidas.")
print(f"❗ No encontradas: {len(not_found)}")

if not_found:
    print("Canciones no encontradas:")
    for nf in not_found:
        title = nf["title"]
        artists = ", ".join(nf["artists"]) if nf["artists"] else "Desconocido"
        print(f" - {title} — {artists}")

# Guardar las no encontradas en un archivo
with open("no_encontradas.json", "w", encoding="utf-8") as f:
    json.dump(not_found, f, ensure_ascii=False, indent=2)

print("\n✔ Lista de canciones no encontradas guardada en no_encontradas.json")
