# MotoParts POS

An offline-first point-of-sale and stock manager for motorcycle parts shops. The app runs on the shop computer, stores its database locally, and opens its interface in the browser.

## Features

- Search inventory by part number, part name, barcode, and bike model. USB barcode scanners that type into the search field and send Enter work as keyboard input.
- Checkout with automatic stock deductions and print-ready 80 mm thermal receipts.
- Low-stock alerts based on each part's configurable threshold.
- Supplier goods received notes (GRNs) that update inventory and record supplier, quantity, and cost.
- Customer credit balances and payment recording.
- Separate owner and cashier accounts. The first launch guides you through creating the owner; the owner can create further owner or cashier accounts.
- SQLite persistence and automatic daily database backups.
- Windows installer build support.

## Run from source

Requires Python 3.10 or later. No runtime packages are needed.

```sh
python pos_system.py
```

Open `http://127.0.0.1:8765/` if the browser does not open automatically. On first run, create the owner account using a strong password of at least 10 characters. Keep the computer running for scheduled backups; a backup is also taken each time the app starts.

The database and backups are stored under `%LOCALAPPDATA%\\MotoPartsPOS` on Windows or `~/.motoparts-pos` on other platforms. Set `POS_DATA_DIR` to use another local folder. Daily backups are named `motoparts-YYYY-MM-DD.sqlite3`.

## Build the Windows installer

On a Windows build machine, install Python 3.10+, Inno Setup 6, and ensure `ISCC.exe` is on `PATH`. Then run:

```powershell
.\build_windows.ps1
```

The script installs the pinned build-only PyInstaller dependency, creates `dist\\MotoPartsPOS.exe`, and produces `dist\\MotoPartsPOS-Setup.exe`. The installed app stores its data separately from the program files, so uninstalling or upgrading the app does not remove shop data.

## Checks

Run the business-logic tests with:

```sh
python -m unittest discover -s tests -v
```
