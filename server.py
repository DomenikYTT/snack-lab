#!/usr/bin/env python3
"""Start: python server.py  ->  http://localhost:8000  (nur Standardbibliothek)"""
import io, json, re, time, zipfile, pathlib, urllib.request, urllib.parse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = pathlib.Path(__file__).parent
CACHE = ROOT / "data" / "cache"; CACHE.mkdir(parents=True, exist_ok=True)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cobblemon-snack-lab/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r: return r.read()

def versions():
    f = CACHE / "versions.json"
    if f.exists() and time.time() - f.stat().st_mtime < 86400: return json.loads(f.read_text())
    try:
        out = {"updated": time.strftime("%d.%m.%Y %H:%M")}
        for key, slug in (("cobblemon", "cobblemon"), ("atm", "all-the-mons")):
            out[key] = [{"id": v["id"], "name": v["version_number"], "mc": v["game_versions"],
                         "url": next((x for x in v["files"] if x["primary"]), v["files"][0])["url"]}
                        for v in json.loads(get(f"https://api.modrinth.com/v2/project/{slug}/version"))
                        if key == "atm" or "fabric" in v["loaders"]]
        f.write_text(json.dumps(out)); return out
    except Exception:
        if f.exists(): return {**json.loads(f.read_text()), "stale": True}
        raise

def norm(s): return re.sub(r"[^a-z0-9]", "", str(s).lower())

def read_pack(blob, origin, species, spawns):
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = sorted(z.namelist(), key=lambda n: "species_additions" in n)
    for n in names:
        m = re.match(r"data/[^/]+/(species|species_additions|spawn_pool_world)/.*\.json$", n)
        if not m: continue
        try: d = json.loads(z.read(n).decode("utf-8-sig"))
        except ValueError: print("Übersprungen (ungültiges JSON):", n); continue
        if m[1] == "spawn_pool_world":
            for s in d.get("spawns", []):
                if s.get("pokemon") and s.get("weight") is not None:
                    spawns[s.get("id") or f"{n}:{len(spawns)}"] = {
                        "p": norm(s["pokemon"].split()[0].split(":")[-1]), "form": " ".join(s["pokemon"].split()[1:]),
                        "w": s["weight"], "bucket": s.get("bucket", "?"),
                        "biomes": s.get("condition", {}).get("biomes", [])}
            continue
        key = norm(d.get("target", "").split(":")[-1] if m[1] == "species_additions" else pathlib.Path(n).stem)
        if m[1] == "species_additions" and key not in species: continue
        old = species.get(key, {})
        new = {**old, **d}
        if new.get("implemented") and not old.get("implemented"): new["origin"] = origin
        species[key] = new

def pack(cob_id, atm_id):
    v = versions()
    cob = next(x for x in v["cobblemon"] if x["id"] == cob_id)
    atm = next((x for x in v["atm"] if x["id"] == atm_id), None)
    f = CACHE / f"pack-{cob_id}-{atm['id'] if atm else 'off'}.json"
    if f.exists(): return json.loads(f.read_text())
    species, spawns = {}, {}
    read_pack(get(cob["url"]), "Cobblemon", species, spawns)
    if atm: read_pack(get(atm["url"]), "All The Mons", species, spawns)
    out = {"cobblemon": cob["name"], "atm": atm["name"] if atm else None, "spawns": list(spawns.values()),
           "pokemon": sorted(({"key": k, "name": s.get("name", k), "dex": s.get("nationalPokedexNumber"),
               "types": [t for t in (s.get("primaryType"), s.get("secondaryType")) if t],
               "eggs": [norm(e) for e in s.get("eggGroups", [])],
               "evs": [norm(a) for a, n in s.get("evYield", {}).items() if n],
               "preevo": s.get("preEvolution"), "origin": s.get("origin", "Cobblemon")}
               for k, s in species.items() if s.get("implemented")), key=lambda p: (p["dex"] or 9999, p["name"]))}
    if not out["pokemon"]: raise ValueError("Keine Pokémon in der Datei gefunden")
    f.write_text(json.dumps(out)); return out

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if not u.path.startswith("/api/"): return super().do_GET()
        try:
            data = versions() if u.path == "/api/versions" else pack(q["cobblemon"], q.get("atm", ""))
            code = 200
        except Exception as e: data, code = {"error": str(e)}, 502
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps(data).encode())

if __name__ == "__main__":
    print("http://localhost:8000"); ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
