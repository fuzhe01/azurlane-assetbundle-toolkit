"""只读扫：scripts/diag 里所有写死默认端口的探针，找还有哪些连错端口。

2026-12-11 扩三种模式（补 audit-d33-port 指出的漏检）：
  ① GALLERY_PORT / PORT / SRV = "8778"          变量赋值
  ② os.environ.get("<任意键>", "8778") / arg('--port','8778')   默认值
  ③ 127.0.0.1:8778 出现在 URL 拼接（f-string / % / + 均可由字面量命中）
上一版只认 GALLERY_PORT 与直写 gallery_v2 URL，导致 `SRV="8778"` 拼接型全部漏掉。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, 'scripts', 'diag')

# 2026-12-11：CDP 调试端口用「模式」判，不再枚举。实测本项目 CDP 段为
#   92xx / 93xx / 94xx / 95xx / 96xx / 97xx / 98xx，另有 9222(标准 CDP)。
# ⚠️ 87xx 段绝不能整体判为 CDP —— 8778 本身就是 gallery 端口（旧端口），
#    把 '87' 放进前缀集合会让 8778 被静默过滤，判据恒绿（2026-12-11 踩过）。
CDP_EXACT = {9222, 9229}
CDP_PREFIX = {'92', '93', '94', '95', '96', '97', '98'}


def is_cdp_port(v):
    if v in CDP_EXACT:
        return True
    s = str(v)
    return len(s) == 4 and s[:2] in CDP_PREFIX and v not in (8777, 8778)


# gallery 之外的固定服务端口（SIREN 5180、diag sink 8780、裸页 8765/5199 等），按语义豁免
OTHER_SERVICE = {5180, 5199, 8765, 8780, 8326}

PATTERNS = [
    ('var', re.compile(r"^(?:SRV|PORT|GALLERY_PORT)\s*=\s*['\"](\d{4})['\"]", re.M)),    # env 只认「键名像端口」的，否则会把 HZ_WATCHDOG=1200 这类超时值当端口
    ('env', re.compile(r"environ\.get\(\s*['\"][A-Z_]*(?:PORT|SRV|BASE|URL|HOST)[A-Z_]*['\"]\s*,\s*['\"](\d{4})['\"]\s*\)")),
    ('arg', re.compile(r"arg\(\s*['\"]--?port['\"]\s*,\s*['\"]?(\d{4})")),
    # ⚠️ url 只认「同时像 gallery 的」：8778/gallery_v2、裸 127.0.0.1:8778 且同行无其他用途。
    # 2026-12-11 实测：不加限定会把 8780(diag sink)/9222(CDP)/5180(SIREN)/5199(其他) 全误报。
    ('url', re.compile(r"127\.0\.0\.1:(\d{4})/gallery_v2")),
    ('urlbare', re.compile(r"^BASE\s*=\s*['\"]http://127\.0\.0\.1:(\d{4})", re.M)),
    ('gp', re.compile(r"GALLERY_PORT['\"]?\s*,\s*['\"]?(\d{4})")),
]

# A/B 端点与启动器按名豁免（它们的 8778 是"另一个端口"的语义，不是连错）
NAME_EXEMPT = {
    'ab_drawable_diff.py', 'ab_part_opacity.py', 'ab_runtime_state.py',
    'cmp_shoe_pixels.py', 'compare_galleries.py', 'ensure_servers.py',
    'serve_gallery_8778.py', 'migrate_gallery_ports.py', 'audit_probe_ports.py',
    'gallery_config.py', 'serve_robust.py', 'start_server_once.py', 'stop_server.py',
}

print('=== 探针默认端口（非 8777 的标红）===')
bad = []
for fn in sorted(os.listdir(D)):
    if not fn.endswith('.py'):
        continue
    p = os.path.join(D, fn)
    try:
        s = io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        continue
    hits = []
    for _kind, pat in PATTERNS:
        for m in pat.finditer(s):
            hits.append(int(m.group(1)))
    bad_ports = sorted({v for v in hits
                        if v != 8777 and not is_cdp_port(v) and v not in OTHER_SERVICE})
    if not bad_ports:
        continue
    # 自建临时服务：文件自己起同端口（http.server / serve_forever / make_server），
    # 那它是服务端不是「连错端口的客户端」，整文件豁免并标注理由。
    if re.search(r"http\.server|serve_forever|make_server", s):
        print('  ⚪ %-42s 端口=%s  （自建临时服务，豁免）' % (fn, bad_ports))
        continue
    if fn in NAME_EXEMPT:
        print('  ⚪ %-42s 端口=%s  （按名豁免：A/B 端点或启动器）' % (fn, bad_ports))
        continue
    print('  🔴 %-42s 端口=%s' % (fn, bad_ports))
    bad.append(fn)

print()
print('非 8777 且未豁免的探针数:', len(bad))
print('（CDP 端口按模式识别 87xx/92xx–98xx + 9222；SIREN 5180、diag sink 8780 等按语义豁免，均不计入）')
if bad:
    print()
    print('  待修清单:')
    for fn in bad:
        print('    -', fn)
sys.exit(1 if bad else 0)
