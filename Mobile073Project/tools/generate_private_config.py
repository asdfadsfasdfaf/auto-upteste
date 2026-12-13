#!/usr/bin/env python3
"""Generate the native owner config from environment variables, never print values."""
import os,re,sys,tempfile
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
def endpoint(v):
    if len(v)>512 or not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[A-Za-z0-9._~/%+-]*)?",v):return False
    p=urlsplit(v)
    try:return bool(p.hostname and "." in p.hostname and (p.port is None or 1<=p.port<=65535))
    except ValueError:return False
def main():
    keys=("RS073_BACKEND","RS073_BACKBONE","RS073_PHOTON_APP","RS073_PHOTON_VERSION","RS073_PHOTON_REGION")
    values={k:os.environ.get(k,"") for k in keys}
    if not all(endpoint(values[k]) for k in keys[:2]):sys.exit("Invalid/missing HTTPS service endpoints")
    app=values[keys[2]]
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",app) or not app.replace("-","").strip("0"):sys.exit("Invalid owner Photon app ID")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}",values[keys[3]]) or not re.fullmatch(r"[A-Za-z0-9._-]{0,32}",values[keys[4]]):sys.exit("Invalid Photon protocol version/region")
    target=ROOT/"native/jni/Config/PrivateConfig.h"
    content="#pragma once\n"+"".join('#define '+k+' "'+values[k]+'"\n' for k in keys)
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".rs073-",dir=target.parent)
    try:
        with os.fdopen(fd,"w") as f:f.write(content)
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print("Private configuration generated; values omitted")
if __name__=="__main__":main()
