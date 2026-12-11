"""集中 gallery 配置（audit-port-migration 方案）。

## 用途
探针统一从这里读端口/URL，避免 310 个文件各自写死。
优先级：GALLERY_BASE / GALLERY_URL > GALLERY_PORT > 默认 8777

## 环境事实（2026-12-10 实测）
8777 是唯一在监听的 gallery 端口；8778 无服务。
"""
import os

PORT = int(os.environ.get('GALLERY_PORT', '8777'))
BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:%d/gallery_v2' % PORT)
URL = os.environ.get('GALLERY_URL', BASE + '/index.html')


def ship_url(ship, **params):
    """构造 ?ship=... 的 URL，params 追加查询串。"""
    q = ['ship=' + str(ship)]
    for k, v in params.items():
        q.append('%s=%s' % (k, v))
    return BASE + '/index.html?' + '&'.join(q)


if __name__ == '__main__':
    print('PORT=%d\nBASE=%s\nURL=%s' % (PORT, BASE, URL))