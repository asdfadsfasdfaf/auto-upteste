import tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from prepare_overlay import prepare
FIXTURE=""".class public Lcom/unity3d/player/UnityPlayer;
.super Ljava/lang/Object;
.method private static loadNative(Ljava/lang/String;)Ljava/lang/String;
    .locals 2
    invoke-static {v0}, Lcom/unity3d/player/NativeLoader;->load(Ljava/lang/String;)Z
    move-result v1
    if-eqz v1, :cond_failure
    .line 100
    invoke-static {}, Lcom/unity3d/player/m;->a()V
    const-string v1, ""
    return-object v1
    :cond_failure
    const-string v1, "failed"
    return-object v1
.end method
"""
class Overlay(unittest.TestCase):
    def test_idempotent_success_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"smali_classes6/com/unity3d/player/UnityPlayer.smali"
            p.parent.mkdir(parents=True);p.write_text(FIXTURE)
            prepare(d);patched=p.read_text();prepare(d)
            self.assertEqual(p.read_text(),patched)
            self.assertEqual(patched.count("NativeBootstrap;->load()Z"),1)
            self.assertLess(patched.index("if-eqz"),patched.index("NativeBootstrap;->load()Z"))
            self.assertLess(patched.index("NativeBootstrap;->load()Z"),patched.index("Lcom/unity3d/player/m;->a()V"))
            self.assertIn("return-object v1",patched)
    def test_unknown_loader_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"smali_classes6/com/unity3d/player/UnityPlayer.smali"
            p.parent.mkdir(parents=True);bad=FIXTURE.replace("if-eqz","if-nez");p.write_text(bad)
            with self.assertRaises(ValueError):prepare(d)
            self.assertEqual(p.read_text(),bad)
if __name__=="__main__":unittest.main()
