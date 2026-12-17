#!/usr/bin/env python3
"""Generate a version-bound cosmetic startup resource for the principal profile."""
import copy
import hashlib
import json
import pathlib
import sys
import zipfile
import UnityPy

APK_ENTRY = "assets/bin/Data/data.unity3d"
apk, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
with zipfile.ZipFile(apk) as z:
    original = z.read(APK_ENTRY)
env = UnityPy.load(original)
settings = [o for o in env.objects if o.type.name == "PlayerSettings"]
if len(settings) != 1:
    raise RuntimeError("Expected exactly one PlayerSettings object.")
obj = settings[0]
tree = obj.read_typetree()
before = copy.deepcopy(tree)
logos = tree.get("m_SplashScreenLogos")
if not isinstance(logos, list) or len(logos) != 1:
    raise RuntimeError("Unexpected logo configuration; inspect this base first.")
ref = logos[0]["logo"]
if ref.get("m_PathID") != 4768 or ref.get("m_FileID") != 1:
    raise RuntimeError("Logo reference changed from inspected base.")
candidates = [o for o in env.objects if o.path_id == ref["m_PathID"] and o.type.name in ("Sprite", "Texture2D")]
names = []
for candidate in candidates:
    try:
        name = candidate.peek_name() or candidate.read_typetree().get("m_Name", "")
        names.append(str(name))
    except Exception:
        pass
print("Referenced logo candidates:", names, flush=True)
if not any("scopely" in n.casefold() or "companylogo" in n.casefold().replace(" ", "").replace("_", "") for n in names):
    raise RuntimeError("Logo name not confirmed; refusing to remove another startup mark.")
def object_index(environment):
    return {(o.assets_file.name, o.path_id, o.type.name): hashlib.sha256(o.get_raw_data()).hexdigest()
            for o in environment.objects if o.type.name != "PlayerSettings"}
unchanged = object_index(env)
tree["m_SplashScreenBackgroundColor"] = {"r": 50/255, "g": 136/255, "b": 220/255, "a": 1.0}
tree["m_SplashScreenLogos"] = []
# Keep Unity splash and engine licensing settings unchanged.
obj.save_typetree(tree)
patched = env.file.save(packer="original")
verify_env = UnityPy.load(patched)
verified = [o for o in verify_env.objects if o.type.name == "PlayerSettings"]
if len(verified) != 1:
    raise RuntimeError("Reopened bundle has invalid PlayerSettings count.")
after = verified[0].read_typetree()
if after.get("m_SplashScreenLogos") != []:
    raise RuntimeError("Logo edit did not survive serialization.")
color = after["m_SplashScreenBackgroundColor"]
for key, target in tree["m_SplashScreenBackgroundColor"].items():
    if abs(color[key] - target) > 1e-6:
        raise RuntimeError("Color verification failed.")
for key, value in before.items():
    if key not in {"m_SplashScreenLogos", "m_SplashScreenBackgroundColor"} and after.get(key) != value:
        raise RuntimeError("Unexpected PlayerSettings change: " + key)
if object_index(verify_env) != unchanged:
    raise RuntimeError("Unrelated Unity objects changed; no overlay will be exported.")
resource = out / "alteracoes-apk" / APK_ENTRY
resource.parent.mkdir(parents=True, exist_ok=True)
resource.write_bytes(patched)
context = out / "contexto"
context.mkdir(exist_ok=True)
(context / "projeto.json").write_text(json.dumps({"gameVersion": "0.56", "profile": "principal", "kind": "startup-cosmetic"}, indent=2))
meta = {"schema": 1, "entry": APK_ENTRY,
        "sourceSha256": hashlib.sha256(original).hexdigest(),
        "outputSha256": hashlib.sha256(patched).hexdigest(),
        "background": "#3288DC", "removedLogoNames": names}
(context / "splash-patch.json").write_text(json.dumps(meta, indent=2))
print(json.dumps(meta, indent=2))
print("Verified unrelated objects:", len(unchanged))
