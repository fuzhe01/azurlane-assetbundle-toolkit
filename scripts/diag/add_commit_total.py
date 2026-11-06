#!/usr/bin/env python3
"""加 `__l2CommitTotal` 计数器 —— 判「多余写率」的分母。

## 为什么需要
```
现有 `__l2SkipRedundant` 只数**跳过**的次数，没有**总决策数**的分母
⇒ 无法算「多余写率」
⇒ 阶段 1.4（门读参数 target 不读 core）是否必要，就取决于这个比率
```

## 判据（加上之后必须能算）
```
多余写率 = __l2SkipRedundant / __l2CommitTotal
修前基线（§306 实测）：92.3%（idle9 下 144/156）
修后目标（§305 立）：  < 5%
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = """            try{
              const _want0=c.val;"""

NEW = """            /* 🔴 2026-11-06（§315）**总决策计数**（分母）
               ## 为什么加这一行
               ```
               `__l2SkipRedundant` 只数「跳过」，没有分母 ⇒ 算不出「多余写率」
               ⇒ 阶段 1.4（门读参数 target vs 读 core）是否必要，就看这个比率
               ⇒ 修前基线 §306 实测 92.3%（idle9 下 144/156）
               ```
               ⚠️ 计数器必须在**每次进入决策**时 +1（不管最后写还是跳），
                  否则分母偏小、比率虚高（本项目 §303 已经踩过「仪器算错当事实」） */
            try{ window.__l2CommitTotal=(window.__l2CommitTotal||0)+1; }catch(e){}
            try{
              const _want0=c.val;"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2CommitTotal' in text:
        print('⊘ 已存在')
        return 0
    if OLD not in text:
        print('✗ 找不到锚点')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已加  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())