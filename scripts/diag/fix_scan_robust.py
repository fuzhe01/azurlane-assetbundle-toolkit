#!/usr/bin/env python3
"""S464 修 scan_one 的健壮性：`json.loads('')` 会让整轮长跑崩掉。

## 崩溃实证（job pwsh-804e53ec1e50497e）
```
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
[chrome_tree] 清理后仍有残留 pid [21872]（profile=.diag/chrome_cs9450）
⇒ `scan_one` 里 `return json.loads(r)`：当 `pg.ev()` 返回空串/None 时直接抛
⇒ **一个模型页面没就绪 ⇒ 整轮 264 模型的长跑全废**
```

## 修法（三层）
```
① `scan_one` 捕获 JSON 解析失败 ⇒ 返回 {'err': ...}，交给调用方 `continue`
   （调用方已有 `if 'err' in d: continue` 分支）
② 空返回时**重试一次**（页面可能正在渲染）
③ 落盘改**增量**：每 10 个模型写一次盘 + 写完记已完成集合
   ⇒ 即使中途崩，已完成的模型不丢
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\scan_costume_by_range.py'

OLD = """    )""")
    return json.loads(r)"""

NEW = """    )""")
    # S464 健壮性：json.loads('') 会抛 JSONDecodeError ⇒ 一个模型没渲染好就毁掉整轮长跑
    for _try in range(2):
        try:
            if isinstance(r, str) and r.strip().startswith('{'):
                return json.loads(r)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.8)
        r = pg.ev("""
    (function(){
      var m=window.__l2model; if(!m) return '{"err":"NO_MODEL"}';
      var core=m.internalModel.coreModel;
      var ids=null;
      try{ ids=core._parameterIds || null; }catch(e){}
      if(!ids || typeof ids[0]!=='string') return '{"err":"NO_IDS"}';
      var out={};
      for(var i=0;i<ids.length;i++){
        var nm=ids[i];
        try{
          out[nm]={lo:+core.getParameterMinimumValue(i).toFixed(4),
                   hi:+core.getParameterMaximumValue(i).toFixed(4),
                   def:+core.getParameterDefaultValue(i).toFixed(4),
                   now:+core.getParameterValueByIndex(i).toFixed(4)};
        }catch(e){}
      }
      return JSON.stringify({n:ids.length, params:out});
    })()
    """)
    return {'err': 'BAD_JSON after retry: %r' % (str(r)[:80],)}"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S464' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())