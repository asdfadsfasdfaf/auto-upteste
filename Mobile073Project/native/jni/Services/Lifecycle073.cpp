#include "Lifecycle073.h"
#include "RuntimeAdapters.h"
#include "ServiceConfig.h"
#include <android/log.h>
#include <dlfcn.h>
#include <link.h>
#include <elf.h>
#include <sys/mman.h>
#include <unistd.h>
#include <cstdint>
#include <cstring>
#include <atomic>
#include <array>

namespace rs073 {
namespace {
constexpr const char* tag="ReStumbled073";
constexpr unsigned char buildId[]={0x3e,0x57,0x0b,0x27,0x99,0xa9,0xc7,0x32,0x77,0xc2,0x72,0x38,0xd8,0x9b,0x19,0x5f,0x8e,0xde,0x78,0x56};
using Awake=void(*)(void*,const void*);
using Request=void(*)(void*,void*,const void*);
using Clone=void*(*)(void*,const void*);
using Initialize=void*(*)(void*,void*,const void*);
std::atomic<void*> awakeOriginal{nullptr},requestOriginal{nullptr},cloneOriginal{nullptr},initializeOriginal{nullptr};
std::atomic<bool> enabled{false};
void report(const char* point,Result r) {
    if(r==Result::Applied)return;
    static std::atomic<unsigned> reports{0};
    if(reports.fetch_add(1,std::memory_order_relaxed)<12)
        __android_log_print(ANDROID_LOG_WARN,tag,"%s adapter unavailable: %d",point,static_cast<int>(r));
}
void awake(void* self,const void* method) {
    auto original=reinterpret_cast<Awake>(awakeOriginal.load(std::memory_order_acquire));
    if(enabled.load(std::memory_order_acquire))report("backend awake",applyBackend(self));
    original(self,method);
    if(enabled.load(std::memory_order_acquire))report("backend awake completion",applyBackend(self));
}
void request(void* self,void* req,const void* method) {
    auto original=reinterpret_cast<Request>(requestOriginal.load(std::memory_order_acquire));
    if(enabled.load(std::memory_order_acquire))report("backend request",applyBackend(self));
    original(self,req,method);
}
void* clone(void* input,const void* method) {
    auto original=reinterpret_cast<Clone>(cloneOriginal.load(std::memory_order_acquire));
    void* output=original(input,method);
    if(enabled.load(std::memory_order_acquire)&&output)report("photon clone",applyPhoton(output));
    return output;
}
void* initialize(void* uri,void* appId,const void* method) {
    auto original=reinterpret_cast<Initialize>(initializeOriginal.load(std::memory_order_acquire));
    if(enabled.load(std::memory_order_acquire)) {
        if(auto* replacement=backboneUri(uri))uri=replacement;
        else report("backbone initialize",Result::InvalidManagedValue);
    }
    return original(uri,appId,method);
}
// The only instructions copied by this narrowly scoped relocator are the
// four exact, verified stack-save/stack-adjust instructions below. No generic
// PC-relative instruction rewriting, no cross-version offsets.
struct Hook {
    uintptr_t rva;
    std::array<unsigned char,20> bytes;
    void* replacement;
    std::atomic<void*>* original;
    uint32_t* target=nullptr;
    void* allocation=nullptr;
    uint32_t branch=0, first=0;
    bool patched=false;
};
std::array<Hook,4> hooks={{
    {0x0379DC20,{0xf4,0x0f,0x1e,0xf8,0xf3,0x7b,0x01,0xa9,0x54,0x5b,0x01,0xf0,0x88,0xca,0x4c,0x39,0xf3,0x03,0x00,0xaa},reinterpret_cast<void*>(awake),&awakeOriginal},
    {0x0379E5F8,{0xff,0x83,0x01,0xd1,0xfa,0x0b,0x00,0xf9,0xf9,0x63,0x02,0xa9,0xf7,0x5b,0x03,0xa9,0xf5,0x53,0x04,0xa9},reinterpret_cast<void*>(request),&requestOriginal},
    {0x03674E6C,{0xf5,0x53,0xbe,0xa9,0xf3,0x7b,0x01,0xa9,0x94,0x64,0x01,0xf0,0x75,0x45,0x01,0xb0,0x88,0x26,0x61,0x39},reinterpret_cast<void*>(clone),&cloneOriginal},
    {0x013EDBC4,{0xf6,0x0f,0x1d,0xf8,0xf5,0x53,0x01,0xa9,0xf3,0x7b,0x02,0xa9,0x96,0x78,0x02,0x90,0x95,0x58,0x02,0xb0},reinterpret_cast<void*>(initialize),&initializeOriginal}
}};
// Runtime::Init increments this counter before metadata initialization. It is
// read-only from our code; il2cpp_domain_get is NOT a safe readiness probe.
constexpr uintptr_t initCountRva=0x06317770;
struct Image {uintptr_t base=0;bool id=false,initCountMapped=false;std::array<bool,4> executable{};};
int locate(dl_phdr_info* info,size_t,void* out) {
    const char* name=info->dlpi_name;if(!name)return 0;
    const char* tail=std::strrchr(name,'/');tail=tail?tail+1:name;
    if(std::strcmp(tail,"libil2cpp.so"))return 0;
    auto& image=*static_cast<Image*>(out);image.base=info->dlpi_addr;
    for(unsigned i=0;i<info->dlpi_phnum;++i) {
        const auto& ph=info->dlpi_phdr[i];
        if(ph.p_type==PT_LOAD&&(ph.p_flags&PF_W)&&initCountRva>=ph.p_vaddr&&
           initCountRva-ph.p_vaddr<=ph.p_memsz&&ph.p_memsz-(initCountRva-ph.p_vaddr)>=sizeof(uint32_t))
            image.initCountMapped=true;
        if(ph.p_type==PT_LOAD&&(ph.p_flags&PF_X)) {
            for(size_t j=0;j<hooks.size();++j)
                if(hooks[j].rva>=ph.p_vaddr&&hooks[j].rva-ph.p_vaddr<=ph.p_memsz&&
                  ph.p_memsz-(hooks[j].rva-ph.p_vaddr)>=20)image.executable[j]=true;
        }
        if(ph.p_type!=PT_NOTE)continue;
        const auto* bytes=reinterpret_cast<const unsigned char*>(image.base+ph.p_vaddr);
        size_t cursor=0,size=ph.p_filesz;
        while(cursor<=size&&size-cursor>=12) {
            Elf64_Nhdr n{};std::memcpy(&n,bytes+cursor,12);cursor+=12;
            size_t a=(size_t(n.n_namesz)+3)&~size_t(3),b=(size_t(n.n_descsz)+3)&~size_t(3);
            if(a>size-cursor||b>size-cursor-a)break;
            if(n.n_type==NT_GNU_BUILD_ID&&n.n_namesz==4&&n.n_descsz==sizeof(buildId)&&
               !std::memcmp(bytes+cursor,"GNU",4)&&!std::memcmp(bytes+cursor+a,buildId,sizeof(buildId)))image.id=true;
            cursor+=a+b;
        }
    }
    return 1;
}
bool branchTo(uintptr_t from,uintptr_t to,uint32_t& encoded) {
    const int64_t delta=static_cast<int64_t>(to)-static_cast<int64_t>(from);
    if(delta%4||delta<-(1ll<<27)||delta>=(1ll<<27))return false;
    encoded=0x14000000u|(static_cast<uint32_t>(delta/4)&0x03ffffffu);return true;
}
void absoluteJump(unsigned char* dest,uintptr_t target) {
    const uint32_t ins[]={0x58000051u,0xd61f0220u}; // ldr x17, #8; br x17
    std::memcpy(dest,ins,sizeof(ins));std::memcpy(dest+8,&target,8);
}
bool prepare(Hook& h,size_t page) {
    const auto target=reinterpret_cast<uintptr_t>(h.target);
    const auto aligned=target&~(uintptr_t(page)-1);
    // Non-fixed hints never overwrite an existing mapping. Retry both sides.
    for(int step=1;step<=63;++step) {
        for(int sign:{1,-1}) {
            const int64_t hint=static_cast<int64_t>(aligned)+sign*int64_t(step)*0x200000;
            if(hint<=0)continue;
            void* mem=mmap(reinterpret_cast<void*>(hint),page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
            if(mem==MAP_FAILED)continue;
            uint32_t branch=0;
            if(!branchTo(target,reinterpret_cast<uintptr_t>(mem),branch)){munmap(mem,page);continue;}
            auto* bytes=static_cast<unsigned char*>(mem);
            absoluteJump(bytes,reinterpret_cast<uintptr_t>(h.replacement));
            std::memcpy(&h.first,h.bytes.data(),4);
            std::memcpy(bytes+16,&h.first,4);
            // Alignment padding; the original first instruction is never PC-relative.
            const uint32_t nop=0xd503201fu;std::memcpy(bytes+20,&nop,4);
            absoluteJump(bytes+24,target+4);
            __builtin___clear_cache(reinterpret_cast<char*>(mem),reinterpret_cast<char*>(mem)+40);
            if(mprotect(mem,page,PROT_READ|PROT_EXEC)!=0){munmap(mem,page);continue;}
            h.allocation=mem;h.branch=branch;
            h.original->store(bytes+16,std::memory_order_release);
            return true;
        }
    }
    return false;
}
bool change(Hook& h,size_t page,bool installing) {
    auto address=reinterpret_cast<uintptr_t>(h.target);
    auto* pageStart=reinterpret_cast<void*>(address&~(uintptr_t(page)-1));
    if(mprotect(pageStart,page,PROT_READ|PROT_WRITE|PROT_EXEC)!=0)return false;
    uint32_t expected=installing?h.first:h.branch;
    bool ok=__atomic_compare_exchange_n(h.target,&expected,installing?h.branch:h.first,false,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST);
    if(ok){h.patched=installing;__builtin___clear_cache(reinterpret_cast<char*>(h.target),reinterpret_cast<char*>(h.target)+4);}
    if(mprotect(pageStart,page,PROT_READ|PROT_EXEC)!=0){
        __android_log_print(ANDROID_LOG_ERROR,tag,"Executable permission restore failed");
        return false;
    }
    return ok;
}
}
bool installLifecycle073() {
#if !defined(__aarch64__)
    return false;
#else
    if(enabled.load(std::memory_order_acquire))return true;
    if(!snapshot())return false;
    // Refuse late patching: this must run before Unity initializes the managed domain.
    void* lib=dlopen("libil2cpp.so",RTLD_NOW|RTLD_NOLOAD);
    if(!lib){__android_log_print(ANDROID_LOG_ERROR,tag,"IL2CPP not loaded at bootstrap boundary");return false;}
    Image image{};dl_iterate_phdr(locate,&image);
    if(!image.id||!image.initCountMapped){dlclose(lib);__android_log_print(ANDROID_LOG_ERROR,tag,"Unrecognized IL2CPP build ID/layout");return false;}
    auto* initCount=reinterpret_cast<const uint32_t*>(image.base+initCountRva);
    if(__atomic_load_n(initCount,__ATOMIC_ACQUIRE)!=0){dlclose(lib);__android_log_print(ANDROID_LOG_ERROR,tag,"Managed startup already entered; hooks not installed");return false;}
    long pageValue=sysconf(_SC_PAGESIZE);
    if(pageValue<4096||(pageValue&(pageValue-1))){dlclose(lib);return false;}
    size_t page=static_cast<size_t>(pageValue);
    for(size_t i=0;i<hooks.size();++i) {
        auto& h=hooks[i];h.target=reinterpret_cast<uint32_t*>(image.base+h.rva);
        if(!image.executable[i]||std::memcmp(h.target,h.bytes.data(),h.bytes.size())){
            dlclose(lib);__android_log_print(ANDROID_LOG_ERROR,tag,"Lifecycle prologue mismatch");return false;
        }
    }
    bool ok=true;
    for(auto& h:hooks)if(!prepare(h,page)){ok=false;break;}
    if(ok&&__atomic_load_n(initCount,__ATOMIC_ACQUIRE)!=0)ok=false;
    if(ok)for(auto& h:hooks)if(!change(h,page,true)){ok=false;break;}
    if(!ok) {
        // Leave a trampoline mapped if rollback failed; its callback remains pass-through.
        for(auto& h:hooks)if(h.patched)change(h,page,false);
        for(auto& h:hooks)if(h.allocation&&!h.patched){munmap(h.allocation,page);h.allocation=nullptr;h.original->store(nullptr);}
        dlclose(lib);__android_log_print(ANDROID_LOG_ERROR,tag,"Lifecycle install incomplete; routing disabled");return false;
    }
    enabled.store(true,std::memory_order_release);
    __android_log_print(ANDROID_LOG_INFO,tag,"R073-003 four lifecycle bindings installed");
    dlclose(lib);return true;
#endif
}
}
