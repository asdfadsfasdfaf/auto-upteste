#!/usr/bin/env python3
"""Reproduce the four verified method RVAs from ELF relocations and IL2CPP tokens."""
import hashlib,json,struct,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def require(ok,msg):
    if not ok:raise ValueError(msg)
def verify(path):
    cfg=json.loads((ROOT/"project.json").read_text())
    with zipfile.ZipFile(path) as z:
        b=z.read("lib/arm64-v8a/libil2cpp.so")
        m=z.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")
    require(hashlib.sha256(b).hexdigest()==cfg["base"]["il2cppArm64Sha256"],"Unexpected ELF")
    require(hashlib.sha256(m).hexdigest()==cfg["base"]["metadataSha256"],"Unexpected metadata")
    # The matching ELF has standard ELF64 RELA entries; only R_AARCH64_RELATIVE.
    eh=struct.unpack_from("<16sHHIQQQIHHHHHH",b)
    require(eh[0][:6]==b"\x7fELF\x02\x01" and eh[2]==183,"Not ARM64 ELF")
    shoff,shents,shnum,shstr=eh[6],eh[11],eh[12],eh[13]
    sections=[struct.unpack_from("<IIQQQQIIQQ",b,shoff+i*shents) for i in range(shnum)]
    strs=sections[shstr];strings=b[strs[4]:strs[4]+strs[5]]
    def name(i):return strings[i:strings.index(0,i)].decode()
    rela=next(s for s in sections if name(s[0])==".rela.dyn")
    rel={o:a for o,i,a in struct.iter_unpack("<QQq",b[rela[4]:rela[4]+rela[5]]) if i&0xffffffff==1027}
    loads=[struct.unpack_from("<IIQQQQQQ",b,eh[5]+i*eh[9]) for i in range(eh[10])]
    def fileoff(addr,length):
        for typ,fl,off,va,pa,fs,ms,al in loads:
            if typ==1 and va<=addr and addr-va+length<=fs:return off+addr-va
        raise ValueError("Address outside ELF file mapping")
    pairs=[struct.unpack_from("<II",m,8+i*8) for i in range(21)]
    st,sz=pairs[2]
    def string(i):return m[st+i:m.index(0,st+i,st+sz)].decode()
    images={}
    for q in range(pairs[20][0],sum(pairs[20]),40):
        v=struct.unpack_from("<10i",m,q);images[string(v[0])]=(v[2],v[3])
    targets=json.loads((ROOT/"analysis/service-symbols.json").read_text())["lifecycleBindings"]
    for t in targets:
        asm=t["assembly"];lo,count=images[asm];tok=int(t["token"],16)
        method=None
        for ti in range(lo,lo+count):
            v=struct.unpack_from("<16i8H2I",m,pairs[19][0]+88*ti)
            type_name=".".join(x for x in [string(v[1]),string(v[0])] if x)
            if type_name!=t["type"]:continue
            for mi in range(v[9],v[9]+v[16]):
                a=struct.unpack_from("<6i4H",m,pairs[5][0]+32*mi)
                if a[5]==tok and string(a[0])==t["method"]:method=a;break
        require(method is not None,"Method token missing: "+t["key"])
        needle=asm.encode()+b"\0";loc=b.index(needle)
        modules=[o for o,a in rel.items() if a==loc and o+16 in rel]
        require(len(modules)==1,"Ambiguous codegen module: "+asm)
        mod=modules[0];n=struct.unpack_from("<Q",b,fileoff(mod+8,8))[0]
        idx=(tok&0xffffff)-1;require(0<=idx<n,"Method index out of range")
        rva=rel[rel[mod+16]+idx*8];expected=bytes.fromhex(t["prologue"])
        require(rva==int(t["rva"],16) and b[fileoff(rva,len(expected)):fileoff(rva,len(expected))+len(expected)]==expected,"RVA/prologue mismatch")
        print("OK",t["key"],hex(rva))
if __name__=="__main__":
    if len(sys.argv)!=2:sys.exit("Usage: python tools/verify_lifecycle.py <original.apk.zip>")
    verify(sys.argv[1])
