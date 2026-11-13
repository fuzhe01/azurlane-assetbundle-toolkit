"""可行性验证：能否从反编译 Lua 自动建出「入口可达的文件集合」。

## 为什么要验这个
原因一的本质是"我按文件名猜哪些文件相关"。根治办法只有一个：
**从入口出发做可达性分析**，让工具告诉我该读哪些文件，而不是我凭感觉挑。

## 验证目标（三条，缺一条方案就不成立）
① 能否抽出「函数定义」：`slot0.xxx = function` / `function ClassName:xxx`
② 能否抽出「跨文件调用」：`uv0.filterAssistantEvents(` / `ShipWordHelper.GetMainSceneWordCnt(`
③ 从已知入口（OnClick）BFS，能不能真的抵达 assistantinfo.house / shipwordhelper

## 反编译产物的已知限制
- upvalue 被重命名为 uv0/uv1/slotN ⇒ **无法静态确定 uv0 指向谁**
- 所以只能按"函数名字符串匹配"做近似解析，并**显式标注不确定性**
"""
import io
import os
import re
from collections import defaultdict

LUA_ROOT = r'D:\AzurLaneLuaScripts\CN'

DEF_RE = re.compile(r'^\s*(?:function\s+)?([A-Za-z_][\w.]*(?::[A-Za-z_]\w*)?)\s*=\s*function')
FUNC_RE = re.compile(r'^\s*function\s+([A-Za-z_][\w.]*(?::[A-Za-z_]\w*)?)\s*\(')
# 调用形态：a.b(  a:b(  或裸名(
CALL_RE = re.compile(r'\b([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)\s*[\(:]')


def scan_file(path):
    """返回 (定义的函数名集合, 调用到的 点分名 集合)。"""
    try:
        src = io.open(path, encoding='utf-8', errors='replace').read()
    except Exception:
        return set(), set()
    defs = set()
    for line in src.split('\n'):
        m = DEF_RE.match(line) or FUNC_RE.match(line)
        if m:
            name = m.group(1)
            # 只保留最后一段（slot0.xxx → xxx；A.B = function → B）
            last = re.split(r'[.:]', name)[-1]
            if last and last not in ('function',):
                defs.add(last)
    calls = set()
    for m in CALL_RE.finditer(src):
        full = m.group(1)
        last = full.split('.')[-1]
        if last and last not in ('lua', 'string', 'table', 'math', 'os', 'io', 'json'):
            calls.add(last)
    return defs, calls


def build_index(root):
    """全目录扫描 → {funcname: [files]} 与 {file: calls}"""
    defs_by_name = defaultdict(set)
    calls_by_file = {}
    files = []
    for dirpath, _, names in os.walk(root):
        for n in names:
            if not n.endswith('.lua'):
                continue
            p = os.path.join(dirpath, n)
            rel = os.path.relpath(p, root)
            d, c = scan_file(p)
            files.append(rel)
            for x in d:
                defs_by_name[x].add(rel)
            calls_by_file[rel] = c
    return files, defs_by_name, calls_by_file


def reach(start_files, calls_by_file, defs_by_name, max_depth=4):
    """从入口文件 BFS：如果某文件调用了一个函数名，而该名字在别的文件里有定义 ⇒ 边。"""
    seen = set(start_files)
    frontier = list(start_files)
    edges = []
    for depth in range(max_depth):
        nxt = []
        for f in frontier:
            for call in calls_by_file.get(f, ()):
                for target in defs_by_name.get(call, ()):
                    if target != f and target not in seen:
                        seen.add(target)
                        nxt.append(target)
                        edges.append((f, call, target, depth + 1))
        if not nxt:
            break
        frontier = nxt
    return seen, edges


def main():
    print('扫描 %s ...' % LUA_ROOT)
    files, defs, calls = build_index(LUA_ROOT)
    print('  lua 文件总数 : %d' % len(files))
    print('  可识别函数名 : %d' % len(defs))
    print()
    print('=== 验证②：跨文件调用能否识别（样例）===')
    for probe in ('filterAssistantEvents', 'GetMainSceneWordCnt', 'GetShipMainEvents',
                  'getCVIntimacy', 'TriggerEvent', 'updateCircleDrag'):
        where = sorted(defs.get(probe, ()))
        print('  %-22s 定义于 %s' % (probe, where[:3] if where else '（未找到）'))

    print()
    print('=== 验证③：从秘书舰入口做可达性分析 ===')
    entry = ['view/newmain/view/painting/mainlive2dpainting.lua']
    # 真实路径分隔符
    entry = [e.replace('/', os.sep) for e in entry]
    exist = [e for e in entry if e in files]
    if not exist:
        print('  ⊘ 入口文件不在索引里，尝试模糊匹配')
        exist = [f for f in files if 'mainlive2dpainting' in f]
    print('  入口: %s' % exist)
    if exist:
        seen, edges = reach(exist, calls, defs)
        print('  可达文件 %d 个：' % len(seen))
        for s in sorted(seen)[:25]:
            print('    %s' % s)
        print()
        print('  关键跨文件边（前 15 条）：')
        for a, call, b, d in edges[:15]:
            print('    [d%d] %s --%s--> %s'
                  % (d, os.path.basename(a), call, os.path.basename(b)))
        print()
        # 关键判据：能不能到 assistantinfo / shipwordhelper
        hit = [s for s in seen if 'assistantinfo' in s or 'shipwordhelper' in s]
        print('  ★ 能否抵达「点空白播 main_*」真正依赖的 2 个文件：%s'
              % (hit if hit else '❌ 到不了 ⇒ 该方案不足以定位真实依赖'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
