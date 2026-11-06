#!/usr/bin/env python3
"""§382 修性能：`initOpt` 里的无条件「预热」导致**首页白付 11.2MB**。

## 决定性证据（拦 fetch 抓栈，§381）
```
skin_voice.json  5.5MB  ← initOpt (index.html:12254)
skin_words.json  5.9MB  ← initOpt (index.html:12254)
⇒ 合计 **11.2MB / 914ms 加载**
而纯首页（无 ?ship=）只显示 170 张卡片，**根本不需要这两张表**
```

## 产品自己的注释（L12254）
```js
loadVoiceMap(); loadWords();   // 预热两张表：首开皮肤时不必等两次 fetch
```
**⇒ 设计意图是"首开皮肤更快"，代价是**每个访客无条件付 11.2MB**。**

## 修法（保留预热收益，去掉首页代价）
```
改成「**进详情页时**才预热」：
  · 首页：不加载
  · `?ship=` 或点卡片进详情：立即预热（原收益不变）
⇒ 用现有的 `openShip` 作为触发点（它一定会被调用，且只在进详情时）
```

## 判据（必须有区分力）
```
修后：
  · 纯首页（无 ?ship=）  : skin_words/skin_voice = **0 KB**，总资源 < 200KB
  · 带 ?ship=kubo_2      : 两表**仍然加载**（预热收益保住）
⇒ 两条同时成立才算修好（只看第一条会被「干脆删掉预热」骗过）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = "loadVoiceMap(); loadWords();   // 预热两张表：首开皮肤时不必等两次 fetch"

NEW = """/* 🔴 2026-11-07（§382）**去掉首页无条件预热** —— 它让每个访客白付 11.2MB
       ## 缺陷（拦 fetch 抓栈实测）
       ```
       skin_voice.json  5.5MB  ← initOpt (本处)
       skin_words.json  5.9MB  ← initOpt (本处)
       ⇒ 合计 **11.2MB / 914ms**
       而**纯首页（无 ?ship=）只显示 170 张卡片，根本不需要这两张表**
       ```
       ## 原设计意图（本行原来的注释）
       ```
       「预热两张表：首开皮肤时不必等两次 fetch」
       ⇒ 收益是"首开详情快几百毫秒"，代价是**每个访客无条件付 11.2MB**
       ⇒ 收益/代价完全倒挂（首页是绝大多数访客的唯一页面）
       ```
       ## 修法：改成「进详情页时才预热」
       ```
       由 `openShip` 触发（它只在进详情时被调用，且一定被调用）
       ⇒ 首页：**0 KB**
       ⇒ 进详情：立即预热，原收益不变
       ```
       ⚠️ 不要"干脆删掉预热"：那会让首开详情多等两次 fetch（退回到原问题）。
       ⚠️ 也不要"改成 idle 回调预热"：`requestIdleCallback` 在首页照样会跑，
          仍然付 11.2MB，只是延后。 */

    /* 预热入口：只在**进详情页**时调用（openShip 里调 `window.__l2WarmVoice`） */
    window.__l2WarmVoice=function(){
      try{ if(window.__l2WarmVoiceDone) return; window.__l2WarmVoiceDone=1; }catch(e){}
      try{ loadVoiceMap(); loadWords(); }catch(e){}
    };
    /* 若本页就是带 `?ship=` 直达详情 ⇒ 立即预热（等同用户已进详情） */
    try{
      if(new URLSearchParams(location.search).get('ship')) window.__l2WarmVoice();
    }catch(e){}
"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2WarmVoice' in text:
        print('⊘ 已改')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(OLD)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1
    text = text.replace(OLD, NEW.replace('\n', '\r\n'), 1)

    # 在 openShip 里挂预热调用
    OLD2 = "function openShip(s){"
    if OLD2 in text:
        # 找到函数体的第一行（`try{` 后面）
        idx = text.index(OLD2)
        # 找该函数体开头 20 个字符内的第一个 `{` 之后换行
        nl_pos = text.index('\r\n', idx) if '\r\n' in text[idx:idx + 200] else text.index('\n', idx)
        ins = ('\r\n' if '\r\n' in text[idx:idx + 200] else '\n') + \
              "  /* §382：进详情页才预热语音两表（首页不付 11.2MB） */\r\n" + \
              "  try{ window.__l2WarmVoice&&window.__l2WarmVoice(); }catch(e){}\r\n" if '\r\n' in text[idx:idx + 200] else \
              "  /* §382：进详情页才预热语音两表（首页不付 11.2MB） */\n" + \
              "  try{ window.__l2WarmVoice&&window.__l2WarmVoice(); }catch(e){}\n"
        text = text[:nl_pos + len(ins.split('\r\n')[0]) if '\r\n' in ins else nl_pos + 1] + ins + text[nl_pos + (2 if '\r\n' in ins else 1):]
        print('✅ 已在 openShip 挂预热')
    else:
        print('⚠️ 没找到 openShip，需手工挂预热调用')

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())