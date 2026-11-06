#!/usr/bin/env python3
"""§366b 按行号改：无语音对照必须在 **voice/live2d 页** 找 `.vbox`，不在 painting 页。

## 缺陷（本轮实测）
```
原顺序：点 `painting` 标签 → 找 `.vbox` → 再点 `voice` 页
实测 index.json 的 `image` **264 个全空**
（根因 Output/Paintings_v2 / Spine_v2 / CG_v2 三目录都不存在）
⇒ painting 视图没有 barEl ⇒ mountSkinVoice 不被调用 ⇒ **`.vbox` 不存在**
⇒ 探针读到 box='(没有语音条)'、showsMute=false ⇒ 误判「无语音皮肤没显式标注」
```

## 修法
```
先点 `voice`（不依赖 paintings）→ 找 `.vbox`
voice 不可用则退 `live2d` 页（mountSkinVoice 三视图共用，也该有）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\talk_verify.py'

NEW = [
    "  const tabs=[...document.querySelectorAll('#mTabs .tab')];",
    "  /* 🔴 2026-11-07（§366）**必须在 voice/live2d 页找 `.vbox`，不能在 painting 页**",
    "     ## 缺陷（本轮实测）",
    "     ```",
    "     原顺序：点 painting 标签 → 找 .vbox → 再点 voice 页",
    "     实测 index.json 的 `image` **264 个全空**",
    "     （根因：Output/Paintings_v2 / Spine_v2 / CG_v2 三目录都不存在）",
    "     ⇒ painting 视图没有 barEl ⇒ mountSkinVoice 不被调用 ⇒ **.vbox 不存在**",
    "     ⇒ 探针读到 box='(没有语音条)'、showsMute=false ⇒ 误判「无语音皮肤没显式标注」",
    "     ```",
    "     ## 修法",
    "     ```",
    "     先点 voice（不依赖 paintings）→ 找 .vbox；不可用则退 live2d 页",
    "     （mountSkinVoice 三视图共用，live2d 页也该有 .vbox）",
    "     ``` */",
    "  const vtE=tabs.find(x=>x.dataset.k==='voice');",
    "  const ltE=tabs.find(x=>x.dataset.k==='live2d');",
    "  const tryTab=(el)=>{ if(el && !el.classList.contains('dis')){ el.click(); return true; } return false; };",
    "  if(vtE && !vtE.classList.contains('dis')) tryTab(vtE);",
    "  else tryTab(ltE);",
    "  await t(1200);",
    "  let box=null;",
    "  for(let i=0;i<40;i++){ box=document.querySelector('.vbox'); if(box && box.textContent.trim()) break; await t(300); }",
    "  const vt=vtE;",
    "  let note='';",
    "  if(vt && !vt.classList.contains('dis')){ vt.click(); await t(1500);",
    "    note=(document.querySelector('.audwrap')||{}).textContent||''; }",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§366' in text and 'tryTab' in text:
        print('⊘ 已改')
        return 0
    lines = text.split('\n')
    si = ei = None
    for i, l in enumerate(lines):
        if "const pt=tabs.find(x=>x.dataset.k==='painting')" in l:
            si = i
            break
    if si is None:
        print('✗ 找不到 painting 点击行')
        return 1
    for k in range(si, min(si + 12, len(lines))):
        if "note: note.replace" in lines[k]:
            ei = k
            break
    if ei is None:
        print('✗ 找不到 return 行')
        return 1
    print(f'替换 L{si+1}~L{ei+1}（{ei-si+1} 行）')
    tail = '\r' if lines[si].endswith('\r') else ''
    lines[si:ei + 1] = [(s + tail) for s in NEW]

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改  md5 {before}→{md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())