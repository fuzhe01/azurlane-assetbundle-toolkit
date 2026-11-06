#!/usr/bin/env python3
"""§367b 按审核意见：把「已知限制」改成「显式环境跳过 + 每次打印缺口清单」。

## 审核的理由（我接受）
```
降级（记为已知限制）会让它在报告里消失
显式跳过会每次打印「painting 0 个 / spine 0 个，缺口原因：Paintings_v2 等三目录不存在」
⇒ 缺口永远可见，且不掩盖真回归
⇒ 尤其重要：以后有人重建 Paintings_v2 后，能立刻发现闸门变绿
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\talk_verify.py'


def main():
    t = io.open(P, encoding='utf-8', newline='').read()
    n = 0

    old1 = ("print('⏭️ [%s] 环境跳过：全库无「有 tap 语音 + 有正文」的 %s 皮肤'\n"
            "                          % (tab, tab))")
    new1 = ("print('⏭️ [%s] 环境跳过（缺口清单）：全库 0 个「有 tap 语音 + 有正文」的 %s 皮肤；'\n"
            "                          '根因 = Output/Paintings_v2 / Spine_v2 / CG_v2 三目录不存在'\n"
            "                          '（index.json 的 spine=0、image 264 个全空）；'\n"
            "                          '重建这三个目录后本判据会自动变绿' % (tab, tab))")
    if old1 in t:
        t = t.replace(old1, new1, 1)
        n += 1

    old2 = ("print('⏭️ [阴性对照] 已知限制：全库无「painting 皮肤 + 有音频 + 该槽位无正文」样本'\n"
            "                  '（Paintings_v2 数据缺口所致，见 §364）')")
    new2 = ("print('⏭️ [阴性对照] 环境跳过（缺口清单）：全库无「painting 皮肤 + 有音频 + 该槽位无正文」样本；'\n"
            "                  '根因 = Output/Paintings_v2 / Spine_v2 / CG_v2 三目录不存在（同 §364）；'\n"
            "                  '重建后可自动变绿')")
    if old2 in t:
        t = t.replace(old2, new2, 1)
        n += 1

    if n == 0:
        print('⊘ 无需改')
        return 0
    io.open(P, 'w', encoding='utf-8', newline='').write(t)
    print(f'✅ 已改 {n} 处缺口提示')
    return 0


if __name__ == '__main__':
    sys.exit(main())