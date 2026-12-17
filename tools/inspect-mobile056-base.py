#!/usr/bin/env python3
"""Read-only inventory of a supplied, authorized Unity APK. No binary changes."""
import hashlib
import json
import pathlib
import re
import sys
import zipfile

apk = pathlib.Path(sys.argv[1])
report = pathlib.Path(sys.argv[2])
report.mkdir(parents=True, exist_ok=True)
sha = hashlib.sha256()
with apk.open("rb") as stream:
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        sha.update(block)
result = {"apk": apk.name, "sha256": sha.hexdigest(), "size": apk.stat().st_size,
          "unity_candidates": [], "player_settings": [], "parse_notes": []}
with zipfile.ZipFile(apk) as z:
    for entry in z.infolist():
        name = entry.filename
        if not entry.is_dir() and re.search(
            r"(globalgamemanagers|unity_builtin_extra|data\.unity3d|boot\.config|splash|company.?logo|scopely)",
            name, re.I
        ):
            result["unity_candidates"].append({"path": name, "size": entry.file_size})
    try:
        import UnityPy
    except ImportError:
        UnityPy = None
        result["parse_notes"].append("UnityPy unavailable; archive inventory only.")
    if UnityPy:
        for entry in result["unity_candidates"]:
            name = entry["path"]
            if not re.search(r"(globalgamemanagers|data\.unity3d)$", name, re.I):
                continue
            if entry["size"] > 200 * 1024 * 1024:
                result["parse_notes"].append(f"{name}: exceeds diagnostic size limit")
                continue
            try:
                env = UnityPy.load(z.read(name))
                for obj in env.objects:
                    if obj.type.name != "PlayerSettings":
                        continue
                    try:
                        data = obj.read_typetree()
                        fields = {k: v for k, v in data.items()
                                  if re.search(r"splash|company.?logo", k, re.I)}
                        result["player_settings"].append({
                            "file": name, "path_id": obj.path_id, "fields": fields})
                    except Exception as exc:
                        result["parse_notes"].append(f"{name}: PlayerSettings {type(exc).__name__}")
            except Exception as exc:
                result["parse_notes"].append(f"{name}: {type(exc).__name__}")
with (report / "unity-startup.json").open("w", encoding="utf-8") as stream:
    json.dump(result, stream, indent=2, ensure_ascii=False, default=str)
print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
