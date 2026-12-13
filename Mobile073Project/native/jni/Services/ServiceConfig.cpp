#include "ServiceConfig.h"
#include <mutex>
#include <utility>
#if __has_include("../Config/PrivateConfig.h")
#include "../Config/PrivateConfig.h"
#else
#include "../Config/PrivateConfig.example.h"
#endif
namespace rs073 {
namespace {
std::mutex mutex;
std::shared_ptr<const Config> current;
bool endpoint(const std::string& s) {
    if(s.size()<=8 || s.size()>512 || s.compare(0,8,"https://")!=0) return false;
    const auto end=s.find('/',8);
    const auto host=s.substr(8,end==std::string::npos?std::string::npos:end-8);
    if(host.empty()||host.find('.')==std::string::npos) return false;
    for(unsigned char c:s) if(c<=32||c>=127||c=='@'||c=='?'||c=='#'||c=='\\') return false;
    return true;
}
bool uuid(const std::string& s) {
    if(s.size()!=36) return false;
    bool nonzero=false;
    for(size_t i=0;i<s.size();++i) {
        const char c=s[i];
        if(i==8||i==13||i==18||i==23) {if(c!='-')return false;}
        else { if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')||(c>='A'&&c<='F'))) return false; if(c!='0')nonzero=true; }
    }
    return nonzero;
}
bool token(const std::string& s,size_t limit,bool allowEmpty) {
    if(s.empty())return allowEmpty;
    if(s.size()>limit)return false;
    for(unsigned char c:s)if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='.'||c=='_'||c=='-'))return false;
    return true;
}
}
bool valid(const Config& c) {
    return endpoint(c.backend)&&endpoint(c.backbone)&&uuid(c.photonApp)&&token(c.photonVersion,64,false)&&token(c.photonRegion,32,true);
}
bool publish(Config c) {
    if(!valid(c))return false;
    auto next=std::make_shared<const Config>(std::move(c));
    std::lock_guard<std::mutex> lock(mutex);
    current=std::move(next);
    return true;
}
std::shared_ptr<const Config> snapshot() {std::lock_guard<std::mutex> lock(mutex);return current;}
bool initializePrivateConfig() {return publish({RS073_BACKEND,RS073_BACKBONE,RS073_PHOTON_APP,RS073_PHOTON_VERSION,RS073_PHOTON_REGION});}
}
