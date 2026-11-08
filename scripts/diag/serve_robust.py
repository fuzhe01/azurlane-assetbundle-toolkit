#!/usr/bin/env python3
"""S749 健壮 HTTP 服务器：捕获 ConnectionResetError，**绝不因客户端断连而退出**。

## 🔴 决定性根因（服务器日志实测）
```
Exception occurred during processing of request from ('127.0.0.1', 49728)
ConnectionResetError: [WinError 10054] 远程主机强迫关闭了一个现有的连接
  File "http/server.py", line 976, in copyfile
    shutil.copyfileobj(source, outputfile)
  File "socketserver.py", line 842, in write
    self._sock.sendall(b)
⇒ Chrome 传大文件（38MB motion_curve_sets.json）时断连
⇒ 裸 `python -m http.server` 未捕获 ⇒ **进程退出** ⇒ 后续步骤全部 chrome-error
⇒ **这才是 WF-16 间歇中断的真正根因**（不是单线程！）
```

## 而项目自己的 `_gallery_server.py` **已经有**这个处理
```
L171  daemon_threads = True
L173  def handle_error(self, request, client_address)
L185      if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, ...
L188      super().handle_error(request, client_address)   # 其它异常才上报
⇒ 所以正确做法是**用它**，而不是裸 `python -m http.server`
```

## 本脚本
```
复用 `_gallery_server.py` 的 handle_error 语义，在指定端口起一份健壮服务器：
  · daemon_threads = True（主线程退出时线程不阻塞）
  · handle_error 里忽略 ConnectionReset/Aborted/BrokenPipe
  · allow_reuse_address
⇒ 用法：python scripts/diag/serve_robust.py 8778
```
"""
import http.server
import os
import socket
import socketserver
import sys
import threading

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
SERVE_ROOT = os.path.join(ROOT, 'Output')

# 与项目 _gallery_server.py 的白名单一致（S749：只忽略"客户端走了"，其余照报）
IGNORE = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


class RobustHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass                      # 静默（WF-16 跑 19 步时日志会撑爆）

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except IGNORE:
            self.close_connection = True
        except Exception as e:
            sys.stderr.write('[serve_robust] req-err %s: %s\n'
                             % (type(e).__name__, str(e)[:100]))
            self.close_connection = True


class RobustServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, IGNORE):
            return                # 客户端主动断连 ⇒ **不算错误，不退出**
        super().handle_error(request, client_address)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8778
    root = sys.argv[2] if len(sys.argv) > 2 else SERVE_ROOT
    handler = lambda *a, **kw: RobustHandler(  # noqa: E731
        *a, directory=root, **kw)
    srv = RobustServer(('127.0.0.1', port), handler)
    print('[serve_robust] %s  ->  %s' % ('http://127.0.0.1:%d' % port, root),
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == '__main__':
    main()
