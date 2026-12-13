#pragma once
namespace rs073 {
// The caller must supply a live, managed object on an attached Unity thread.
// Call at verified lifecycle boundaries, not from JNI_OnLoad or a polling loop.
enum class Result { Applied, MissingConfig, RuntimeUnavailable, WrongType, MissingField, InvalidManagedValue };
Result applyEnvironment(void* environment);
Result applyBackend(void* backend);
// Returns a managed System.Uri for the configured owner service, or null on failure.
void* backboneUri(void* original);
Result applyPhoton(void* settings);
}
