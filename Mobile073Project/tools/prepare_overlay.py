#!/usr/bin/env python3
"""Patch only the verified ARM64 0.73 Unity loader success branch in apktool output."""
from pathlib import Path
import re,sys
ROOT=Path(__file__).resolve().parents[1]
CALL="    invoke-static {}, Lcom/restumbled/mobile073/NativeBootstrap;->load()Z"
def prepare(tree):
    tree=Path(tree)
    player=tree/"smali_classes6/com/unity3d/player/UnityPlayer.smali"
    if not player.is_file():raise ValueError("Expected UnityPlayer in classes6; incorrect base")
    text=player.read_text()
    methods=list(re.finditer(r"(?ms)^\.method[^\n]*\bloadNative\(Ljava/lang/String;\)Ljava/lang/String;\s*\n.*?^\.end method",text))
    if len(methods)!=1:raise ValueError("Unexpected UnityPlayer.loadNative signature")
    m=methods[0];body=m.group()
    mark="Lcom/restumbled/mobile073/NativeBootstrap;->load()Z"
    target=tree/"smali_classes6/com/restumbled/mobile073/NativeBootstrap.smali"
    source=(ROOT/"overlay/smali/com/restumbled/mobile073/NativeBootstrap.smali").read_text()
    if mark in body:
        if body.count(mark)!=1 or not target.is_file() or target.read_text()!=source:raise ValueError("Existing overlay inconsistent")
        print("Already applied");return
    if target.exists():raise ValueError("Unexpected existing bootstrap")
    # Original DEX: NativeLoader.load(String)Z; move-result v2; if-eqz v2, failure;
    # success calls com.unity3d.player.m.a()V. Do not inject on the failure edge.
    pattern=r"(?m)^(?P<load>\s*invoke-static\s+\{[^}]+\}, Lcom/unity3d/player/NativeLoader;->load\(Ljava/lang/String;\)Z\s*\n\s*move-result\s+(?P<reg>v\d+)\s*\n\s*if-eqz\s+(?P=reg),\s*:\w+\s*\n)(?P<gap>(?:\s*\n|\s*\.line \d+\s*\n)*)(?P<success>\s*invoke-static\s+\{\}, Lcom/unity3d/player/m;->a\(\)V)"
    matches=list(re.finditer(pattern,body))
    if len(matches)!=1:raise ValueError("NativeLoader success branch differs from verified 0.73")
    match=matches[0]
    # Abort the Unity startup rather than silently connecting to the original service.
    # The existing success result register is dead at this point in this exact method.
    reg=match.group("reg")
    inject="\n"+CALL+"\n    move-result "+reg+"\n    if-nez "+reg+", :rs073_native_ready\n    const-string "+reg+', "ReStumbled native startup failed"\n    return-object '+reg+"\n    :rs073_native_ready\n"
    patched=body[:match.start("success")]+inject+body[match.start("success"):]
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(source)
    try:player.write_text(text[:m.start()]+patched+text[m.end():])
    except BaseException:
        target.unlink(missing_ok=True);raise
    print("0.73 native-loader success branch patched; classes6 preserved")
if __name__=="__main__":
    if len(sys.argv)!=2:sys.exit("Usage: python tools/prepare_overlay.py <apktool-tree>")
    prepare(sys.argv[1])
