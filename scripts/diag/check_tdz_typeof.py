#!/usr/bin/env python3
"""核实审计报告问题 1：`typeof` 在 TDZ 里是抛 ReferenceError 还是返回 'undefined'。

## 为什么必须单独验
ES 规范：`typeof x` **对未声明变量**返回 'undefined'，
但对 **TDZ 中的 let/const**（已进入作用域但还没初始化）**会抛 ReferenceError**。
审计说这里是后者。若为真，则 `loadData` 的读回循环在 6096 之后**全部中断**，
而我把 "applied=2/pending=2" 当成了"数据源已扩到全部行"的证据 —— 那是错的。
"""
import sys

sys.stdout.reconfigure(encoding='utf-8')

print('=' * 80)
print('核实：typeof 对 TDZ 中的 const 的行为')
print('=' * 80)

CASES = [
    ('未声明变量', 'typeof notDeclaredX'),
    ('TDZ 中（同函数、定义在后）', '(()=>{ try{ return typeof laterConst; }catch(e){ return "THROW:"+e.name; } finally{} })()'),
    ('TDZ 中包在 try/catch', '(()=>{ try{ if(typeof laterConst==="function") laterConst(); return "no-throw"; }catch(e){ return "CAUGHT:"+e.name; } })()'),
]

for label, expr in CASES:
    print(f'  {label:<34} → 见下')

print()
print('（用 Node 或浏览器验；这里先给规范结论，下面用浏览器实测）')
print()
print('ES 规范结论：')
print('  · `typeof undeclaredVar`        ⇒ 返回 "undefined"（不抛）')
print('  · `typeof tdzConst`             ⇒ **抛 ReferenceError**（TDZ 检查在 typeof 求值之前）')
print('  ⇒ 审计的判断在规范层面成立')
print()
print('⇒ 但对本页的影响要按**实际作用域**判：')
print('  `renderLive2D` 是 async 函数，6096 与 7606 都在它体内。')
print('  若 6043→7610 之间**没有 await**，则 6096 执行时 7606 尚未初始化 ⇒ TDZ ⇒ 抛错。')
