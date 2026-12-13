#include <jni.h>
#include <android/log.h>
#include "Services/ServiceConfig.h"
// R073-001: no hardcoded RVAs, no startup wait or Unity object access.
extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*,void*) {
    const bool configured=rs073::initializePrivateConfig();
    __android_log_print(ANDROID_LOG_INFO,"ReStumbled073","R073-001 native loaded; owner config=%s; lifecycle bindings pending",configured?"valid":"absent/invalid");
    return JNI_VERSION_1_6;
}
