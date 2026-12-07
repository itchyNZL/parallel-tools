# BreakLine tool loader. Paste this into the BreakLine tool's script (Plug-in Manager > Edit Script).
# It finds the "Break Line Tool" folder next to the .vso (user or workgroup Plug-ins) and runs
# break_line_tool.py from it, reloading the module only when the file has changed.
# A vectorworks_tools_dev.txt file in the user data folder points it at a development copy.
import os
import sys
import importlib
import vs


DEV_FILE = 'vectorworks_tools_dev.txt'


def _dev_folder():
    # Dev switch: a file named vectorworks_tools_dev.txt in this Vectorworks version's user
    # data folder (or its Plug-ins folder) holding the path of the development Plug-ins
    # folder makes this machine load the code from there instead of the office copy.
    # Only the developer's machine has the file; everyone else is unaffected.
    try:
        base = str(vs.GetFolderPath(-2)).rstrip('\\/')
    except Exception:
        return None
    for d in (os.path.dirname(base), base):
        f = os.path.join(d, DEV_FILE)
        if not os.path.isfile(f):
            continue
        try:
            with open(f, encoding='utf-8-sig') as fh:
                root = fh.readline().strip().strip('"')
        except Exception:
            return None
        cand = os.path.join(root, 'Break Line Tool')
        if os.path.isfile(os.path.join(cand, 'break_line_tool.py')):
            return cand
    return None


def _plugin_folder():
    roots = []
    for name in ('BreakLine.vst', 'Breakline.vst', 'Break Line Tool.vso', 'BreakLine Tool.vso', 'break_line_tool.py'):
        ok, path = vs.FindFileInPluginFolder(name)
        if ok and path:
            roots.append(os.path.dirname(path))
    roots += list(sys.path)
    for code in (-2, 2):
        try:
            roots.append(vs.GetFolderPath(code))
        except Exception:
            pass
    for root in roots:
        for cand in (os.path.join(str(root), 'Break Line Tool'), str(root)):
            if os.path.isfile(os.path.join(cand, 'break_line_tool.py')):
                return cand
    return None


def _run():
    tt = sys.modules.get('break_line_tool')
    if tt is None:
        folder = _dev_folder() or _plugin_folder()
        if folder is None:
            vs.AlrtDialog('Break Line Tool: cannot find the "Break Line Tool" folder (with break_line_tool.py) '
                          'next to Break Line Tool.vso.')
            return
        if folder not in sys.path:
            sys.path.insert(0, folder)
        import break_line_tool as tt
        tt._loaded_mtime = os.path.getmtime(tt.__file__)
    else:
        # Reload only when break_line_tool.py has been edited since it was loaded.
        mtime = os.path.getmtime(tt.__file__)
        if mtime != getattr(tt, '_loaded_mtime', None):
            # Vectorworks can reset sys.path between runs: put the module's
            # folder back first, or reload cannot find it.
            folder = os.path.dirname(tt.__file__)
            if folder not in sys.path:
                sys.path.insert(0, folder)
            try:
                tt = importlib.reload(tt)
            except Exception:
                # Reload can break inside Vectorworks ("name 'sys' is not defined" in
                # importlib, 2026-12-06): run the file into the loaded module instead
                with open(tt.__file__, encoding='utf-8-sig') as fh:
                    exec(compile(fh.read(), tt.__file__, 'exec'), tt.__dict__)
            tt._loaded_mtime = mtime
    tt.run_tool()


_run()
