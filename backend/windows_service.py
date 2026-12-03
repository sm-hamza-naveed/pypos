"""Windows Service host for the PyPOS server.

Run from an *Administrator* prompt:

    python windows_service.py install      # register (set to auto-start with --startup auto)
    python windows_service.py --startup auto install
    python windows_service.py start
    python windows_service.py stop
    python windows_service.py remove

When frozen with PyInstaller (PyPOS-Service.exe) the same commands work:

    PyPOS-Service.exe --startup auto install
    PyPOS-Service.exe start

The service runs as LocalSystem by default, so data lives in %PROGRAMDATA%\\PyPOS
(database, logs, secret key, optional config.env).
"""
from __future__ import annotations

import os
import sys
import time

import servicemanager  # type: ignore[import-not-found]
import win32event  # type: ignore[import-not-found]
import win32service  # type: ignore[import-not-found]
import win32serviceutil  # type: ignore[import-not-found]

# Make "app" importable when run as a script from another working directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class PyPOSService(win32serviceutil.ServiceFramework):
    _svc_name_ = "PyPOS"
    _svc_display_name_ = "PyPOS Point of Sale Server"
    _svc_description_ = "Serves the PyPOS API and web UI (sales, returns, purchases, inventory)."

    def __init__(self, args):
        super().__init__(args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        self.server = None

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        if self.server is not None:
            self.server.should_exit = True
        win32event.SetEvent(self.stop_event)

    def SvcDoRun(self):
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE, servicemanager.PYS_SERVICE_STARTED, (self._svc_name_, "")
        )
        try:
            import server as pos_server

            pos_server.setup_logging()
            self.server, thread = pos_server.run_in_thread()
            self.ReportServiceStatus(win32service.SERVICE_RUNNING)
            while True:
                rc = win32event.WaitForSingleObject(self.stop_event, 1000)
                if rc == win32event.WAIT_OBJECT_0 or not thread.is_alive():
                    break
            self.server.should_exit = True
            thread.join(timeout=15)
        except Exception as exc:  # pragma: no cover - logged to the Windows event log
            servicemanager.LogErrorMsg(f"PyPOS service crashed: {exc!r}")
            time.sleep(1)
            raise
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE, servicemanager.PYS_SERVICE_STOPPED, (self._svc_name_, "")
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        # Started by the Service Control Manager (frozen exe path)
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(PyPOSService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        win32serviceutil.HandleCommandLine(PyPOSService)
