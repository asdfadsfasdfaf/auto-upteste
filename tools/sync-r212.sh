#!/usr/bin/env bash
# Sync the exact R212 mobile overlay and the existing Android native source.
# Does not change the signed update manifests, releases or publication workflow.
set -euo pipefail
repo=https://github.com/asdfadsfasdfaf/auto-upteste.git
zip=${1:-/sdcard/Download/OldGuys_056_R212_Mobile.zip}
jni=${2:-/sdcard/ReStumbledBuilder/0.56/project/native/jni}
test -f "$zip" || { echo "ZIP nao encontrado: $zip" >&2; exit 1; }
test -f "$jni/Main.cpp" || { echo "Projeto JNI nao encontrado: $jni" >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git clone --branch main --single-branch "$repo" "$work/repo"
python - "$zip" "$jni" "$work/repo/source/mobile056/native/jni" <<'PY'
import hashlib, pathlib, re, shutil, sys, zipfile
archive, base, dest = map(pathlib.Path, sys.argv[1:])
expected = "dea567f8e0116606dd78611a79f2f5b24981814e860029834d3578d13b13401e"
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise SystemExit("SHA-256 diferente da R212 verificada; use o ZIP correto.")
suffixes = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".inl", ".inc", ".s", ".asm", ".mk", ".cmake", ".java", ".kt"}
skip = {".git", "build", "obj", "libs", ".gradle", ".cxx", "__pycache__"}
count = 0
for p in sorted(base.rglob("*")):
    rel = p.relative_to(base)
    if p.is_symlink() or not p.is_file() or skip.intersection(rel.parts):
        continue
    if p.suffix.lower() not in suffixes and p.name not in {"CMakeLists.txt", "Makefile"}:
        continue
    q = dest / rel
    q.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p, q)
    count += 1
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None:
        raise SystemExit("ZIP corrompido.")
    names = [n for n in z.namelist() if n.startswith("codigo/") and not n.endswith("/")]
    for n in names:
        rel = pathlib.PurePosixPath(n).relative_to("codigo")
        if ".." in rel.parts or rel.is_absolute():
            raise SystemExit("Caminho inseguro no ZIP.")
        q = dest.joinpath(*rel.parts)
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(z.read(n))
    if b"OLDGUYS_REV212" not in (dest/"Main.cpp").read_bytes():
        raise SystemExit("Revisao incorreta.")
# Block recognizable private keys and GitHub credentials. This is not a full security audit.
secret = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}")
for p in dest.rglob("*"):
    if p.is_file() and secret.search(p.read_bytes()):
        raise SystemExit("Possivel credencial em " + str(p.relative_to(dest)) + "; revise antes de publicar.")
print(f"Arquivos-base copiados: {count}; arquivos R212 aplicados: {len(names)}")
PY
cd "$work/repo"
git add -- source/mobile056/native/jni
git diff --cached --stat
if git diff --cached --quiet; then
  echo "Nenhuma alteracao de codigo para publicar."
  exit 0
fi
echo "ATENCAO: auto-upteste e publico. Revise os arquivos/configuracoes antes do push."
read -r -p "Publicar o codigo listado na main? Digite SIM: " answer
[[ "$answer" == SIM ]] || exit 0
git commit -m "mobile056: sincronizar codigo nativo R212"
git push origin HEAD:main
git rev-parse HEAD
