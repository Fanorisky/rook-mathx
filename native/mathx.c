#include <rook/plugin.h>
#include <stdlib.h>
#include <string.h>

static int32_t ROOK_PLUGIN_CALL create(const RookPluginHostV1* host, void** state,
                                       RookPluginErrorV1* error) {
    (void)error;
    if (!host || host->struct_size < sizeof(*host) || host->abi_major != ROOK_PLUGIN_ABI_MAJOR)
        return 1;
    *state = calloc(1, sizeof(int64_t));
    return !*state;
}
static int32_t ROOK_PLUGIN_CALL add(void* state, const RookPluginValueV1* args, uint32_t count,
                                    RookPluginValueV1* out, RookPluginErrorV1* error) {
    if (count != 2 || args[0].tag != ROOK_PLUGIN_INT || args[1].tag != ROOK_PLUGIN_INT) return 1;
    int64_t a = args[0].value.integer, b = args[1].value.integer;
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) {
        strcpy(error->message, "integer addition overflow");
        return 2;
    }
    int64_t* calls = state;
    if (*calls < INT64_MAX) ++*calls;
    out->tag = ROOK_PLUGIN_INT;
    out->value.integer = a + b;
    return 0;
}
static int32_t ROOK_PLUGIN_CALL calls(void* state, const RookPluginValueV1* args, uint32_t count,
                                      RookPluginValueV1* out, RookPluginErrorV1* error) {
    (void)args;
    (void)error;
    if (count) return 1;
    out->tag = ROOK_PLUGIN_INT;
    out->value.integer = *(int64_t*)state;
    return 0;
}
static int32_t ROOK_PLUGIN_CALL pick(void* state, const RookPluginValueV1* args, uint32_t count,
                                     RookPluginValueV1* out, RookPluginErrorV1* error) {
    (void)state;
    (void)error;
    if (count != 3 || args[0].tag != ROOK_PLUGIN_BOOL || args[1].tag != ROOK_PLUGIN_FLOAT ||
        args[2].tag != ROOK_PLUGIN_FLOAT)
        return 1;
    *out = args[args[0].value.boolean ? 1 : 2];
    return 0;
}
static int32_t ROOK_PLUGIN_CALL echo(void* state, const RookPluginValueV1* args, uint32_t count,
                                     RookPluginValueV1* out, RookPluginErrorV1* error) {
    (void)state;
    (void)error;
    if (count != 1) return 1;
    *out = args[0];
    return 0;
}
ROOK_PLUGIN_ENTRY(mathx) {
    static const RookPluginFunctionV1 functions[] = {
        ROOK_PLUGIN_FUNCTION("add", "Int(Int,Int)", add),
        ROOK_PLUGIN_FUNCTION("calls", "Int()", calls),
        ROOK_PLUGIN_FUNCTION("pick", "Float(Bool,Float,Float)", pick),
        ROOK_PLUGIN_FUNCTION("echoText", "String(String)", echo),
        ROOK_PLUGIN_FUNCTION("echoBytes", "Bytes(Bytes)", echo),
        ROOK_PLUGIN_FUNCTION("single", "Float32(Float32)", echo),
    };
    static const RookPluginDescriptorV1 descriptor = {ROOK_PLUGIN_HEADER,
                                                      "mathx",
                                                      "1.0.0",
                                                      sizeof(functions) / sizeof(*functions),
                                                      functions,
                                                      create,
                                                      free,
                                                      0,
                                                      NULL};
    return &descriptor;
}
