# PyInstaller build spec: one folder (dist/PyPOS) containing two programs that share libraries:
#   PyPOS-Service.exe  - Windows service (API + web UI server)
#   PyPOS.exe          - desktop window
# Built by scripts/build.ps1:  pyinstaller --noconfirm pypos.spec
import importlib.util
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ICON = "../assets/pypos.ico"
datas = [("frontend_dist", "frontend_dist"), (ICON, ".")]
hidden = collect_submodules("uvicorn") + collect_submodules("app") + ["server"]
if sys.platform == "win32":
    hidden += ["win32timezone", "win32serviceutil", "servicemanager"]

# pywebview is not installed for the Windows 7 build (requirements-win7.txt): the UI then opens in a browser.
has_webview = importlib.util.find_spec("webview") is not None
svc = Analysis(["windows_service.py"], pathex=["."], datas=datas, hiddenimports=hidden)
desk = Analysis(
    ["desktop.py"], pathex=["."],
    datas=datas + (collect_data_files("webview") if has_webview else []),
    hiddenimports=hidden + (collect_submodules("webview") if has_webview else []),
    excludes=[] if has_webview else ["webview"],
)

svc_exe = EXE(
    PYZ(svc.pure), svc.scripts, [], exclude_binaries=True,
    name="PyPOS-Service", console=True, icon=ICON,
)
desk_exe = EXE(
    PYZ(desk.pure), desk.scripts, [], exclude_binaries=True,
    name="PyPOS", console=False, icon=ICON,
)
# Output folder: dist/PyPOS (Windows 10 build) or dist/PyPOS-win7 (set by build.ps1)
COLLECT(svc_exe, svc.binaries, svc.datas, desk_exe, desk.binaries, desk.datas,
        name=os.environ.get("PYPOS_DIST_NAME", "PyPOS"))
