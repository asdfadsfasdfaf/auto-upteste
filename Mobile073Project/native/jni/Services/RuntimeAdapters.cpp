#include "RuntimeAdapters.h"
#include "ServiceConfig.h"
#include <dlfcn.h>
#include <cstring>
#include <mutex>
#include <string>
namespace rs073 {
namespace {
struct Api {
    void* handle=nullptr;
    void* (*objectClass)(void*)=nullptr;
    const char* (*className)(void*)=nullptr;
    const char* (*classNamespace)(void*)=nullptr;
    void* (*classField)(void*,const char*)=nullptr;
    const void* (*fieldType)(void*)=nullptr;
    int (*typeKind)(const void*)=nullptr;
    unsigned (*fieldFlags)(void*)=nullptr;
    void (*fieldGet)(void*,void*,void*)=nullptr;
    void (*fieldSet)(void*,void*,void*)=nullptr;
    void* (*stringNew)(const char*)=nullptr;
    void* (*threadCurrent)()=nullptr;
    bool ready=false;
};
Api api;
std::mutex apiMutex;
template<class T> bool symbol(T& out,const char* name) {
    out=reinterpret_cast<T>(dlsym(api.handle,name));return out!=nullptr;
}
bool resolve() {
    std::lock_guard<std::mutex> lock(apiMutex);
    if(api.ready)return true;
    if(!api.handle)api.handle=dlopen("libil2cpp.so",RTLD_NOW|RTLD_NOLOAD);
    if(!api.handle)return false;
    api.ready=symbol(api.objectClass,"il2cpp_object_get_class")&&
      symbol(api.className,"il2cpp_class_get_name")&&symbol(api.classNamespace,"il2cpp_class_get_namespace")&&
      symbol(api.classField,"il2cpp_class_get_field_from_name")&&symbol(api.fieldType,"il2cpp_field_get_type")&&
      symbol(api.typeKind,"il2cpp_type_get_type")&&symbol(api.fieldFlags,"il2cpp_field_get_flags")&&
      symbol(api.fieldGet,"il2cpp_field_get_value")&&symbol(api.fieldSet,"il2cpp_field_set_value")&&
      symbol(api.stringNew,"il2cpp_string_new")&&symbol(api.threadCurrent,"il2cpp_thread_current");
    return api.ready;
}
bool isType(void* obj,const char* ns,const char* name) {
    if(!obj)return false;
    auto* k=api.objectClass(obj);if(!k)return false;
    const char* n=api.className(k);const char* space=api.classNamespace(k);
    return n&&space&&std::strcmp(n,name)==0&&std::strcmp(space,ns)==0;
}
void* field(void* obj,const char* name,int kind) {
    auto* f=api.classField(api.objectClass(obj),name);
    if(!f||(api.fieldFlags(f)&0x10u))return nullptr;
    auto* t=api.fieldType(f);return t&&api.typeKind(t)==kind?f:nullptr;
}
constexpr int String=0x0e,Class=0x12;
bool start(){return resolve()&&api.threadCurrent()!=nullptr;}
Result writeString(void* obj,const char* name,const std::string& val) {
    auto* f=field(obj,name,String);if(!f)return Result::MissingField;
    auto* str=api.stringNew(val.c_str());if(!str)return Result::InvalidManagedValue;
    api.fieldSet(obj,f,&str);return Result::Applied;
}
Result backbone(void* obj,const Config& c) {
    if(!isType(obj,"Gimmebreak.Backbone.Core","BackboneClientSetting"))return Result::WrongType;
    return writeString(obj,"serverUri",c.backbone);
}
Result environment(void* obj,const Config& c) {
    if(!isType(obj,"Stumble.RuntimeConfigurations.Environment","EnvironmentRuntimeConfiguration"))return Result::WrongType;
    auto* host=field(obj,"_backendHost",String);
    auto* setting=field(obj,"_backboneClientSetting",Class);
    if(!host||!setting)return Result::MissingField;
    void* b=nullptr;api.fieldGet(obj,setting,&b);
    if(!isType(b,"Gimmebreak.Backbone.Core","BackboneClientSetting"))return Result::WrongType;
    auto* uri=field(b,"serverUri",String);if(!uri)return Result::MissingField;
    auto* h=api.stringNew(c.backend.c_str());auto* u=api.stringNew(c.backbone.c_str());
    if(!h||!u)return Result::InvalidManagedValue;
    api.fieldSet(b,uri,&u);api.fieldSet(obj,host,&h);
    return Result::Applied;
}
}
Result applyEnvironment(void* obj) {
    auto c=snapshot();if(!c)return Result::MissingConfig;
    if(!start())return Result::RuntimeUnavailable;
    return environment(obj,*c);
}
Result applyBackend(void* obj) {
    auto c=snapshot();if(!c)return Result::MissingConfig;
    if(!start())return Result::RuntimeUnavailable;
    if(!isType(obj,"","Backend"))return Result::WrongType;
    auto* f=field(obj,"_environmentRuntimeConfiguration",Class);if(!f)return Result::MissingField;
    void* env=nullptr;api.fieldGet(obj,f,&env);return environment(env,*c);
}
Result applyBackbone(void* obj) {
    auto c=snapshot();if(!c)return Result::MissingConfig;
    if(!start())return Result::RuntimeUnavailable;
    return backbone(obj,*c);
}
Result applyPhoton(void* obj) {
    auto c=snapshot();if(!c)return Result::MissingConfig;
    if(!start())return Result::RuntimeUnavailable;
    if(!isType(obj,"Photon.Realtime","AppSettings"))return Result::WrongType;
    auto* app=field(obj,"AppIdRealtime",String);
    auto* version=field(obj,"AppVersion",String);
    auto* region=field(obj,"FixedRegion",String);
    if(!app||!version||(!c->photonRegion.empty()&&!region))return Result::MissingField;
    auto* a=api.stringNew(c->photonApp.c_str());auto* v=api.stringNew(c->photonVersion.c_str());
    void* r=c->photonRegion.empty()?nullptr:api.stringNew(c->photonRegion.c_str());
    if(!a||!v||(!c->photonRegion.empty()&&!r))return Result::InvalidManagedValue;
    api.fieldSet(obj,app,&a);api.fieldSet(obj,version,&v);
    if(r)api.fieldSet(obj,region,&r);
    return Result::Applied;
}
}
