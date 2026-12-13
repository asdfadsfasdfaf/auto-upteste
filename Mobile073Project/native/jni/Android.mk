LOCAL_PATH := $(call my-dir)
include $(CLEAR_VARS)
LOCAL_MODULE := sgdashmobile
LOCAL_SRC_FILES := Main.cpp Services/ServiceConfig.cpp Services/RuntimeAdapters.cpp Services/Lifecycle073.cpp
LOCAL_CPPFLAGS := -std=c++17 -O2 -Wall -Wextra -fvisibility=hidden -ffunction-sections -fdata-sections -fstack-protector-strong
LOCAL_LDFLAGS := -Wl,--gc-sections,-z,relro,-z,now,-z,noexecstack
LOCAL_LDLIBS := -llog -ldl
include $(BUILD_SHARED_LIBRARY)
