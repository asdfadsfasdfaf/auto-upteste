#!/usr/bin/env python3
"""Verify the exact uploaded APK and actual metadata membership, no extraction."""
import hashlib,json,struct,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha_stream(stream):
    h=hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b""):h.update(block)
    return h.hexdigest()
def verify(path):
    project=json.loads((ROOT/"project.json").read_text())
    base=project["base"]
    with open(path,"rb") as f:require(sha_stream(f)==base["sha256"],"Wrong base SHA256")
    with zipfile.ZipFile(path) as z:
        for name,key in [
          ("assets/bin/Data/Managed/Metadata/global-metadata.dat","metadataSha256"),
          ("lib/arm64-v8a/libil2cpp.so","il2cppArm64Sha256"),
          ("lib/arm64-v8a/libunity.so","unityArm64Sha256")]:
            with z.open(name) as f:require(sha_stream(f)==base[key],name+" hash mismatch")
        with z.open("assets/bin/Data/data.unity3d") as f:
            require(project["unityVersion"].encode()+b"\0" in f.read(128),"Unity version mismatch")
        dex=["classes.dex"]+["classes%d.dex"%i for i in range(2,8)]
        require(all(n in z.namelist() for n in dex),"DEX layout mismatch")
        require("classes8.dex" not in z.namelist(),"Unexpected DEX")
        m=z.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")
    require(struct.unpack_from("<II",m)==(0xFAB11BAF,29),"Wrong IL2CPP metadata format")
    pairs=[struct.unpack_from("<II",m,8+i*8) for i in range(20)]
    for off,n in pairs:require(off+n<=len(m),"Out-of-bounds metadata table")
    st,n=pairs[2]
    def string(i):
        require(0<=i<n,"Invalid string index")
        end=m.find(b"\0",st+i,st+n)
        require(end>=0,"Unterminated string")
        return m[st+i:end].decode("utf-8",errors="replace")
    def names(table,start,count,stride):
        if count==0:return set()
        off,size=pairs[table]
        require(start>=0 and (start+count)*stride<=size,"Invalid table range")
        return {string(struct.unpack_from("<i",m,off+i*stride)[0]) for i in range(start,start+count)}
    expected=json.loads((ROOT/"analysis/service-symbols.json").read_text())["types"]
    found=set()
    off,size=pairs[19];require(size%88==0,"Unexpected type definition size")
    for p in range(off,off+size,88):
        v=struct.unpack_from("<16i8H2I",m,p)
        name,ns=string(v[0]),string(v[1])
        for e in expected:
            if (ns,name)!=(e["namespace"],e["name"]):continue
            require(set(e["fields"])<=names(11,v[8],v[18],12),"Missing fields: "+name)
            require(set(e["methods"])<=names(5,v[9],v[16],32),"Missing methods: "+name)
            found.add((ns,name))
    require(len(found)==len(expected),"Missing expected classes")
    print("OK: exact APK, arm64 binaries, Unity, DEX and all 7 service type catalogs")
if __name__=="__main__":
    if len(sys.argv)!=2:sys.exit("Usage: python tools/verify_base.py <original.apk.zip>")
    verify(sys.argv[1])
