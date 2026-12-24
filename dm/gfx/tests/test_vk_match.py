"""The Android renderer's vka_spv_match (dm/gfx/vk_android/vka_spv_match.inc, DM_VK_MATCH): the mask of the lanes that hold one's own value, from a loop over the values instead of 32 shuffles.

The modules are written here in the translator's shape: one value or two, the operands of the ORs and of the comparisons either way round. Both forms run in a small interpreter of whole subgroups (32, 64 and 128 lanes,
some lanes not taking part): every lane that takes part must get the same bits for the lanes that do. A chain with one lane missing, twice or of another value must be left alone."""
from pathlib import Path
import random
import re
import shutil
import subprocess
import tempfile
import unittest

VKA = Path(__file__).resolve().parents[1] / 'vk_android'
TOOL = '''#include <stdio.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
int main(int c, char **v) {
    static uint32_t w[1 << 20]; FILE *f = fopen(v[1], "rb"); size_t n = fread(w, 4, 1 << 20, f), on = 0; int k = 0; fclose(f);
    uint32_t *o = vka_spv_match(w, n, &on, &k); if (o) { f = fopen(v[2], "wb"); fwrite(o, 4, on, f); fclose(f); free(o); }
    printf("%d", k); return 0;
}
'''
HEAD = '''OpCapability Shader
OpCapability GroupNonUniform
OpCapability GroupNonUniformBallot
OpCapability GroupNonUniformShuffle
OpMemoryModel Logical GLSL450
OpEntryPoint GLCompute %main "main" %lane %gid
OpExecutionMode %main LocalSize 64 1 1
OpDecorate %lane BuiltIn SubgroupLocalInvocationId
OpDecorate %gid BuiltIn GlobalInvocationId
OpDecorate %arr ArrayStride 4
OpDecorate %blk Block
OpMemberDecorate %blk 0 Offset 0
OpDecorate %io DescriptorSet 0
OpDecorate %io Binding 0
%void = OpTypeVoid
%fnv = OpTypeFunction %void
%bool = OpTypeBool
%uint = OpTypeInt 32 0
%int = OpTypeInt 32 1
%float = OpTypeFloat 32
%v3uint = OpTypeVector %uint 3
%v4uint = OpTypeVector %uint 4
%pin = OpTypePointer Input %uint
%pin3 = OpTypePointer Input %v3uint
%arr = OpTypeRuntimeArray %uint
%blk = OpTypeStruct %arr
%pblk = OpTypePointer StorageBuffer %blk
%pu = OpTypePointer StorageBuffer %uint
%lane = OpVariable %pin Input
%gid = OpVariable %pin3 Input
%io = OpVariable %pblk StorageBuffer
%sub = OpConstant %uint 3
%u0 = OpConstant %uint 0
%u1 = OpConstant %uint 1
%u2 = OpConstant %uint 2
%u3 = OpConstant %uint 3
%true = OpConstantTrue %bool
%hi = OpConstant %int -32
''' + ''.join(f'%i{k} = OpConstant %int {k}\n' for k in range(32)) + ''.join(f'%b{k} = OpConstant %int {k - (1 << 32) if k >> 31 else k}\n' for k in [1 << j for j in range(6, 32)])
BIT = lambda k: f'%i{1 << k}' if k < 5 else '%n32' if k == 5 else f'%b{1 << k}'
BODY = '''%main = OpFunction %void None %fnv
%entry = OpLabel
%g = OpLoad %v3uint %gid
%x = OpCompositeExtract %uint %g 0
%at = OpIMul %uint %x %u3
%at1 = OpIAdd %uint %at %u1
%at2 = OpIAdd %uint %at %u2
%pa = OpAccessChain %pu %io %u0 %at
%pb = OpAccessChain %pu %io %u0 %at1
%pc = OpAccessChain %pu %io %u0 %at2
%ua = OpLoad %uint %pa
%ub = OpLoad %uint %pb
%a = OpBitcast %int %ua
%b = OpBitcast %int %ub
'''


def module(two=False, lanes=range(32), odd=None, flip=0):
    s, last = [], None
    for k, n in enumerate(lanes):
        conds = []
        for h in 'ab'[:1 + two]:
            v = 'b' if odd == k else h; i = f'{h}{k}'
            s.append(f'%l{i} = OpLoad %uint %lane\n%f{i} = OpBitcast %float %l{i}\n%j{i} = OpBitcast %int %f{i}\n%m{i} = OpBitwiseAnd %int %j{i} %hi')
            if n: s.append(f'%o{i} = OpBitwiseOr %int ' + (f'%i{n} %m{i}' if flip & 1 else f'%m{i} %i{n}'))
            s.append(f'%n{i} = OpBitcast %uint %{"o" if n else "m"}{i}\n%d{i} = OpBitcast %float %{v}\n%s{i} = OpGroupNonUniformShuffle %float %sub %d{i} %n{i}\n%r{i} = OpBitcast %int %s{i}')
            s.append(f'%c{i} = OpIEqual %bool ' + (f'%{h} %r{i}' if flip & 2 else f'%r{i} %{h}')); conds.append(f'%c{i}')
        if two: s.append(f'%w{k} = OpLogicalAnd %bool {conds[0]} {conds[1]}')
        s.append(f'%q{k} = OpSelect %int {f"%w{k}" if two else conds[0]} {BIT(k)} %i0')
        if last: s.append(f'%z{k} = OpBitwiseOr %int ' + (f'%q{k} {last}' if flip & 4 else f'{last} %q{k}')); last = f'%z{k}'
        else: last = '%q0'
    return HEAD + '%n32 = OpConstant %int 32\n' + BODY + '\n'.join(s) + f'\n%out = OpBitcast %uint {last}\nOpStore %pc %out\nOpReturn\nOpFunctionEnd\n'


def run(text, active, size, a, b):   # {lane: mask}; the lanes in step, block by block: those at the least block go first, so lanes that left a loop wait behind it
    d, blocks, order, fns, params = {}, {}, {}, {}, {}; cur = fn = None
    for ln in text.splitlines():
        t = ln.split(';')[0].split()
        if not t: continue
        r, t = (t[0], t[2:]) if len(t) > 1 and t[1] == '=' else (None, t)
        if t[0] == 'OpFunction': fn = r; params[fn] = []
        elif t[0] == 'OpFunctionParameter': params[fn].append(r)
        elif t[0] == 'OpLabel': cur = r; blocks[r] = []; order[r] = len(order); fns.setdefault(fn, r)
        elif t[0] == 'OpFunctionEnd': fn = cur = None
        elif cur: blocks[cur].append((r, t))
        elif r: d[r] = t
    lane = re.search(r'OpDecorate (%\w+) BuiltIn SubgroupLocalInvocationId', text)[1]; gid = re.search(r'OpDecorate (%\w+) BuiltIn GlobalInvocationId', text)[1]
    M = 0xffffffff; const = {r: int(t[2]) & M if t[0] == 'OpConstant' else 1 for r, t in d.items() if t[0] in ('OpConstant', 'OpConstantTrue')}

    def call(fn, args):   # args: {lane: [values]}
        env = {i: dict(const, **dict(zip(params[fn], v))) for i, v in args.items()}; pc = {i: fns[fn] for i in args}; was = dict.fromkeys(args); out = {}; steps = 0
        while pc:
            bl = min(pc.values(), key=order.get); on = [i for i in pc if pc[i] == bl]; steps += 1; assert steps < 1000
            for r, t in blocks[bl]:
                op, x = t[0], t[1:]; e = lambda i, k: env[i][x[k]]; v = {}
                if op == 'OpPhi': v = {i: env[i][x[1 + x[2::2].index(was[i]) * 2]] for i in on}
                elif op == 'OpLoad': v = {i: i if x[1] == lane else (i, 0, 0) if x[1] == gid else (a, b)[e(i, 1) % 3][i] for i in on}
                elif op == 'OpAccessChain': v = {i: e(i, 3) for i in on}
                elif op in ('OpBitcast', 'OpCopyObject'): v = {i: e(i, 1) for i in on}
                elif op == 'OpCompositeExtract': v = {i: e(i, 1)[int(x[2])] for i in on}
                elif op == 'OpVectorExtractDynamic': v = {i: e(i, 1)[e(i, 2)] for i in on}
                elif op == 'OpSelect': v = {i: e(i, 2 if e(i, 1) else 3) for i in on}
                elif op == 'OpGroupNonUniformShuffle': v = {i: env[e(i, 3)][x[2]] if e(i, 3) in on else 0xdeadbeef for i in on}
                elif op == 'OpGroupNonUniformBroadcastFirst': v = dict.fromkeys(on, env[min(on)][x[2]])
                elif op == 'OpGroupNonUniformBallot': n = sum(1 << i for i in on if e(i, 2)); v = dict.fromkeys(on, tuple(n >> 32 * j & M for j in range(4)))
                elif op == 'OpFunctionCall': v = call(x[1], {i: [env[i][y] for y in x[2:]] for i in on})
                elif op == 'OpStore': stored.update({i: e(i, 1) for i in on}); continue
                elif op in ('OpLoopMerge', 'OpSelectionMerge'): continue
                elif op == 'OpBranch': pc.update(dict.fromkeys(on, x[0]))
                elif op == 'OpBranchConditional': pc.update({i: x[1 if e(i, 0) else 2] for i in on})
                elif op == 'OpReturnValue': out.update({i: e(i, 0) for i in on}); [pc.pop(i) for i in on]
                elif op == 'OpReturn': [pc.pop(i) for i in on]
                else:
                    f = {'OpBitwiseAnd': lambda p, q: p & q, 'OpBitwiseOr': lambda p, q: p | q, 'OpLogicalAnd': lambda p, q: p & q, 'OpLogicalOr': lambda p, q: p | q, 'OpIEqual': lambda p, q: int(p == q),
                         'OpIAdd': lambda p, q: p + q & M, 'OpIMul': lambda p, q: p * q & M, 'OpShiftRightLogical': lambda p, q: p >> q, 'OpUGreaterThanEqual': lambda p, q: int(p >= q)}[op]
                    v = {i: f(e(i, 1), e(i, 2)) for i in on}
                if r: [env[i].__setitem__(r, v[i]) for i in on]
            was.update(dict.fromkeys(on, bl))
        return out
    stored = {}; call('%main' if '%main' in fns else re.search(r'OpEntryPoint \w+ (%\w+)', text)[1], {i: [] for i in active}); return stored


@unittest.skipUnless(shutil.which('spirv-as') and shutil.which('spirv-val') and shutil.which('cc'), 'needs SPIRV-Tools and a C compiler')
class Match(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory(); d = cls.d = Path(cls.t.name); (d / 't.c').write_text(TOOL)
        subprocess.run(['cc', '-g', '-w', '-fsanitize=address,undefined', f'-I{VKA}', f'-I{VKA.parent}', f'-I{VKA.parent}/nvn', '-o', d / 't', d / 't.c', *(VKA / f for f in ('vka_spvpatch.c', 'vka_spv_bcast.c'))], check=True)

    @classmethod
    def tearDownClass(cls): cls.t.cleanup()

    def patch(self, text):
        d = self.d; (d / 'a.txt').write_text(text); subprocess.run(['spirv-as', '--target-env', 'spv1.3', d / 'a.txt', '-o', d / 'a.spv'], check=True)
        subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', d / 'a.spv'], check=True)
        n = int(subprocess.run([d / 't', d / 'a.spv', d / 'b.spv'], capture_output=True, text=True, check=True).stdout)
        if not n: return 0, None
        subprocess.run(['spirv-val', '--target-env', 'vulkan1.1', d / 'b.spv'], check=True)
        return n, subprocess.run(['spirv-dis', '--no-color', '--raw-id', d / 'b.spv'], capture_output=True, text=True, check=True).stdout

    def test_same_masks(self):
        rnd = random.Random(1)
        for two in (False, True):
            for flip in (0, 7):
                text = module(two, flip=flip); n, new = self.patch(text); self.assertEqual(n, 1)
                for size in (32, 64, 128):
                    for values in (1, 2, 5, 1 << 32):
                        for part in (1, .5):
                            on = [i for i in range(size) if rnd.random() < part] or [size - 1]
                            a, b = ([rnd.randrange(values) for _ in range(size)] for _ in 'ab')
                            want, got = run(text, on, size, a, b), run(new, on, size, a, b)
                            for i in on:
                                here = sum(1 << j - (i & ~31) for j in on if j & ~31 == i & ~31)
                                self.assertEqual(got[i], want[i] & here, (two, flip, size, values, i))
                                self.assertEqual(got[i], sum(1 << (j & 31) for j in on if j >> 5 == i >> 5 and a[j] == a[i] and (not two or b[j] == b[i])))

    def test_others_left_alone(self):
        for text in (module(lanes=[*range(31), 30]), module(lanes=[1, 0, *range(2, 32)]), module(lanes=range(31)), module(odd=7), module(True, odd=7)):
            self.assertEqual(self.patch(text)[0], 0)


if __name__ == '__main__':
    unittest.main()
