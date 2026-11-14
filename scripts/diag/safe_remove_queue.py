"""安全删除 setTimeout 队列块：改 -> node --check -> 通过才保留，否则自动恢复。

## 为什么需要脚本
手工按行删除把 JS 结构弄坏过两次（`try{` 变空、`}catch` 孤立）。
本脚本：
① 备份原文件
② 按**括号配对**找到完整的 `try{...}catch(e){}` 块（不是按行猜）
③ 写回后立刻 `node --check`
④ 不通过就自动恢复备份并报错
"""
import io
import os
import re
import subprocess
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
BAK = HTML + '.bak_queue_del'
NODE = r'C:\Users\liuyangdang\.dsh\plugins\rea-bundle\vendor\node\node.exe'


def extract_main_block(s):
    blocks = re.findall(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', s, re.S)
    return blocks[4] if len(blocks) > 4 else None


def node_check(s):
    b = extract_main_block(s)
    if b is None:
        return False, 'no block'
    tmp = os.path.join(ROOT, '.diag', '_chk.js')
    io.open(tmp, 'w', encoding='utf-8').write(b)
    r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True)
    try:
        os.remove(tmp)
    except OSError:
        pass
    return (r.returncode == 0), (r.stderr or '')[:400]


def find_block(s):
    """定位「帧后写入」队列的完整 try{...}catch{} 块边界。"""
    # 1) 找注释起点
    anchor = s.find('/* ═══ ★ 2026-11-14 「帧后写入」队列')
    if anchor < 0:
        anchor = s.find('「帧后写入」队列')
    if anchor < 0:
        return None
    line_start = s.rfind('\n', 0, anchor) + 1
    # 2) 从注释往下找 `try{`
    m = re.compile(r'\n(\s*)try\{').search(s, anchor)
    if not m:
        return None
    try_start = m.start() + 1              # 指向 'try'
    indent = m.group(1)
    # 3) 从 try{ 的 { 开始做括号配对
    brace = s.index('{', try_start)
    depth = 0
    i = brace
    while i < len(s):
        ch = s[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth != 0:
        return None
    # 4) 紧接着应匹配 `catch(e){...}`
    rest = s[i + 1:]
    mc = re.match(r'\s*catch\s*\([^)]*\)\s*\{', rest)
    if not mc:
        return None
    cbrace = i + 1 + mc.end() - 1
    depth = 0
    j = cbrace
    while j < len(s):
        ch = s[j]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                break
        j += 1
    if depth != 0:
        return None
    return (line_start, j + 1)


def main():
    src = io.open(HTML, encoding='utf-8', newline='').read()
    ok0, err0 = node_check(src)
    print('改前 node --check: %s' % ('OK' if ok0 else 'FAIL ' + err0))
    if not ok0:
        print('⊘ 改前就已语法不过，先修基线')
        return 2

    rng = find_block(src)
    if not rng:
        print('⊘ 未找到队列块（可能已删）')
        return 2
    a, b = rng
    print('删除区间字符 %d..%d（%d 字符）' % (a, b, b - a))
    print('  头: %r' % src[a:a + 70])
    print('  尾: %r' % src[max(a, b - 70):b])

    io.open(BAK, 'w', encoding='utf-8', newline='').write(src)
    new = src[:a] + src[b:]
    ok1, err1 = node_check(new)
    if not ok1:
        print('⊘ 删除后语法 FAIL，已恢复原文件')
        print('  ' + err1)
        return 3
    io.open(HTML, 'w', encoding='utf-8', newline='').write(new)
    print('✅ 删除后 node --check OK，已写回')
    print('  __l2PostUpdate 残留: %d' % new.count('__l2PostUpdate'))
    try:
        os.remove(BAK)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
