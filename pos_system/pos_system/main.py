"""Entry point:  python main.py   (optionally:  --db path/to/pos.db  --no-demo)"""
import argparse
import os
import sys

from pos.database import connect, init_schema
from pos.services import POSService


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="Simple POS system")
    parser.add_argument("--db", default=os.path.join(here, "pos.db"), help="path to the SQLite database file")
    parser.add_argument("--no-demo", action="store_true", help="do not add demo products on first run")
    args = parser.parse_args()

    try:
        from pos.ui import App
    except ModuleNotFoundError as err:
        if "tkinter" in str(err):
            sys.exit("Tkinter is not installed. On Windows/macOS reinstall Python from python.org "
                     "(tick 'tcl/tk'); on Ubuntu/Debian run:  sudo apt install python3-tk")
        raise

    conn = connect(args.db)
    init_schema(conn, demo=not args.no_demo)
    try:
        App(POSService(conn)).mainloop()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
