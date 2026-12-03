# PyInstaller build spec: one folder (dist/PyPOS) containing two programs that share libraries:
#   PyPOS-Service.exe  - Windows service (API + web UI server)
#   PyPOS.exe          - desktop window
# Built by scripts/build.ps1:  pyinstaller --noconfirm pypos.spec
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ICON = "../assets/pypos.ico"
datas = [("frontend_dist", "frontend_dist"), (ICON, ".")]
hidden = collect_submodules("uvicorn") + collect_submodules("app") + ["server"]
if sys.platform == "win32":
    hidden += ["win32timezone", "win32serviceutil", "servicemanager"]

svc = Analysis(["windows_service.py"], pathex=["."], datas=datas, hiddenimports=hidden)
desk = Analysis(
    ["desktop.py"], pathex=["."], datas=datas + collect_data_files("webview"),
    hiddenimports=hidden + collect_submodules("webview"),
)

svc_exe = EXE(
    PYZ(svc.pure), svc.scripts, [], exclude_binaries=True,
    name="PyPOS-Service", console=True, icon=ICON,
)
desk_exe = EXE(
    PYZ(desk.pure), desk.scripts, [], exclude_binaries=True,
    name="PyPOS", console=False, icon=ICON,
)
COLLECT(svc_exe, svc.binaries, svc.datas, desk_exe, desk.binaries, desk.datas, name="PyPOS")
