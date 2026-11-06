# S401 fix build_behavior_spec.py --all: SystemExit is not caught by `except Exception`
# The whole-library loop aborted on the first model. Also add a multi-model dump mode.
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\build_behavior_spec.py'

OLD_EXCEPT = [
    "        except Exception as e:  # noqa: BLE001",
    "            fail.append((m, str(e)[:90]))",
]
NEW_EXCEPT = [
    "        except (Exception, SystemExit) as e:  # noqa: BLE001",
    "            # S401 SystemExit is NOT caught by `except Exception` - the first",
    "            # unfixable model aborted the whole-library loop (observed:",
    "            # \"ship_skin_template 里没有任何 skin 的 prefab == 'Aimierbeierding_2'\").",
    "            fail.append((m, str(e)[:90] or e.__class__.__name__))",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if 'except Exception as e:  # noqa: BLE001' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find except line')
        return 1
    print('replace L%d~L%d' % (si + 1, si + 2))
    lines[si:si + 2] = NEW_EXCEPT

    # 加 --dump-multi：把多个模型的 specs 合并写盘
    for i, l in enumerate(lines):
        if "'--all', action='store_true'" in l:
            lines.insert(i + 1, "    ap.add_argument('--dump-multi', type=int, default=0,")
            lines.insert(i + 2, "                    help='S401 dump N models merged into --out (cross-model spec)')")
            print('added --dump-multi')
            break

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())