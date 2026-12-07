# PyPOS – Point of Sale for Windows (Python + React)

## For the shop owner: install in 3 clicks

There are two setup files. Use the one that matches the computer:

| Windows version | Setup file |
|---|---|
| Windows 10 or 11 (64-bit) | `PyPOS-Setup-x.y.z.exe` |
| Windows 7 SP1, 8 or 8.1 (32- or 64-bit) | `PyPOS-Setup-x.y.z-win7.exe` |

On Windows 7, PyPOS opens in Chrome or Edge (or your default browser) instead of its own window. The Windows 7 setup checks that
two Windows updates are installed (KB2999226 and KB3063858) and tells you if one is missing. Windows 7 no longer gets security
updates, so move the till to Windows 10 or 11 when you can.

1. Double-click the setup file. Click *Yes* when Windows asks for permission.
2. Click **Next → Install → Finish**. If other computers in the shop should use this one as the till server, tick
   *"Let other computers/tills on this network use this PC"*.
3. PyPOS opens. Sign in as **admin / admin123**. A short **setup screen** asks for your shop name, currency
   and a new admin password. That's all.

PyPOS runs in the background as a Windows service. It starts automatically when the computer starts, even before anyone logs in,
and restarts itself if anything goes wrong. To use it, open the **PyPOS** icon on the desktop or in the Start menu.

* **Change shop name, currency, receipt text, tax number:** *Settings* (admin)
* **Backups:** made automatically every day. Last 30 kept in `C:\ProgramData\PyPOS\backups`. *Settings → Back up now / Download*.
* **Update:** run the newer `PyPOS-Setup` file. Your data is kept.
* **Uninstall:** *Windows Settings → Apps → PyPOS → Uninstall*. Your data stays in `C:\ProgramData\PyPOS`.

## Features

| Module | What it does |
|---|---|
| **POS / Sales** | Barcode scan or search, qty/price/line discount, bill discount, tax, cash/card/mobile/credit, change calculation, 80 mm receipt printing, hotkeys (F8 cash, F9 charge) |
| **Sales returns** | Look up an invoice and return some or all of the lines. The refund matches what the customer actually paid. Each line is restocked or written off as damaged. Over-returns are blocked. Return receipts. |
| **Purchases** | Receive goods from a supplier. Stock goes up, cost becomes the weighted average cost, the selling price can be updated, and the balance owed to the supplier is tracked. |
| **Inventory** | Stock levels, low-stock alerts, a stock ledger of every movement, manual adjustments that require a reason, valuation at cost and retail |
| **Inventory audit** | A stock take. Snapshot, count, see variances live, then complete to post the adjustments. Sales made while counting are not lost. Printable count sheet. |
| **Reports** | Sales, returns and net sales, COGS and gross profit, tax, discounts, payment methods, daily trend, top products |
| **Users & settings** | Roles: cashier / manager / admin. Shop details, currency, receipt footer, negative-stock rule and backups are all set in the app. |

---

## For developers

### Project layout

```
backend/              Python: FastAPI + SQLAlchemy + SQLite
  app/                  API code (routers/, models.py, services.py = stock ledger, settings_store.py, backup.py)
  server.py             run the server in a console              -> python server.py
  windows_service.py    the Windows service wrapper (pywin32)    -> becomes PyPOS-Service.exe
  desktop.py            the desktop window (pywebview; browser on Windows 7) -> becomes PyPOS.exe
  seed_demo.py          loads sample products for trying things  -> python seed_demo.py
  pypos.spec            PyInstaller recipe for the two .exe files
  requirements-win7.txt dependencies pinned for Python 3.8 (Windows 7 build)
  tests/                pytest suite
frontend/             React 19 + Vite UI (built into backend/frontend_dist and served by the Python server)
installer/PyPOS.iss   Inno Setup script -> PyPOS-Setup.exe (Windows 10/11) and PyPOS-Setup-win7.exe (/DWin7)
scripts/build.ps1     one command that builds everything into the installers
.github/workflows/    builds both installers automatically on GitHub (Windows runner)
assets/pypos.ico      app icon
```

### Run from source (any OS)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Linux/mac: source .venv/bin/activate
pip install -r requirements-dev.txt
python seed_demo.py               # optional demo data
python server.py                  # http://127.0.0.1:8765
pytest                            # run the tests
```
UI development with hot reload: `cd frontend && npm install && npm run dev` (http://localhost:5173). The dev server proxies `/api` to :8765.

### Build the installers

**On a Windows PC** with Node.js 20+ and these Pythons installed (the script installs Inno Setup automatically if it's missing):

* **Python 3.11+ (64-bit)** for the Windows 10/11 installer.
* **Python 3.8 (32-bit)** for the Windows 7 installer: the *Windows installer (32-bit)* from
  [python.org/downloads/release/python-3810](https://www.python.org/downloads/release/python-3810/). Python 3.8 is the last
  version that runs on Windows 7. The 32-bit build runs on both 32- and 64-bit Windows 7.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1                  # both installers
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Target win10    # only Windows 10/11
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Target win7     # only Windows 7/8/8.1
```
Output: `dist\PyPOS-Setup-<version>.exe` and `dist\PyPOS-Setup-<version>-win7.exe`. The version comes from `backend/app/__init__.py`.
The script finds Python 3.8 with `py -3.8-32`. To point it at a different install, pass `-Python38 C:\path\to\python.exe`.

Both builds use the same source code. Keep it **Python 3.8 compatible**: write `Optional[str]` and `List[int]` (from `typing`),
not `str | None` or `list[int]`, and avoid 3.9+ APIs such as `str.removeprefix`. The win7 build runs the test suite on 3.8, so a slip
fails the build. Both installers share the same app ID, data folder and service, so a PC upgraded from Windows 7 to 10 can switch
to the Windows 10 installer and keep its data.

**Without a Windows PC:** push the project to GitHub. The *Build Windows installer* workflow builds both setup files.
Download them from the workflow run's **Artifacts**. Pushing a tag such as `v1.1.0` attaches them to a GitHub Release.

### Configuration

* Shop settings (name, address, phone, tax number, currency, receipt footer, negative stock): stored in the database and
  edited in the app under **Settings**.
* Technical settings: `C:\ProgramData\PyPOS\config.env` (host/port), written by the installer. See `backend/config.env.example`.
* Data folder `C:\ProgramData\PyPOS\`: `pos.db` (database), `backups\`, `pos-server.log`, `secret.key`, `config.env`.

### Business rules

* Prices exclude tax. Tax is calculated per line after discounts. The bill discount is spread across lines in proportion to their amounts.
* Refunds use each line's effective paid price. Returning the remainder of a line refunds the exact remaining amount.
* Products are deactivated, never deleted. Stock only changes through sales, returns, purchases, adjustments and audits, and each of those writes to the ledger.
* Audit adjustment = counted − snapshot, applied to current stock. Uncounted lines are left unchanged.
