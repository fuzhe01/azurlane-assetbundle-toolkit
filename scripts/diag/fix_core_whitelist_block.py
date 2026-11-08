#!/usr/bin/env python3
"""S748 修 verify_core_whitelist 的块划分：剥注释 + 提高上限。

## 根因（S746 实测，两条叠加）
```
① **搜索上限 400 行**：`for k in range(start, min(start+400, len(lines)))`
   我 S713 插入平滑层（~200 行）⇒ paramExec 块超过 400 行
   ⇒ end 找不到 ⇒ 输出 `L8224..L?`、`写入点行号: 无`
② **注释里的花括号干扰数数**：
   我 S734 的注释含 `if(c.b && c.all) return true;` 等代码片段
   ⇒ 朴素的"遍历每个字符数 {}"会把注释里的也数进去 ⇒ depth 错乱
⇒ 两者叠加 ⇒ 探针认不出 commit 写入点 ⇒ 判"白名单外直写 1 处" ⇒ **假红**
```

## 修法
```
① 剥注释后再数花括号（**注释状态机**，不是逐行前缀过滤）
   —— 这正是 §573 的教训：逐行前缀过滤会把块内注释当代码
② 上限提到 1200（留余量）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


STRIP = '''

def _strip_comments_text(text):
    """剥掉 // 与 /* */ 注释（**状态机**，不是逐行前缀过滤）。

    ## 为什么不能用前缀过滤（§573 教训）
    ```
    逐行 `if s.startswith('//')` 无法处理块注释内的代码片段，
    也无法处理"代码里含 // 但不是注释"的情况
    ⇒ 必须走状态机：跟踪是否在块注释内、是否在字符串内
    ```
    ## 为什么必须剥（S748）
    ```
    我的注释里有 `if(c.b && c.all) return true;` 这样的**代码片段**
    ⇒ 朴素数花括号会把注释里的 {} 也算进去 ⇒ depth 错乱 ⇒ 块边界错
    ```
    """
    out = []
    i = 0
    n = len(text)
    in_block = False
    in_line = False
    in_str = None          # ' " `
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ''
        if in_line:
            if c == '\\n':
                in_line = False
                out.append(c)
            else:
                out.append(' ')
            i += 1
            continue
        if in_block:
            if c == '*' and nxt == '/':
                in_block = False
                out.append('  ')
                i += 2
            else:
                out.append('\\n' if c == '\\n' else ' ')
                i += 1
            continue
        if in_str:
            if c == '\\\\':
                out.append('  ')
                i += 2
                continue
            if c == in_str:
                in_str = None
            out.append(c)
            i += 1
            continue
        if c == '/' and nxt == '/':
            in_line = True
            out.append('  ')
            i += 2
            continue
        if c == '/' and nxt == '*':
            in_block = True
            out.append('  ')
            i += 2
            continue
        if c in ('"', "'", '`'):
            in_str = c
            out.append(c)
            i += 1
            continue
        out.append(c)
        i += 1
    return ''.join(out)

'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S748' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 加剥注释函数（插在 def main 之前）
    if 'def main():' not in t:
        print('FAIL: main 未找到')
        return 1
    t = t.replace('def main():', STRIP.strip('\n') + '\n\ndef main():', 1)

    # ② 改用剥注释后的文本数花括号 + 提高上限
    OLD = """    end = None
    if start is not None:
        depth = 0
        started = False
        for k in range(start, min(start + 400, len(lines))):
            for ch in lines[k]:
                if ch == '{':
                    depth += 1
                    started = True
                elif ch == '}':
                    depth -= 1
            if started and depth <= 0:
                end = k
                break"""
    NEW = """    # ═══ 🔴 S748 块划分：必须**剥注释后**数花括号 + 提高上限 ═══
    # ## 根因（两条叠加）
    # ```
    # ① 搜索上限 400 行：我 S713 插入平滑层(~200 行) ⇒ paramExec 块超 400
    #    ⇒ end 找不到 ⇒ `L8224..L?`、`写入点行号: 无`
    # ② 注释里的花括号干扰：S734 注释含 `if(c.b && c.all) return true;`
    #    ⇒ 朴素逐字符数 {} 会把注释里的也算 ⇒ depth 错乱
    # ⇒ 叠加 ⇒ 认不出 commit 写入点 ⇒ 判"白名单外直写 1 处" ⇒ **假红**
    # ```
    # ## 修法：剥注释（状态机）+ 上限 1200
    _clean = _strip_comments_text(src).replace('\\r\\n', '\\n').split('\\n')
    end = None
    if start is not None:
        depth = 0
        started = False
        for k in range(start, min(start + 1200, len(_clean))):
            for ch in _clean[k]:
                if ch == '{':
                    depth += 1
                    started = True
                elif ch == '}':
                    depth -= 1
            if started and depth <= 0:
                end = k
                break"""
    if OLD not in t:
        print('FAIL: 块划分锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())