#!/usr/bin/env python3
"""Independent fail-closed check for distribution APKs (no private keys)."""
import hashlib
import io
import re
import struct
import sys
import zipfile

FORBIDDEN = re.compile(r"\.(cpp|cxx|cc|c|h|hpp|cs|java|kt|kts|smali|jks|p12|pfx|pem|key|keystore|o|a|pdb|dwo|dwp|obj|ilk|sln|csproj|vcxproj|cmake|patch|diff)$", re.I)
NAMES = re.compile(r"(^|/)(project-seed\.zip|ai-package\.zip|last-ai-package\.zip|keystore\.pass|privateconfig\.h|dump\.cs|il2cpp\.h|script\.json|stringliteral\.json|mapping\.txt|\.env(?:\.[^/]*)?|\.git|\.github)(/|$)", re.I)
ARCHIVE = re.compile(r"\.(zip|jar|aar|apk)$", re.I)
TEXT = re.compile(r"\.(json|txt|xml|properties|ini|cfg|yaml|yml|conf|toml|csv)$", re.I)
SECRET = re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def audit_elf(data):
    require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01", "ELF inválido")
    require(struct.unpack_from("<HH", data, 16) == (3, 183), "ELF não é ARM64 ET_DYN")
    ph, sh = struct.unpack_from("<QQ", data, 32)
    ps, pn, ss, sn, si = struct.unpack_from("<HHHHH", data, 54)
    require(ps >= 56 and pn and ph >= 64 and ph + ps*pn <= len(data), "Program headers inválidos")
    require(ss >= 64 and sn and si < sn and sh >= 64 and sh + ss*sn <= len(data), "Section headers inválidos")
    relro = stack = False
    for i in range(pn):
        kind, flags = struct.unpack_from("<II", data, ph+i*ps)
        if kind == 0x6474e552:
            relro = True
        if kind == 0x6474e551:
            stack = True
            require(not flags & 1, "Pilha executável")
        require(not (kind == 1 and flags & 3 == 3), "Segmento W+X")
    require(relro and stack, "RELRO/stack ausente")
    off, length = struct.unpack_from("<QQ", data, sh+si*ss+24)
    require(length and off + length <= len(data), "Tabela de nomes inválida")
    strings = data[off:off+length]
    bind_now = has_jni = False
    for i in range(sn):
        name, typ = struct.unpack_from("<II", data, sh+i*ss)
        require(name < length and b"\0" in strings[name:], "Nome inválido")
        label = strings[name:].split(b"\0", 1)[0]
        require(typ != 2 and not label.startswith((b".debug", b".zdebug")) and label != b".gnu_debuglink", "Símbolos/debug presentes")
        if typ not in (6, 11):
            continue
        at = sh+i*ss
        section_offset, size = struct.unpack_from("<QQ", data, at+24)
        link = struct.unpack_from("<I", data, at+40)[0]
        stride = struct.unpack_from("<Q", data, at+56)[0]
        require(stride >= (16 if typ == 6 else 24) and size % stride == 0
                and section_offset + size <= len(data), "Seção dinâmica inválida")
        if typ == 6:
            for p in range(section_offset, section_offset+size, stride):
                tag, value = struct.unpack_from("<qQ", data, p)
                require(tag != 22 and not (tag == 30 and value & 4), "Relocação de texto")
                if tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1:
                    bind_now = True
        else:
            require(link < sn, "Tabela dinâmica inválida")
            so, sl = struct.unpack_from("<QQ", data, sh+link*ss+24)
            require(sl and so+sl <= len(data), "Strings dinâmicas inválidas")
            dynstr = data[so:so+sl]
            for p in range(section_offset, section_offset+size, stride):
                no, info, other, index = struct.unpack_from("<IBBH", data, p)
                if index == 0 or info >> 4 == 0 or other & 3 in (1, 2):
                    continue
                require(no < sl and b"\0" in dynstr[no:], "Nome dinâmico inválido")
                symbol = dynstr[no:].split(b"\0", 1)[0]
                require(symbol in (b"JNI_OnLoad", b"RESTUMBLED_PRIVATE"), "Exportação nativa inesperada")
                has_jni |= symbol == b"JNI_OnLoad"
    require(bind_now and has_jni, "BIND_NOW ou JNI_OnLoad ausente")

def scan_text(z, item):
    # Stream every text entry, including large files; overlap detects
    # credentials split across buffer boundaries without loading whole files.
    tail = b""
    with z.open(item) as stream:
        while True:
            block = stream.read(128 * 1024)
            if not block:
                break
            window = tail + block
            require(not SECRET.search(window), "Credencial ou chave privada detectada")
            tail = window[-512:]


def audit_entries(z, depth=0, budget=None):
    require(depth <= 3, "Profundidade ZIP excedida")
    if budget is None:
        budget = [0, 0, 0]
    seen = set()
    for item in z.infolist():
        name = item.filename
        parts = name.rstrip("/").split("/")
        budget[2] += 1
        require(budget[2] <= 50000 and name not in seen and not name.startswith("/")
                and "\\" not in name and ":" not in name
                and all(p not in ("", ".", "..") for p in parts)
                and not any(ord(c) < 32 for c in name), "Entrada inválida/duplicada")
        seen.add(name)
        require((item.external_attr >> 16) & 0o170000 != 0o120000, "Link simbólico no pacote")
        require(not item.flag_bits & 1, "Entrada ZIP criptografada não auditável")
        require(not FORBIDDEN.search(name) and not NAMES.search(name), "Material de desenvolvimento no APK: "+name)
        if item.is_dir():
            continue
        budget[0] += item.file_size
        require(budget[0] <= 2*1024*1024*1024, "Limite de expansão total excedido")
        if depth:
            budget[1] += item.file_size
            require(budget[1] <= 256*1024*1024, "Limite de expansão de ZIP interno excedido")
        if ARCHIVE.search(name):
            require(item.file_size <= 64*1024*1024, "ZIP interno excede limite")
            with zipfile.ZipFile(io.BytesIO(z.read(item))) as nested:
                audit_entries(nested, depth+1, budget)
        elif TEXT.search(name):
            scan_text(z, item)

def audit(path):
    with zipfile.ZipFile(path) as z:
        audit_entries(z)
        require(not any(n.lower().endswith(("/libsgdashmobile.so", "/libsgdashmob.so", "/libx7r2.so"))
                        for n in z.namelist()), "Biblioteca antiga no APK")
        loader = z.getinfo("classes6.dex")
        require(loader.file_size <= 65536 and hashlib.sha256(z.read(loader)).hexdigest()
                == "f125334d02abe1068bfd23b4a5320e5d9f10ee3a635b809da98284e5b53991ad", "Carregador ReStumbled inválido")
        entry = z.getinfo("lib/arm64-v8a/libReStumbled.so")
        require(64 <= entry.file_size <= 128*1024*1024, "Biblioteca ausente/inválida")
        audit_elf(z.read(entry))
    print("Auditoria ZIP/ELF aprovada.")

if __name__ == "__main__":
    audit(sys.argv[1])
