.class public final Lcom/restumbled/mobile073/NativeBootstrap;
.super Ljava/lang/Object;

.method private static native nativeReady()Z
.end method

.method public static load()Z
    .locals 2
    :try_start_rs073
    const-string v0, "sgdashmobile"
    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V
    invoke-static {}, Lcom/restumbled/mobile073/NativeBootstrap;->nativeReady()Z
    move-result v0
    :try_end_rs073
    .catch Ljava/lang/LinkageError; {:try_start_rs073 .. :try_end_rs073} :fail_rs073
    .catch Ljava/lang/SecurityException; {:try_start_rs073 .. :try_end_rs073} :fail_rs073
    return v0
    :fail_rs073
    move-exception v0
    const-string v0, "ReStumbled073"
    const-string v1, "Native module initialization failed"
    invoke-static {v0, v1}, Landroid/util/Log;->e(Ljava/lang/String;Ljava/lang/String;)I
    const/4 v0, 0x0
    return v0
.end method
