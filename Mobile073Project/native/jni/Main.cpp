#include <jni.h>
#include <android/log.h>
#include "Services/ServiceConfig.h"
#include "Services/Lifecycle073.h"
extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*,void*) {
    if(!rs073::initializePrivateConfig()) {
        __android_log_print(ANDROID_LOG_ERROR,"ReStumbled073","Owner config missing/invalid; refusing module initialization");
        return JNI_ERR;
    }
    if(!rs073::installLifecycle073())return JNI_ERR;
    return JNI_VERSION_1_6;
}
