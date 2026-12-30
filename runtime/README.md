# Graphics

Android and Linux share the NVN implementation and Vulkan renderer.

## How it works

### Taking over the NVN interface

`nvn/hle_nvn.c` handles NVN calls. The game obtains entry points through the loader. `nvn/nvn_obj.h` describes the objects the host tracks.

### Recording and replay

The game records command buffers and submits them to a queue. The replay in `vk_android/` handles guest memory, texture views, draws, compute dispatches and presentation. Start with `vka_exec.c` for submissions, `vka_draw.c` for draws and `vka_present.c` for presentation.

### Shader translation

`tools/shader_split.py` finds shader records. `tools/vk_android_build.py` translates them to SPIR-V and writes the library to its cache. The packer installs it as `shaders/v-<DM_SHADERS_VERSION>/dmsh_vk.lib` in a prepared pack. `nvn/dmsh_abi_vk.h` defines the binary layout. `vk_android/vka_shader.c` loads the library and requests missing shaders from the Android packer.

See [Versions](../platform/android/SHADERS.md#versions), [library format](../platform/android/SHADERS.md#library-format) and [the shader layer](../platform/android/SHADERS.md#shaders-the-library-lacks).

## Building

Follow [Development](../docs/development.md) for the APK and Linux executable.

## Tests

```sh
make -C runtime/vulkan/tests GAME=040074A01BF12000 run
```

The Mac tests use `tests/renderer_stub.c` for NVN. Check Vulkan on a device with the [graphics self-test](../platform/android/TESTING.md#test-2-graphics-self-test) or [capture and replay](../platform/android/TESTING.md#frame-capture-and-replay-on-the-phone).
