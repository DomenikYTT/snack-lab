# Läuft bei GitHub: erzeugt die Dateien in web/
import json, shutil, pathlib, server
out = pathlib.Path("web"); shutil.rmtree(out, ignore_errors=True); out.mkdir()
v = server.versions()
cobs = v["cobblemon"][:3]
atms, done = {}, 0
for c in cobs:
    match = [a for a in v["atm"] if set(a["mc"]) & set(c["mc"])][:2]
    for a in [None] + match:
        name = f"pack-{c['id']}-{a['id'] if a else 'off'}.json"
        try:
            server.pack(c["id"], a["id"] if a else "")
        except Exception as e:
            print("Fehler:", c["name"], a and a["name"], e); continue
        shutil.copy(server.CACHE / name, out / name); done += 1
        if a: atms[a["id"]] = a
if not done: raise SystemExit("Keine Daten erzeugt")
strip = lambda x: {k: x[k] for k in ("id", "name", "mc")}
ok = [c for c in cobs if (out / f"pack-{c['id']}-off.json").exists()]
(out / "versions.json").write_text(json.dumps({"updated": v["updated"], "cobblemon": [strip(c) for c in ok], "atm": [strip(a) for a in atms.values()]}))

# Item-Icons aus der neuesten Cobblemon-Datei
import io, zipfile
z = zipfile.ZipFile(io.BytesIO(server.get(ok[0]["url"])))
(out / "icons").mkdir()
for n in z.namelist():
    if n.startswith("assets/cobblemon/textures/item/") and n.endswith(".png"):
        (out / "icons" / n.split("/")[-1]).write_bytes(z.read(n))