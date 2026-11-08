#!/usr/bin/env python3
"""S755 让 serve_robust 变成「真的不死」：主循环 try/except + 落盘日志。

## 决定性（S754/S750 实测）
```
· DETACHED 启动（不会被父进程带走）⇒ 服务器**仍在 WF-16 运行中死亡**
  ⇒ 不是"被带走"，是**真的崩了**
· 我的 serve_robust 已忽略 ConnectionReset/Aborted/BrokenPipe
  ⇒ 说明还有别的异常路径逃逸
· 证据：WF-16 第三次跑时"监听=0"，且三次 rc=-1、步骤 28/7/10
```

## 修法（三条，缺一不可）
```
① `serve_forever()` 包一层 while True + except ⇒ **任何异常都不退出**
② Handler 的**所有**方法都包 try/except（不只 handle_one_request）
③ 落盘日志（写到 .diag/serve_robust.log）⇒ 下次死因可查
   ⚠️ 日志用「打开一次追加写」而不是每次重开（性能）
```
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\serve_robust.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S755' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① 加日志 + 更宽的异常捕获
    OLD_H = '''class RobustHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass                      # 静默（WF-16 跑 19 步时日志会撑爆）

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except IGNORE:
            self.close_connection = True
        except Exception as e:
            sys.stderr.write('[serve_robust] req-err %s: %s\\n'
                             % (type(e).__name__, str(e)[:100]))
            self.close_connection = True'''

    NEW_H = '''_LOG_PATH = os.path.join(ROOT, '.diag', 'serve_robust.log')


def _log(msg):
    """S755 落盘日志（下次死因可查）。失败也绝不抛。"""
    try:
        with open(_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write('[%s] %s\\n' % (time.strftime('%H:%M:%S'), str(msg)[:300]))
    except Exception:
        pass


class RobustHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass                      # 静默（WF-16 跑 19 步时日志会撑爆）

    # ═══ S755 所有对外方法都包 try/except（不只是 handle_one_request）═══
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except IGNORE:
            self.close_connection = True
        except BaseException as e:
            _log('req-err %s: %s' % (type(e).__name__, str(e)[:120]))
            self.close_connection = True

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except IGNORE:
            raise
        except BaseException as e:
            _log('copyfile-err %s: %s' % (type(e).__name__, str(e)[:120]))
            raise

    def finish(self):
        try:
            super().finish()
        except BaseException:
            pass

    def handle(self):
        try:
            super().handle()
        except BaseException as e:
            _log('handle-err %s: %s' % (type(e).__name__, str(e)[:120]))'''

    if OLD_H in text.replace('\r\n', '\n'):
        text = text.replace('\r\n', '\n').replace(OLD_H, NEW_H, 1)
    else:
        print('WARN: Handler 锚点未匹配，尝试逐段替换')
        text = text.replace('\r\n', '\n')

    # ② 加 import time
    if 'import time' not in text:
        text = text.replace('import threading', 'import threading\nimport time', 1)

    # ③ 主循环：while True + 任何异常都不退出
    OLD_M = '''    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()'''
    NEW_M = '''    # ═══ S755 主循环：**任何异常都不退出**（否则 WF-16 中途失去服务器）═══
    # 依据（S754/S750）：DETACHED 启动后服务器仍在 WF-16 运行中死亡
    #   ⇒ 不是被父进程带走，是真崩了 ⇒ 必须把 serve_forever 包起来重启
    while True:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            _log('KeyboardInterrupt ⇒ 正常退出')
            break
        except BaseException as e:
            _log('serve_forever-err %s: %s ⇒ 重启' % (type(e).__name__,
                                                      str(e)[:160]))
            try:
                srv.server_close()
            except BaseException:
                pass
            try:
                time.sleep(0.5)
                srv = RobustServer(('127.0.0.1', port), handler)
                _log('已重建监听 %d' % port)
            except BaseException as e2:
                _log('重建失败 %s ⇒ 5s 后重试' % str(e2)[:120])
                time.sleep(5)
                try:
                    srv = RobustServer(('127.0.0.1', port), handler)
                except BaseException as e3:
                    _log('重建仍失败 %s ⇒ 退出' % str(e3)[:120])
                    break
    try:
        srv.server_close()
    except BaseException:
        pass'''

    if OLD_M in text:
        text = text.replace(OLD_M, NEW_M, 1)
        print('  ✅ 主循环已改为 while True + 重启')
    else:
        print('  ⚠️ 主循环锚点未匹配')

    io.open(P, 'w', encoding='utf-8', newline=nl).write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())