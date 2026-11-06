# S401b restore crosscheck's except and target the correct one inside the --all loop
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # ① 还原被改坏的 crosscheck except（L687-691 这一段要恢复成原来的 except Exception）
    si = None
    for i, l in enumerate(lines):
        if l.strip().startswith('except (Exception, SystemExit) as e:') and i < 700:
            si = i
            break
    if si is not None:
        # 找到该段结束（fail.append 那一行）
        ei = si
        while ei < len(lines) and 'fail.append((m, str(e)' not in lines[ei]:
            ei += 1
        print('restore crosscheck except L%d~L%d' % (si + 1, ei + 1))
        lines[si:ei + 1] = ['        except Exception as e:  # noqa: BLE001']

    # ② 目标：--all 循环里的 except（在 for m in models: 之后）
    loop_at = None
    for i, l in enumerate(lines):
        if 'for m in models:' in l:
            loop_at = i
            break
    if loop_at is None:
        print('FAIL: cannot find `for m in models:`')
        return 1
    tgt = None
    for k in range(loop_at, min(loop_at + 20, len(lines))):
        if 'except Exception as e:' in lines[k]:
            tgt = k
            break
    if tgt is None:
        print('FAIL: cannot find loop except')
        return 1
    print('patch loop except at L%d' % (tgt + 1))
    lines[tgt] = '        except (Exception, SystemExit) as e:  # noqa: BLE001'
    # 其后一行改成更稳的取值
    if 'fail.append((m, str(e)' in lines[tgt + 1]:
        lines[tgt + 1] = '            fail.append((m, str(e)[:90] or e.__class__.__name__))'

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())