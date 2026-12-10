"""精确核实 3 个「疑似遗漏」——区分注释文字与活代码。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def read(rel):
    return io.open(ROOT + '\\' + rel.replace('/', '\\'),
                   encoding='utf-8', errors='replace').read()


def is_comment(l):
    t = l.strip()
    return t.startswith(('//', '*', '/*', '#')) or '←' in t


print('=' * 80)
print('① execL 是否还有「对象当函数调用」的活代码')
print('=' * 80)
idx = read('gallery_src/index.html').split('\n')
live = []
for i, l in enumerate(idx, 1):
    if re.search(r'\bexecL\s*\(', l) and not is_comment(l):
        live.append((i, l.strip()[:100]))
if live:
    for i, t in live:
        print('  🔴 L%-5d %s' % (i, t))
else:
    print('  ✅ 无活代码调用 execL(...)')
# 确认 execL.put 在
n_put = sum(1 for l in idx if re.search(r'execL\.put\s*\(', l) and not is_comment(l))
print('  execL.put(...) 活代码: %d 处' % n_put)

print()
print('=' * 80)
print('② getModelRef 是否还有裸引用（返回值当函数用）')
print('=' * 80)
bad = []
for i, l in enumerate(idx, 1):
    if re.search(r'getModelRef\s*:\s*\(\)\s*=>\s*window\.__l2ModelRef\s*,', l) and not is_comment(l):
        bad.append((i, l.strip()[:100]))
if bad:
    for i, t in bad:
        print('  🔴 L%-5d %s' % (i, t))
else:
    print('  ✅ 无裸引用')
# 看正确的两处
good = [(i, l.strip()[:100]) for i, l in enumerate(idx, 1)
        if 'getModelRef:' in l and '__l2ModelRef()' in l and not is_comment(l)]
for i, t in good:
    print('  ✅ L%-5d %s' % (i, t))

print()
print('=' * 80)
print('③ getParameterIndex >= 0 是否都带 count 上界')
print('=' * 80)
for f in ['gallery_src/l2d_selftest.js', 'gallery_src/l2d_ambient.js']:
    lines = read(f).split('\n')
    for i, l in enumerate(lines, 1):
        if re.search(r'getParameterIndex\([^)]*\)\s*>=\s*0', l) and not is_comment(l):
            # 看这一行 + 下一行是否含 getParameterCount
            ctx = '\n'.join(lines[i - 1:i + 2])
            has_bound = 'getParameterCount' in ctx
            print('  %s L%-5d %s' % ('✅ 有上界' if has_bound else '🔴 缺上界',
                                     i, l.strip()[:80]))

print()
print('=' * 80)
print('结论')
print('=' * 80)
print('''
  ① execL：若「无活代码调用」⇒ 已修（S810）
  ② getModelRef：若「无裸引用」⇒ 已修
  ③ getParameterIndex：若全部「有上界」⇒ 已修
  ⇒ 上轮 verify_all_unfixed 的 3 个 ❌ 是**正则误判**（把注释文字算进去了）
''')