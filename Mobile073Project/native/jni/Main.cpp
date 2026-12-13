#include <jni.h>
#include <android/log.h>
#include <atomic>
#include "Services/ServiceConfig.h"
#include "Services/Lifecycle073.h"
namespace {std::atomic<bool> ready{false};}
extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*,void*) {
    if(!rs073::initializePrivateConfig()) {
        __android_log_print(ANDROID_LOG_ERROR,"ReStumbled073","Owner config missing/invalid; refusing startup");
    } else {
        ready.store(rs073::installLifecycle073(),std::memory_order_release);
    }
    // Keep the module resident even on failed startup: rollback might have
    // retained a pass-through trampoline. Java checks ready and stops Unity.
    return JNI_VERSION_1_6;
}
extern "C" JNIEXPORT jboolean JNICALL Java_com_restumbled_mobile073_NativeBootstrap_nativeReady(JNIEnv*,jclass) {
    return ready.load(std::memory_order_acquire)?JNI_TRUE:JNI_FALSE;
}
