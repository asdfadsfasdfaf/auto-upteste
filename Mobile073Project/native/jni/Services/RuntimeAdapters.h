#pragma once
namespace rs073 {
// The caller must supply a live, managed object on an attached Unity thread.
// Call at verified lifecycle boundaries, not from JNI_OnLoad or a polling loop.
enum class Result { Applied, MissingConfig, RuntimeUnavailable, WrongType, MissingField, InvalidManagedValue };
Result applyEnvironment(void* environment);
Result applyBackend(void* backend);
Result applyBackbone(void* setting);
Result applyPhoton(void* settings);
}
