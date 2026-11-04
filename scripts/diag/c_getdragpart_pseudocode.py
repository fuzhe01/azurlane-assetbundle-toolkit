#!/usr/bin/env python3
"""把 GetDragPart 的反汇编翻成伪代码，并用可见字段偏移核对每一步。

## 为什么要这一步
反汇编能看出「调用了什么」，但「操作的是哪个字段」要靠偏移对齐。
Live2dChar 的字段偏移在 dump.cs 里是明写的，可以逐条证死。

## 字段表（dump.cs:58574-58605）
  0x88 tgtCamera          Camera
  0x98 raycaster          CubismRaycaster
  0xb8 DragParts          string[]
  0xd0 hitResults         CubismRaycastHit[]
  0xd8 touchParts         string[]

用法:
  py -3 scripts/diag/c_getdragpart_pseudocode.py
"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DUMP = ROOT + r'\.diag\sharecfg_re\dump\dump.cs'

FIELDS = {
    0x88: 'tgtCamera (Camera)',
    0x98: 'raycaster (CubismRaycaster)',
    0xb8: 'DragParts (string[])',
    0xd0: 'hitResults (CubismRaycastHit[])',
    0xd8: 'touchParts (string[])',
}


def main():
    # 反汇编 GetDragPart
    r = subprocess.run([sys.executable, ROOT + r'\tools\sharecfg_re\08_disasm_method.py',
                        'Live2dChar.GetDragPart', '--count', '200'],
                       capture_output=True, text=True, encoding='utf-8', errors='ignore')
    lines = [l for l in r.stdout.split('\n') if '<' in l or '[' in l]

    print('=' * 90)
    print('GetDragPart() 反汇编 → 伪代码')
    print('=' * 90)
    print()

    # 提取关键指令
    calls = []
    for l in r.stdout.split('\n'):
        m = re.search(r'0x0([0-9A-Fa-f]+)\s+(?:[0-9a-f ]+)\s+call\s+0x[0-9a-f]+\s+<(.+?)>', l)
        if m:
            calls.append((m.group(1), m.group(2)))

    print('【1】调用序列（按地址顺序）')
    for addr, name in calls:
        print(f'  {addr}  →  {name}')

    print()
    print('【2】字段访问（this 指针在 r14）')
    print(f'  {"偏移":<10}{"字段":<34}出现处')
    print('  ' + '-' * 74)
    for off, nm in sorted(FIELDS.items()):
        pat = f'r14 + 0x{off:x}]'
        n = r.stdout.count(pat)
        print(f'  0x{off:<8x}{nm:<34}{n} 次')
        for l in r.stdout.split('\n'):
            if pat in l:
                print(f'      {l.strip()[:88]}')

    print()
    print('=' * 90)
    print('【3】伪代码重建')
    print('=' * 90)
    print('''
int GetDragPart() {
    // 0x3B83493-0x3B834CC：静态初始化检查（.cctor 已跑过就跳过）
    //   4 个 lea/call 是懒初始化 4 个类型元数据

    Camera cam = this.tgtCamera;                       // [r14+0x88]
    Vector3 mouse = Input.get_mousePosition();         // call Input.get_mousePosition
    if (cam == null) return 0;                         // je 0x3b83647 → 返回 r13d(=0)

    Ray ray = Camera.ScreenPointToRay(cam, mouse);     // call Camera.ScreenPointToRay#3
                                                       //   结果 16 字节(Ray)存栈上

    CubismRaycaster rc = this.raycaster;               // [r14+0x98]
    if (rc == null) return 0;

    // ★ 核心：用 CubismRaycaster 对 ray 做射线投射
    int hitCount = CubismRaycaster.Raycast(rc, ray, 0);  // call Raycast#2
    if (hitCount <= 0) return 0;                        // jle 0x3b83635

    // 遍历命中结果，逐个查它在 DragParts 里的下标
    int result = 0;                    // r13d
    for (int i = 0; i < hitCount; i++) {               // r15d 是循环变量
        CubismRaycastHit[] hits = this.hitResults;     // [r14+0xd0]
        if (hits == null) return 0;
        if (i >= hits.Length) break/throw;             // cmp r15d,[rax+0x18] 数组长度
        CubismRaycastHit hit = hits[i];                // lea rcx,[rcx+rcx*4]; [rax+rcx*8+0x20]
                                                       //   stride=0x28（5*8），数据从+0x20
        if (hit.Drawable == null) return 0;
        string name = hit.Drawable.name;               // call Object.get_name

        // 用 lambda <GetDragPart>b__0 做查找
        //   DisplayClass47_0 { public string name; }  ← 闭包捕获的字段
        var closure = new DisplayClass47_0();
        closure.name = name;
        int idx = Array.FindIndex(this.DragParts, closure.<GetDragPart>b__0);
                                                       // [r14+0xb8] = DragParts
                                                       // call 0x4361401 = FindIndex

        // ★★ 关键：取最大值，且 -1 被跳过
        if (idx >= 0) {                                // test eax,eax; cmovns
            int v = idx + 1;                           // lea ecx,[rax+1]  → 1-based！
            if (result > v) v = result;                // cmovg
            result = v;                                // r13d = max(result, idx+1)
        }
        // idx == -1（这个 drawable 不在 DragParts 里）⇒ 完全忽略
    }
    return result;
}
''')

    print('=' * 90)
    print('【4】三个决定性结论')
    print('=' * 90)
    print('''
## 结论 1：命中是**相机射线**，不是几何求交

```
Input.mousePosition → Camera.ScreenPointToRay(tgtCamera) → CubismRaycaster.Raycast
```
⇒ 游戏从**相机**沿鼠标位置发射一条射线，与模型的 **mesh** 做真实 3D 求交。
⇒ 这和 Cubism 画布坐标 / 顶点包围盒**完全不是一个层级**。
⇒ 这就是为什么今天我们做的任何几何判据（`vis`/`opacity`/画布求交）都不可能对。

## 结论 2：返回值是 **1-based 下标 + 取最大值**

```asm
lea  ecx, [rax + 1]        ; idx + 1
cmp  r13d, ecx
cmovg ecx, r13d            ; if (result > v) v = result
test eax, eax
cmovns r13d, ecx           ; if (idx >= 0) result = v
```
⇒ 命中多个时，返回**下标最大的那个**（`DragParts` 里**靠后**的优先）。
⇒ `idx == -1`（不在注册列表）被跳过，不参与。

⚠️ 这与我们实现的「随机 + `_lastHit` 排除」不同 —— 游戏是**确定性的：下标最大者胜**。

## 结论 3：`DragParts` 的顺序决定优先级

`live2d.lua:486-488` 先插标准三区（Head/Body/Special），再按 `shipL2dId` 追加。
⇒ 三区下标最小（1,2,3）⇒ **重叠时永远输给后注册的换装区**。
⇒ 这与「判定区注册顺序 = 优先级」的推断**方向相反**：不是先注册优先，是**后注册优先**（下标大者胜）。
''')


if __name__ == '__main__':
    sys.exit(main())
