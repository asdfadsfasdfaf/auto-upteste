#pragma once
#include <string>
#include <memory>
namespace rs073 {
struct Config {
    std::string backend, backbone, photonApp, photonVersion, photonRegion;
};
bool valid(const Config&);
bool publish(Config); // Only call with trusted owner configuration.
std::shared_ptr<const Config> snapshot();
bool initializePrivateConfig();
}
