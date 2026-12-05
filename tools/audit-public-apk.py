#!/usr/bin/env python3
"""Independent fail-closed check for distribution APKs (no private keys)."""
import re
import struct
import sys
import zipfile

FORBIDDEN = re.compile(r"\.(cpp|cxx|cc|c|h|hpp|cs|java|kt|smali|jks|p12|pfx|pem|key|keystore|o|a|pdb|dwo)$", re.I)
NAMES = re.compile(r"(^|/)(project-seed\.zip|ai-package\.zip|last-ai-package\.zip|keystore\.pass|dump\.cs|il2cpp\.h|script\.json|\.env)(/|$)", re.I)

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
    for i in range(sn):
        name, typ = struct.unpack_from("<II", data, sh+i*ss)
        require(name < length and b"\0" in strings[name:], "Nome inválido")
        label = strings[name:].split(b"\0", 1)[0]
        require(typ != 2 and not label.startswith((b".debug", b".zdebug")) and label != b".gnu_debuglink", "Símbolos/debug presentes")

def audit(path):
    with zipfile.ZipFile(path) as z:
        seen = set()
        for item in z.infolist():
            name = item.filename
            require(name not in seen and not name.startswith("/") and "\\" not in name and ".." not in name.split("/"), "Entrada inválida/duplicada")
            seen.add(name)
            require(not FORBIDDEN.search(name) and not NAMES.search(name), "Material de desenvolvimento no APK: "+name)
        entry = z.getinfo("lib/arm64-v8a/libsgdashmobile.so")
        require(64 <= entry.file_size <= 128*1024*1024, "Biblioteca ausente/inválida")
        audit_elf(z.read(entry))
    print("Auditoria ZIP/ELF aprovada.")

if __name__ == "__main__":
    audit(sys.argv[1])
