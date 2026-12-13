#include "../native/jni/Services/ServiceConfig.h"
#include <cassert>
#include <thread>
int main(){
    using namespace rs073;
    assert(!snapshot());assert(!publish({}));assert(!initializePrivateConfig());
    Config c{"https://backend.example.com","https://backbone.example.com","11111111-2222-3333-4444-555555555555","0.73",""};
    assert(valid(c));assert(publish(c));auto first=snapshot();assert(first&&first->backend==c.backend);
    auto bad=c;bad.backend="http://backend.example.com";assert(!publish(bad));assert(snapshot()==first);
    bad=c;bad.photonApp="00000000-0000-0000-0000-000000000000";assert(!publish(bad));
    bad=c;bad.backbone="https://user@backbone.example.com";assert(!publish(bad));
    c.photonRegion="sa";std::thread writer([&]{assert(publish(c));});writer.join();
    assert(snapshot()->photonRegion=="sa");assert(first->photonRegion.empty());
}
