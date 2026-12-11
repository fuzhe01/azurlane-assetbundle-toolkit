"""按 audit-port-migration 判据精确分类替换 8778→集中配置。

## 严格判据（审核给定）
批1 可替换（占绝大多数）：
  - GALLERY_PORT 默认值 8778 / GALLERY_BASE / GALLERY_URL / 直写 8778/gallery_v2 URL
  → 接 gallery_config

批2 单独处理（本脚本跳过）：
  - verify_motion_fades.py 的 8791
  - l2d_state_toggle_regress.py 的 9407（CDP）+ URL 8778

批3 保留语义（本脚本跳过）：
  - cmp_shoe_pixels.py 的 SITES old/new
  - ensure_servers.py 的服务定义
  - serve_gallery_8778.py 启动器
  - 任何含 remote-debugging-port / CDP / bind / serve_gallery / old,new / SERVERS 的行

## 保守原则：宁可漏改，不可误改。dry-run 先看清单。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
D = os.path.join(ROOT, 'scripts', 'diag')

APPLY = '--apply' in sys.argv

# 排除文件（批2 + 批3）
EXCLUDE_FILES = {
    'verify_motion_fades.py',          # 8791
    'l2d_state_toggle_regress.py',     # CDP 9407
    'cmp_shoe_pixels.py',              # old/new A-B
    'ensure_servers.py',               # 服务定义
    'serve_gallery_8778.py',           # 启动器
    'audit_probe_ports.py',            # 审计脚本本身
    'gallery_config.py',               # 配置本身
}

# 排除行关键词（批3 语义行）
EXCLUDE_LINE = re.compile(
    r'remote-debugging-port|--port\s*94|SITES|old.*new|new.*old|'
    r"\('new'|\(\"new\"|'\)new',|SERVERS|serve_gallery|bind\s*8778|"
    r'make_server|def\s+.*8778', re.I)

# 批1 可替换模式
PATTERNS = [
    # GALLERY_PORT 默认 8778
    (re.compile(r"(PORT(?:_URL)?\s*=\s*int\(os\.environ\.get\(['\"]GALLERY_PORT['\"]\s*,\s*)['\"]8778['\"](\s*\))"),
     lambda m: m.group(1) + "'8777'" + m.group(2)),
    # GALLERY_BASE / GALLERY_URL 默认里的 8778
    (re.compile(r"(os\.environ\.get\(['\"]GALLERY_(?:BASE|URL)['\"]\s*,\s*['\"]http://127\.0\.0\.1:)8778"),
     lambda m: m.group(1) + '8777'),
    # 直写 URL 里的 8778/gallery_v2
    (re.compile(r"(http://127\.0\.0\.1:)8778(/gallery_v2)"),
     lambda m: m.group(1) + '8777' + m.group(2)),
]

changed_files = []
skipped_lines = 0

for fn in sorted(os.listdir(D)):
    if not fn.endswith('.py') or fn in EXCLUDE_FILES:
        continue
    p = os.path.join(D, fn)
    try:
        lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        continue
    new_lines = []
    n_changed = 0
    for l in lines:
        if EXCLUDE_LINE.search(l):
            skipped_lines += 1
            new_lines.append(l)
            continue
        new_l = l
        for pat, repl in PATTERNS:
            new_l2 = pat.sub(repl, new_l)
            if new_l2 != new_l:
                n_changed += 1
                new_l = new_l2
        new_lines.append(new_l)
    if n_changed:
        changed_files.append((fn, n_changed))
        if APPLY:
            io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(new_lines))

print('=== %s ===' % ('已应用' if APPLY else 'DRY-RUN（未修改）'))
print('可替换文件数:', len(changed_files))
print('跳过语义行数:', skipped_lines)
for fn, n in changed_files:
    print('  %-44s %d 处' % (fn, n))
print()
print('排除文件（批2/批3，保持原样）:', ', '.join(sorted(EXCLUDE_FILES)))