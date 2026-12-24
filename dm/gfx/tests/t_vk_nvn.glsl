#version 450
// The shaders of t_vk_nvn.c, one per define, laid out as the shader library's ABI (dmsh_abi_vk.h). Hand-written: no game code
#extension GL_ARB_shader_viewport_layer_array : enable
#ifdef MS       // the whole target at z 0.5, as a mesh shader of two triangles
#extension GL_EXT_mesh_shader : require
layout(constant_id = 0) const bool GL_DEPTH = false;
layout(local_size_x = 4) in;
layout(triangles, max_vertices = 4, max_primitives = 2) out;
out gl_MeshPerVertexEXT { vec4 gl_Position; } gl_MeshVerticesEXT[];
layout(location = 0) out vec4 uv[];
void main() {
    uint i = gl_LocalInvocationIndex; vec2 k = vec2(i & 1, i >> 1); vec4 p = vec4(k * 2 - 1, 0.5, 1);
    SetMeshOutputsEXT(4, 2);
    if (GL_DEPTH) p.z = p.z * 0.5 + p.w * 0.5;
    gl_MeshVerticesEXT[i].gl_Position = p; uv[i] = vec4(k, 0, 1);
    if (i < 2) gl_PrimitiveTriangleIndicesEXT[i] = uvec3(i, 1 + 2 * i, 2);
}
#endif
#ifdef MSU      // a pixel a workgroup, for draws that share their shader: the draw's place in its uniform buffer, the workgroup's in its storage buffer; TASK: its number from a task
#extension GL_EXT_mesh_shader : require
layout(constant_id = 0) const bool GL_DEPTH = false;
layout(local_size_x = 32) in;
layout(triangles, max_vertices = 4, max_primitives = 2) out;
layout(set = 0, binding = 0, std140) uniform U { vec4 at; } u;
layout(set = 0, binding = 1, std430) readonly buffer B { vec4 right[]; } b;
#ifdef TASK
taskPayloadSharedEXT uint pl[1];
#define FIRST pl[0]
#else
#define FIRST 0u
#endif
out gl_MeshPerVertexEXT { vec4 gl_Position; } gl_MeshVerticesEXT[];
void main() {
    uint i = gl_LocalInvocationIndex; SetMeshOutputsEXT(4, 2);
    vec4 p = vec4((u.at.xy + vec2(b.right[FIRST + gl_WorkGroupID.x].x, 0) + vec2(i & 1, i >> 1)) / 8 - 1, 0.5, 1);
    if (GL_DEPTH) p.z = p.z * 0.5 + p.w * 0.5;
    if (i < 4) gl_MeshVerticesEXT[i].gl_Position = p;
    if (i < 2) gl_PrimitiveTriangleIndicesEXT[i] = uvec3(i, 1 + 2 * i, 2);
}
#endif
#ifdef TSU      // a task workgroup asks for as many mesh workgroups as its uniform buffer says
#extension GL_EXT_mesh_shader : require
layout(local_size_x = 32) in;
layout(set = 0, binding = 64, std140) uniform U { uvec4 n; } u;
taskPayloadSharedEXT uint pl[1];
void main() { pl[0] = gl_WorkGroupID.x * 2; EmitMeshTasksEXT(u.n.x, 1, 1); }
#endif
#ifdef VS       // a rectangle (or any primitive) from the uniform rectangle; vertex i is corner (i & 1, i >> 1), or a vertex buffer position with ATTR
layout(set = 0, binding = 0, std140) uniform U { vec4 rect, z; } u;
layout(constant_id = 0) const bool GL_DEPTH = false;
#ifdef ATTR
layout(location = 0) in vec4 a;
#endif
#ifdef VSROWS    // the corners come from elements 20000 to 20003 of a buffer texture, read as rows
layout(set = 0, binding = 1) uniform sampler2D t0;
#endif
layout(location = 0) out vec4 uv;
void main() {
#ifdef WORDS
    vec2 k = vec2(floatBitsToInt(a.xy));   // integers in an input declared float, as every translated shader reads them
#elif defined ATTR
    vec2 k = a.xy;
#elif defined VSROWS
    int x = 20000 + gl_VertexIndex; vec2 k = texelFetch(t0, ivec2(x & 0x3FFF, int(uint(x) >> 14)), 0).xy;
#else
    vec2 k = vec2(gl_VertexIndex & 1, gl_VertexIndex >> 1 & 1);
#endif
    gl_Position = vec4(u.rect.xy + u.rect.zw * k, u.z.x, 1); gl_PointSize = u.z.y > 0 ? u.z.y : 1; uv = vec4(k, 0, 1);
    if (GL_DEPTH) gl_Position.z = gl_Position.z * 0.5 + gl_Position.w * 0.5;
#ifdef VPORT
    gl_ViewportIndex = gl_InstanceIndex;
#endif
}
#endif
#ifdef FS       // constant colours: output i is c[i] (T: vec4 / uvec4 / ivec4), the first one c[C0]
#ifndef C0
#define C0 0
#endif
layout(set = 0, binding = 256, std140) uniform C { T c[8]; } u;
layout(location = 0) out T o0;
#ifdef DUAL
layout(location = 0, index = 1) out T o1;
#elif defined TWO
layout(location = 1) out T o1;
#endif
void main() {
    o0 = u.c[C0];
#if defined DUAL || defined TWO
    o1 = u.c[1];
#endif
}
#endif
#ifdef FSTEX    // the texture of slot 0 at uv
layout(set = 0, binding = 256) uniform sampler2D t0;
layout(location = 0) in vec4 uv;
layout(location = 0) out vec4 o0;
void main() { o0 = texture(t0, uv.xy); }
#endif
#ifdef CS       // texel (x, y) of level c.x, layer / slice c.y of the texture of slot 0, as bits: word 4 * (y * c.z + x); the first c.z columns and rows only, as one
                // invocation reads them all: two whole 3072 x 3072 textures were not finished after 2 s on an Adreno 740 and ended as a GPU hang
layout(local_size_x = 1) in;
layout(set = 0, binding = 0, std430) buffer B { uvec4 v[]; } b;
layout(set = 0, binding = 1, std140) uniform C { ivec4 c; } u;
layout(set = 0, binding = 2) uniform S t0;
#ifndef SIZE
#define SIZE textureSize(t0, u.c.x).xy
#endif
void main() {
    ivec2 n = min(SIZE, ivec2(u.c.z));
    for (int y = 0; y < n.y; y++) for (int x = 0; x < n.x; x++) b.v[y * u.c.z + x] = BITS(FETCH);
}
#endif
#ifdef CSFIRST  // workgroup 0 resets the counter to 100, every workgroup adds one and marks its own word (c.xyz: the workgroups)
layout(local_size_x = 1) in;
layout(set = 0, binding = 0, std430) buffer B { uint count, v[]; } b;
layout(set = 0, binding = 1, std140) uniform C { uvec4 c; } u;
void main() {
    if (gl_WorkGroupID.x + 64u * gl_WorkGroupID.y + 4096u * gl_WorkGroupID.z == 0u) b.count = 100u;
    atomicAdd(b.count, 1u); atomicAdd(b.v[gl_WorkGroupID.x + u.c.x * (gl_WorkGroupID.y + u.c.y * gl_WorkGroupID.z)], 1u);
}
#endif
#ifdef CSROWS   // 64 elements of a buffer texture, c.y + i * c.x each, as the translator reads one it cannot tell from a 1D texture
layout(local_size_x = 1) in;
layout(set = 0, binding = 0, std430) buffer B { uvec4 v[]; } b;
layout(set = 0, binding = 1, std140) uniform C { ivec4 c; } u;
layout(set = 0, binding = 2) uniform sampler2D t0;
void main() { for (int i = 0; i < 64; i++) { int x = u.c.y + i * u.c.x; b.v[i] = floatBitsToUint(texelFetch(t0, ivec2(x & 0x3FFF, int(uint(x) >> 14)), 0)); } }
#endif
#ifdef CSSAMP   // the texture of slot 0 sampled at 16 coordinates c[i].xyz with compare / level c[i].w
layout(local_size_x = 1) in;
layout(set = 0, binding = 0, std430) buffer B { vec4 v[]; } b;
layout(set = 0, binding = 1, std140) uniform C { vec4 c[16]; } u;
layout(set = 0, binding = 2) uniform sampler2D t0;
void main() { for (int i = 0; i < 16; i++) b.v[i] = textureLod(t0, u.c[i].xy, u.c[i].w); }
#endif
#ifdef CSROW    // a word a workgroup: MUL times the read buffer's, plus c.x, plus what the shader may see of z (0 and 1); for jobs of several shaders between two barriers
layout(local_size_x = 1) in;
layout(set = 0, binding = 0, std430) buffer B { uint v[]; } b;
layout(set = 0, binding = 1, std140) uniform C { ivec4 c; } u;
layout(set = 0, binding = 2, std430) readonly buffer A { uint v[]; } a;
void main() { uint i = gl_WorkGroupID.x + gl_WorkGroupID.y * gl_NumWorkGroups.x; b.v[i] = a.v[i] * MUL + uint(u.c.x) + gl_WorkGroupID.z * 1000u + gl_NumWorkGroups.z * 100000u; }
#endif
