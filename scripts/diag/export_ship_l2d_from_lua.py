#!/usr/bin/env python3
"""从 `ship_l2d.lua` 导出权威 `ship_l2d.json`（修 S908：旧 JSON 是社区仓库的滞后快照）。

## 为什么需要（审核报告 8）
```
inputs/azdata/ship_l2d.json   2506 行 / 3148107 B / 2026-11-01
  ⇔ 与 D:\\AzurLaneData\\CN\\ShareCfg\\ship_l2d.json **字节完全相同** ⇒ 社区仓库副本
而 azdata_ship_skin_template.json 是**本机设备 9.7.429 现解**（2887 行）
⇒ 版本错配：skin 表引用 4082 条（去重 3920），旧 ship_l2d 只有 2506 行 ⇒ 缺 1427 条（35%）

权威源（同版本 CN 9.7.429）：
  D:\\AzurLaneLuaScripts\\CN\\sharecfg\\ship_l2d.lua   4085824 B / **3900 行**
⇒ 3900 对 3920，只差 20 条
```

## 格式（逐字核实）
```lua
(function ()
    pg.base.ship_l2d[101] = {
        listener_data = "",
        offset_x = 0,
        action_trigger = { action = "touch_drag1", num = 1, time = 0.1, type = 2 },
        ...
    }
    ...
end)()
```

## 判据
```
① 导出行数 == 文件里 `pg.base.ship_l2d[<id>] = {` 的出现次数（不静默丢行）
② 每个 id 都必须是整数、且不重复
③ 覆盖：skin 表引用的 id 去重后，缺失数必须 <= 20（否则如实报出缺哪些）
④ 与旧 JSON 对比：changed / added / removed 三类计数都要打印
```

用法：
  py -3 scripts/diag/export_ship_l2d_from_lua.py --check     # 只解析、只比对、不写盘
  py -3 scripts/diag/export_ship_l2d_from_lua.py --apply     # 写 inputs/azdata/ship_l2d.json
"""
import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

LUA = r'D:\AzurLaneLuaScripts\CN\sharecfg\ship_l2d.lua'
OUT = os.path.join(_ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN = os.path.join(_ROOT, 'inputs', 'azdata', 'azdata_ship_skin_template.json')

# ────────────────────────────── Lua 值解析 ──────────────────────────────

class P:
    def __init__(self, s, i=0):
        self.s = s
        self.i = i
        self.n = len(s)

    def ws(self):
        while self.i < self.n and self.s[self.i] in ' \t\r\n':
            self.i += 1

    def peek(self):
        self.ws()
        return self.s[self.i] if self.i < self.n else ''

    def eat(self, ch):
        self.ws()
        if self.i < self.n and self.s[self.i] == ch:
            self.i += 1
            return True
        return False

    def string(self):
        # 已确认当前是 "
        self.i += 1
        buf = []
        while self.i < self.n:
            c = self.s[self.i]
            if c == '\\':
                self.i += 1
                if self.i >= self.n:
                    break
                e = self.s[self.i]
                buf.append({'n': '\n', 't': '\t', 'r': '\r', '"': '"',
                            '\\': '\\', "'": "'"}.get(e, e))
                self.i += 1
                continue
            if c == '"':
                self.i += 1
                return ''.join(buf)
            buf.append(c)
            self.i += 1
        return ''.join(buf)

    def value(self, depth=0):
        if depth > 20:
            raise ValueError('nest too deep')
        self.ws()
        if self.i >= self.n:
            return None
        c = self.s[self.i]
        if c == '"':
            return self.string()
        if c == '{':
            return self.table(depth + 1)
        if c == 't' and self.s.startswith('true', self.i):
            self.i += 4
            return True
        if c == 'f' and self.s.startswith('false', self.i):
            self.i += 5
            return False
        if c == 'n' and self.s.startswith('nil', self.i):
            self.i += 3
            return None
        m = re.match(r'-?\d+(\.\d+)?(?:[eE][+-]?\d+)?', self.s[self.i:])
        if m:
            txt = m.group(0)
            self.i += len(txt)
            return int(txt) if re.fullmatch(r'-?\d+', txt) else float(txt)
        # 未知
        raise ValueError('bad value at %d: %r' % (self.i, self.s[self.i:self.i + 30]))

    def table(self, depth=0):
        assert self.s[self.i] == '{'
        self.i += 1
        arr, dct = [], {}
        while True:
            self.ws()
            if self.i >= self.n:
                raise ValueError('unterminated table')
            if self.s[self.i] == '}':
                self.i += 1
                break
            # 判断 key = value 还是 位置值
            save = self.i
            m = re.match(r'([A-Za-z_][A-Za-z0-9_]*)\s*=', self.s[self.i:])
            if m:
                key = m.group(1)
                self.i += m.end()
                dct[key] = self.value(depth)
            else:
                self.i = save
                arr.append(self.value(depth))
            self.ws()
            if self.i < self.n and self.s[self.i] in ',;':
                self.i += 1
        if dct and not arr:
            return dct
        if arr and not dct:
            return arr
        if not arr and not dct:
            return {}
        # 混合：极少见，保留 dict 并附位置值
        d = dict(dct)
        d['__arr__'] = arr
        return d


def parse_rows(src):
    """抽 `pg.base.ship_l2d[<id>] = { ... }` 全部行。"""
    out = {}
    dup = []
    pat = re.compile(r'pg\.base\.ship_l2d\[(\d+)\]\s*=\s*\{')
    n_seen = 0
    for m in pat.finditer(src):
        rid = int(m.group(1))
        n_seen += 1
        p = P(src, m.end() - 1)          # 指向 '{'
        try:
            row = p.table(0)
        except Exception as e:  # noqa: BLE001
            print('  !! id=%s 解析失败: %s' % (rid, e))
            continue
        if rid in out:
            dup.append(rid)
        out[rid] = row
    return out, n_seen, dup


def main():
    apply_ = '--apply' in sys.argv
    print('=' * 90)
    print('S908 从 ship_l2d.lua 导出权威 JSON（解析 + 三项判据）')
    print('=' * 90)
    if not os.path.isfile(LUA):
        print('✗ 源文件不存在: %s' % LUA)
        return 2
    src = open(LUA, encoding='utf-8', errors='ignore').read()
    print('源: %s  (%d 字符)' % (LUA, len(src)))

    rows, n_seen, dup = parse_rows(src)

    # 判据①：行数 == 出现次数
    ok1 = len(rows) == n_seen
    print('\n① 导出 %d 行 / 文件中出现 %d 次 ⇒ %s' % (len(rows), n_seen,
                                                  '✅ 一致' if ok1 else '❌ 丢行'))
    # 判据②：id 唯一
    print('② 重复 id: %d %s' % (len(dup), '✅' if not dup else '❌ %r' % dup[:5]))

    # 判据③：覆盖 skin 引用
    skin = json.load(open(SKIN, encoding='utf-8'))
    refs = []
    for v in skin.values():
        if isinstance(v, dict):
            refs += [str(i) for i in (v.get('ship_l2d_id') or [])]
    uniq = set(refs)
    have = set(str(k) for k in rows)
    miss = sorted(uniq - have, key=lambda x: (len(x), x))
    print('③ skin 引用 %d 条（去重 %d）/ 本次导出覆盖 %d'
          % (len(refs), len(uniq), len(uniq & have)))
    print('   缺失 %d 条 %s' % (len(miss), ('✅ <=20' if len(miss) <= 20 else '⚠️ 需要检查')))
    if miss[:10]:
        print('   缺的样本: %s' % miss[:10])

    # 与旧 JSON 对比
    old = {}
    if os.path.isfile(OUT):
        old = json.load(open(OUT, encoding='utf-8'))
    o = set(str(k) for k in old)
    h = set(str(k) for k in rows)
    added, removed = h - o, o - h
    changed = [k for k in (h & o) if json.dumps(old[k], sort_keys=True)
               != json.dumps(rows[int(k)], sort_keys=True)]
    print('\n与旧 JSON（%d 行）对比：新增 %d / 消失 %d / 内容变化 %d'
          % (len(old), len(added), len(removed), len(changed)))

    if not (ok1 and not dup):
        print('\n✗ 判据未过，不写盘')
        return 3

    if apply_:
        blob = json.dumps({str(k): rows[k] for k in sorted(rows)},
                          ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        open(OUT, 'wb').write(blob.encode('utf-8'))
        print('\n✅ 已写 %s（%d 字节 / %d 行）' % (OUT, len(blob.encode('utf-8')), len(rows)))
    else:
        print('\n（--check 模式，未写盘；确认后用 --apply）')
    return 0


if __name__ == '__main__':
    sys.exit(main())