#!/usr/bin/env bash
# Publish R212 into the PRIVATE repository actually read by ReStumbledBuilder.
# The public APK feed, signed manifests and releases are left untouched.
set -euo pipefail
zip="${1:-/sdcard/Download/OldGuys_056_R212_Mobile.zip}"
repo="https://github.com/asdfadsfasdfaf/old-guys-0.56.git"
test -f "$zip" || { echo "ZIP nao encontrado: $zip" >&2; exit 1; }
gh auth status
gh auth setup-git
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git clone --depth 1 --filter=blob:none --sparse --branch main "$repo" "$work/repo"
cd "$work/repo"
git sparse-checkout set Mobile056Project
python3 - "$zip" <<'PY'
import hashlib, json, pathlib, sys, zipfile
archive = pathlib.Path(sys.argv[1])
expected = "dea567f8e0116606dd78611a79f2f5b24981814e860029834d3578d13b13401e"
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise SystemExit("SHA-256 incorreto: use o ZIP R212 original.")
root = pathlib.Path("Mobile056Project")
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:
        raise SystemExit("ZIP corrompido.")
    main = z.read("codigo/Main.cpp")
    blob = hashlib.sha1(b"blob " + str(len(main)).encode() + b"\0" + main).hexdigest()
    if blob != "715a021db6ff62638b24fd3dc413f3dfb95249fe" or b"OLDGUYS_REV212" not in main:
        raise SystemExit("Main.cpp nao corresponde a R212.")
    count = 0
    for info in z.infolist():
        if info.is_dir() or not info.filename.startswith("codigo/"):
            continue
        rel = pathlib.PurePosixPath(info.filename)
        if rel.is_absolute() or ".." in rel.parts:
            raise SystemExit("Caminho invalido no ZIP.")
        target = root.joinpath(*rel.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(info))
        count += 1
    meta = json.loads(z.read("contexto/projeto.json"))
    meta["revision"] = "R212"
    meta["description"] = "R212 mobile: codigo nativo sincronizado do ZIP verificado."
    target = root / "contexto/projeto.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"{count} arquivos de codigo R212 aplicados. Updater original preservado.")
PY
git add -- Mobile056Project/codigo Mobile056Project/contexto/projeto.json
git diff --cached --stat
if git diff --cached --quiet; then
  echo "Codigo R212 ja sincronizado."
  exit 0
fi
git -c user.name="ReStumbled Mobile" -c user.email="mobile-sync@users.noreply.github.com" commit -m "mobile056: synchronize verified R212 native source"
git push origin HEAD:main
head=$(git rev-parse HEAD)
remote=$(git ls-remote origin refs/heads/main | cut -f1)
test "$head" = "$remote"
echo "Commit remoto confirmado: $head"
echo "Agora sincronize old-guys-0.56 / Mobile056Project no Builder."
