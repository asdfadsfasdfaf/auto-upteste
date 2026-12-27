#!/usr/bin/env python3
"""Verify a Mobile 0.56 manifest using the original public key embedded in the updater."""
import base64
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PUBLIC_KEY_DER_B64 = "MIGbMBAGByqGSM49AgEGBSuBBAAjA4GGAAQAguPIre5h4bOf97MNgu8S7Nr7FVoLgEofXqThvOSSgx/2hOLPbPzpT/6AMkyFhDsroT60eA3wdnVSbyTPbS6CvcwAq8vq4oVrgra6n13nFaU1UqNIfYfgZGQF9rbGP4+CHYkPE4HV5sAbSbkDmDgACaVIG8Bb9QvyDn/EzKuO9rOnVj4="
REPO = "asdfadsfasdfaf/auto-upteste"
PACKAGE = "com.oldguys.mobile056"

def verify(path, channel):
    if channel not in ("stable", "test"):
        raise ValueError("canal inválido")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != 1 or data.get("package") != PACKAGE or data.get("channel") != channel:
        raise ValueError("identidade do manifesto incompatível")
    version = data.get("versionCode")
    digest = data.get("sha256")
    url = data.get("url")
    if type(version) is not int or not 1 <= version <= 2147483647:
        raise ValueError("versionCode inválido")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("SHA-256 inválido")
    tag = f"mobile056-{channel}-{version}"
    allowed_urls = {
        f"https://github.com/{REPO}/releases/download/{tag}/{prefix}-{channel}-{version}.apk"
        for prefix in ("ReStumbled", "OldGuys-056")
    }
    if url not in allowed_urls:
        raise ValueError("URL do APK incompatível")
    signature = base64.b64decode(data.get("signature", ""), validate=True)
    if not 8 <= len(signature) <= 256:
        raise ValueError("assinatura inválida")
    canonical = "\n".join((channel, str(version), digest, url)).encode("utf-8")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        key = root / "key.der"
        sig = root / "signature.der"
        payload = root / "canonical.txt"
        key.write_bytes(base64.b64decode(PUBLIC_KEY_DER_B64))
        sig.write_bytes(signature)
        payload.write_bytes(canonical)
        subprocess.run(
            ["openssl", "dgst", "-sha256", "-keyform", "DER", "-verify", str(key),
             "-signature", str(sig), str(payload)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    return data

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("uso: verify-mobile-manifest-v2.py MANIFESTO CANAL")
    try:
        value = verify(sys.argv[1], sys.argv[2])
        print(f"Manifesto {value['channel']} validado: {value['versionCode']}")
    except (ValueError, TypeError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit("Manifesto rejeitado: " + type(error).__name__)
