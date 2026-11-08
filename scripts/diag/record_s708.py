#!/usr/bin/env python3
"""S708 落地 S701-S707 的文档（含"块级 const"这条新教训）。"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')

LINES = [
    '',
    '## S701-S707. 根因补完 + 我自己引入的「块级 const」bug（2026-11-08）',
    '',
    '### 一、用户问「为什么判定区效果不对」—— 根因确认发现修复不完整',
    '',
    '#### S701 三条根因的当前状态',
    '',
    '```',
    '① 两条独立判定链：costumeHitV 8 处 / costumeHitAt 9 处 / hitAll 1 处 / hitAt 1 处',
    '   ⇒ 装扮按坐标扫、判定按几何扫，各自独立 ⇒ 跨区抢占',
    '',
    '② `actionFor(sk.key,...)` 恒 null：**仍用 sk.key 的调用点还有 5 处**',
    '   （我只修了主播放分支那一处）',
    '     L7272  (drawName)',
    '     L10796 (areaName)   ← 悬停/预览分支',
    '     L10876 (nm)         ← **pointerdown 的 down:1 分支（按下即播）**',
    '     L11536 (name)       ← clickArmed 的 deferMs 分支',
    '     L11744 (name)       ← 回退行（前一行已是出口优先）',
    '',
    '③ 静默失败：空 catch 共 **404 处**（onUp 作用域内 27 处）',
    '   ⇒ TypeError/ReferenceError 全被吞 ⇒ 症状 =「点了没反应」',
    '```',
    '',
    '#### 为什么长期没被发现（三条，缺一不可）',
    '',
    '```',
    '① **单模型验证**：错位型（TouchIdle7→touch_idle8）只在部分皮肤出现',
    '   改动后只测 1 个模型 ⇒ 抽不到（S672 做 6 模型才暴露）',
    '② **兜底掩盖**：TouchHead/Body/Special 走 `_std` 兜底（不依赖 ACTION_MAP）',
    '   ⇒ 根因② 对最常见的三点无影响 ⇒ 测不出',
    '③ **静默失败**：空 catch 吞掉异常 ⇒ 无报错无日志',
    '```',
    '',
    '### 二、S702 补完剩余 4 处 actionFor',
    '',
    '```',
    '统一口径：`__l2ActionFor` 出口优先（内部处理 sk.key）+ `actionFor(sk.key)` 回退',
    '⇒ 任何作用域都正确；L11744 是回退行，保持不变',
    '```',
    '',
    '### 三、🔴 S704→S707：我给「静默失败」加护栏，护栏自己引发了静默失败',
    '',
    '#### 现象',
    '',
    '```',
    'S704 加了 __l2ErrLog + window.onerror + unhandledrejection + 包装 pointerdown/pointerup',
    '⇒ 结果：click_fresh_coords 报「视口内并点击了 **0** 个」（此前 11 个）',
    '',
    'S705/S706 排查：',
    '  `l2wrap` 元素**完全不存在**（含 l2 的 id 为空数组），但模型在渲染',
    '  `__l2ErrLog` 是**空的** ⇒ 护栏没抓到自己的错误',
    '```',
    '',
    '#### S707 用 git stash 对照定位（falsification-first）',
    '',
    '```',
    '撤掉改动 ⇒ `l2wrap: EXISTS 1049x779`  ✅',
    '加回改动 ⇒ `l2wrap: NULL`              ❌',
    '⇒ **确认是我的改动破坏的**，不是环境',
    '```',
    '',
    '#### 根因（讽刺）',
    '',
    '```js',
    'try{',
    '  const _onDownW=_wrapL2(onDown,\'onDown\');   // ← **块级 const**',
    '  const _onUpW=_wrapL2(onUp,\'onUp\');',
    '}catch(e){}',
    '    wrap.addEventListener(\'pointerdown\',_onDownW);   // ← **块外引用**',
    '⇒ ReferenceError ⇒ 中断后续初始化 ⇒ l2wrap 不再创建',
    '```',
    '',
    '**我加护栏正是为防「空 catch 吞错」，结果护栏自己用空 catch 吞了自己的 ReferenceError。**',
    '',
    '#### 修法 + 验证',
    '',
    '```',
    'let _onDownW=onDown, _onUpW=onUp;',
    'try{ _onDownW=_wrapL2(...); _onUpW=_wrapL2(...); }catch(e){ 记录 }',
    '⇒ 包装失败也退回原函数，不中断初始化',
    '',
    '验证：l2wrap EXISTS 1049x779 / 15 个 l2 元素全就位',
    '      click_fresh_coords：11 个可点 / 播对 4 / 播错 0  ✅ 完全恢复',
    '```',
    '',
    '### 四、⇒ 判据（四条）',
    '',
    '```',
    '① **块级 `const`/`let` 声明在 `try{}` 内、使用在 `try{}` 外 ⇒ 必然 ReferenceError**',
    '   修法：声明提到块外 + `let` + **原值兜底**，让包装失败也不中断初始化',
    '   与本项目 §28.2（`const cb=null` 抛 TypeError）是**同族**：',
    '   都是「不可变绑定/块级作用域 + 空 catch 吞错」',
    '',
    '② **「页面元素凭空消失」类故障，第一判据是 `git stash` 对照**',
    '   撤掉改动 · 现象消失 ⇒ 自己的改动；现象仍在 ⇒ 环境/页面本身',
    '   ⇒ 比逐行读代码快得多（我 S705/S706 读了两轮才想到）',
    '',
    '③ **空 catch 是「症状伪装器」**：把「代码抛错」伪装成「功能没做」',
    '   排查方向会被完全带偏（我一度以为是产品逻辑问题、数据问题）',
    '   ⇒ 给关键路径加日志出口，是**结构性问题**不能靠"小心点"解决',
    '',
    '④ **加固护栏本身要有「不中断主流程」的设计**',
    '   我第一版护栏的失败模式：护栏出错 ⇒ 拖垮被测系统',
    '   ⇒ 判据：护栏必须「失败即降级」（退回原函数），绝不因护栏自身异常改变行为',
    '```',
    '',
]

def main():
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S701-S707' in t:
        print('已存在')
        return 0
    t = t.rstrip('\n') + '\n' + '\n'.join(LINES)
    io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('已追加 S701-S707')
    return 0


if __name__ == '__main__':
    sys.exit(main())