#!/usr/bin/env python3
"""check_html_js_syntax.py — 用 Chrome `new Function` 逐块编译检查 HTML 内联脚本语法。

## 为什么需要（2026-11-12 两次真实事故后立）
```
S1083：patch 误删 3683 行（长度核对才发现，晚了）
S1092：注释里写 Markdown 强调 `Stand=**0**/Default=**1**`
       ⇒ `**0**/` 中的 `*/` 是 /* */ 注释的终止符 ⇒ 注释提前结束
       ⇒ 剩余文本变代码 ⇒ `Unexpected token '**'` ⇒ **主脚本整块死亡**
       症状（难排查）：hasPIXI=false / 页面出口全空 / readyState 卡 interactive
       —— 长度核对完全发现不了（只差一个字符的语义）
```
## 判据
```
对页面每个**内联** <script> 用 `new Function(code)` 编译：
  抛 SyntaxError 的块 = 坏块（输出块号 + 头 40 字符 + 错误消息）
  全部通过 ⇒ exit 0；任一坏块 ⇒ exit 1
⇒ 这是**唯一终判**：长度核对、md5、括号计数都不可靠（S1092b/c 的配对计数误报两次）
```
## 用法
```
py -3 scripts/diag/check_html_js_syntax.py [--url URL] [--out json]
默认 URL = http://127.0.0.1:8778/gallery_v2/index.html
```
## 与 patch 流程的配合（硬性）
```
任何改 gallery_src/index.html 的 patch，落盘后必须立即跑本脚本——
红线：**不得把"文件长度核对"当语法正确的证据**。
```
"""
import argparse
import json
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)) if (os := __import__('os')) else '.'
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..'))

DEFAULT_URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
# 页面正本实有 6 个内联块；少于这个数说明没读到真页面
EXPECTED_MIN_INLINE = 5

CHECK = r"""(()=>{try{
  const out=[];
  const ss=document.scripts;
  for(let i=0;i<ss.length;i++){
    const s=ss[i];
    if(s.src){ out.push({i:i, src:s.src.split('/').pop().slice(0,50), kind:'ext'}); continue; }
    const code=s.textContent||'';
    try{ new Function(code); out.push({i:i, head:code.trim().slice(0,40), kind:'inline', ok:true}); }
    catch(e){ out.push({i:i, head:code.trim().slice(0,40), kind:'inline', ok:false,
                        err:String(e.message||e).slice(0,140)}); }
  }
  return JSON.stringify(out);
}catch(e){return 'EXC '+e}})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    import cdp_helper
    pg = cdp_helper.open_page(a.url, win=(1400, 1000), tag='synchk')
    rows = []
    try:
        time.sleep(3.5)
        rows = json.loads(pg.ev(CHECK))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    inline = [r for r in rows if r.get('kind') == 'inline']
    bad = [r for r in inline if not r.get('ok')]
    print('script 块总数 %d（内联 %d / 外链 %d）'
          % (len(rows), len(inline), len(rows) - len(inline)))
    # ══ 假绿灯闸门 ══
    # 拿不到页面时 `rows` 为空 ⇒ `bad` 也为空 ⇒ 旧代码直接报"全部通过"。
    # 2026-11-13 实测踩到：8778 没起，本脚本仍然 exit 0 报通过。
    # 判据必须落在"真的读到了 script 块"这个载荷上，而不是"没有坏块"。
    if len(inline) < EXPECTED_MIN_INLINE:
        print('\n[FAIL] 只读到 %d 个内联块（期望 ≥%d）—— 页面没拿到或读取失败，'
              '不能据此判定语法正确' % (len(inline), EXPECTED_MIN_INLINE))
        print('结论: 读取失败（不是语法通过）')
        return 2
    if bad:
        for b in bad:
            print('  ⛔ 块#%s  %r' % (b.get('i'), b.get('head')))
            print('     错误: %s' % b.get('err'))
        print('\n[FAIL] %d 个内联块语法错误' % len(bad))
        rc = 1
    else:
        print('  ✅ 全部内联块编译通过')
        rc = 0

    if a.out:
        json.dump({'bad': bad, 'rows': rows}, open(a.out, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('→ %s' % a.out)
    print('结论: %s' % ('语法全部通过' if rc == 0 else '存在语法错误'))
    return rc


if __name__ == '__main__':
    sys.exit(main())