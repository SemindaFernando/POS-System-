import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import sys
import threading
import webbrowser
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


APP_NAME = "MotoParts POS"
PBKDF2_ITERATIONS = 310_000
SESSION_COOKIE = "motoparts_session"


def data_directory():
    configured = os.environ.get("POS_DATA_DIR")
    if configured:
        return Path(configured)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MotoPartsPOS"
    return Path.home() / ".motoparts-pos"


class POSDatabase:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self.connect() as db:
            db.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash BLOB NOT NULL,
                    salt BLOB NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('owner', 'cashier'))
                );
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY,
                    part_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    model TEXT NOT NULL DEFAULT '',
                    name TEXT NOT NULL,
                    barcode TEXT UNIQUE,
                    price REAL NOT NULL CHECK (price >= 0),
                    cost REAL NOT NULL DEFAULT 0 CHECK (cost >= 0),
                    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
                    low_stock INTEGER NOT NULL DEFAULT 5 CHECK (low_stock >= 0)
                );
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL DEFAULT '' UNIQUE
                );
                CREATE TABLE IF NOT EXISTS sales (
                    id INTEGER PRIMARY KEY,
                    receipt_number TEXT NOT NULL UNIQUE,
                    customer_id INTEGER REFERENCES customers(id),
                    created_at TEXT NOT NULL,
                    total REAL NOT NULL,
                    paid REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sale_items (
                    id INTEGER PRIMARY KEY,
                    sale_id INTEGER NOT NULL REFERENCES sales(id),
                    product_id INTEGER NOT NULL REFERENCES products(id),
                    part_number TEXT NOT NULL,
                    name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_price REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS suppliers (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    phone TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS grns (
                    id INTEGER PRIMARY KEY,
                    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
                    reference TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    total REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS grn_items (
                    id INTEGER PRIMARY KEY,
                    grn_id INTEGER NOT NULL REFERENCES grns(id),
                    product_id INTEGER NOT NULL REFERENCES products(id),
                    part_number TEXT NOT NULL,
                    name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    unit_cost REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS credit_payments (
                    id INTEGER PRIMARY KEY,
                    customer_id INTEGER NOT NULL REFERENCES customers(id),
                    paid_at TEXT NOT NULL,
                    amount REAL NOT NULL CHECK (amount > 0)
                );
                """
            )

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @staticmethod
    def _password(password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )

    def has_users(self):
        with self.connect() as db:
            return db.execute("SELECT EXISTS(SELECT 1 FROM users)").fetchone()[0] == 1

    def create_owner(self, username, password):
        username = str(username or "").strip()
        if not username or len(username) > 80:
            raise ValueError("Enter a username of up to 80 characters.")
        if len(password or "") < 10:
            raise ValueError("The password must contain at least 10 characters.")
        salt = secrets.token_bytes(16)
        with self._lock, self.connect() as db:
            if db.execute("SELECT EXISTS(SELECT 1 FROM users)").fetchone()[0]:
                raise ValueError("The owner account has already been created.")
            db.execute(
                "INSERT INTO users(username,password_hash,salt,role) VALUES(?,?,?,'owner')",
                (username, self._password(password, salt), salt),
            )

    def create_user(self, username, password, role):
        username = str(username or "").strip()
        if not username or len(username) > 80:
            raise ValueError("Enter a username of up to 80 characters.")
        if len(password or "") < 10:
            raise ValueError("The password must contain at least 10 characters.")
        if role not in ("owner", "cashier"):
            raise ValueError("Role must be owner or cashier.")
        salt = secrets.token_bytes(16)
        with self._lock, self.connect() as db:
            db.execute(
                "INSERT INTO users(username,password_hash,salt,role) VALUES(?,?,?,?)",
                (username, self._password(password, salt), salt, role),
            )

    def authenticate(self, username, password):
        with self.connect() as db:
            user = db.execute(
                "SELECT id,username,password_hash,salt,role FROM users WHERE username=?",
                (str(username or "").strip(),),
            ).fetchone()
        if user is None or not hmac.compare_digest(
            user["password_hash"], self._password(password or "", user["salt"])
        ):
            return None
        return {"id": user["id"], "username": user["username"], "role": user["role"]}

    @staticmethod
    def _positive_int(value, label):
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a positive whole number.")
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a positive whole number.") from None
        if number <= 0 or str(number) != str(value).strip():
            raise ValueError(f"{label} must be a positive whole number.")
        return number

    @staticmethod
    def _nonnegative_int(value, label):
        if isinstance(value, bool):
            raise ValueError(f"{label} must be a non-negative whole number.")
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a non-negative whole number.") from None
        if number < 0 or str(number) != str(value).strip():
            raise ValueError(f"{label} must be a non-negative whole number.")
        return number

    @staticmethod
    def _money(value, label, allow_zero=True):
        try:
            amount = round(float(value), 2)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a valid amount.") from None
        if not (amount >= 0 and amount < 1_000_000_000) or (
            not allow_zero and amount == 0
        ):
            raise ValueError(f"{label} must be a valid amount.")
        return amount

    def products(self, query=""):
        query = str(query or "").strip()
        pattern = f"%{query}%"
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT id,part_number,model,name,barcode,price,cost,stock,low_stock
                FROM products
                WHERE ?='' OR part_number LIKE ? OR model LIKE ? OR name LIKE ? OR barcode LIKE ?
                ORDER BY name COLLATE NOCASE
                """,
                (query, pattern, pattern, pattern, pattern),
            ).fetchall()
        return [dict(row) for row in rows]

    def low_stock_products(self):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT id,part_number,model,name,barcode,price,cost,stock,low_stock
                FROM products WHERE stock<=low_stock ORDER BY stock,name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def save_product(self, values):
        part = str(values.get("part_number", "")).strip()
        name = str(values.get("name", "")).strip()
        model = str(values.get("model", "")).strip()
        barcode = str(values.get("barcode", "")).strip() or None
        if not part or len(part) > 80 or not name or len(name) > 160:
            raise ValueError("Part number and product name are required.")
        price = self._money(values.get("price"), "Selling price")
        cost = self._money(values.get("cost", 0), "Unit cost")
        stock = self._nonnegative_int(values.get("stock", 0), "Stock")
        low_stock = self._nonnegative_int(values.get("low_stock", 5), "Low-stock threshold")
        with self._lock, self.connect() as db:
            db.execute(
                """
                INSERT INTO products(part_number,model,name,barcode,price,cost,stock,low_stock)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(part_number) DO UPDATE SET
                    model=excluded.model,name=excluded.name,barcode=excluded.barcode,
                    price=excluded.price,cost=excluded.cost,stock=excluded.stock,
                    low_stock=excluded.low_stock
                """,
                (part, model, name, barcode, price, cost, stock, low_stock),
            )

    def create_sale(self, lines, customer_name="", customer_phone="", amount_paid=None):
        if not isinstance(lines, list) or not lines:
            raise ValueError("Add at least one item to the sale.")
        quantities = {}
        for line in lines:
            product_id = self._positive_int(line.get("product_id"), "Product")
            quantity = self._positive_int(line.get("quantity"), "Quantity")
            quantities[product_id] = quantities.get(product_id, 0) + quantity
        customer_name = str(customer_name or "").strip()
        customer_phone = str(customer_phone or "").strip()
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        receipt = f"R-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2).upper()}"
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            ids = list(quantities)
            products = db.execute(
                f"SELECT * FROM products WHERE id IN ({','.join('?' for _ in ids)})",
                ids,
            ).fetchall()
            by_id = {product["id"]: product for product in products}
            total = 0.0
            for product_id, quantity in quantities.items():
                product = by_id.get(product_id)
                if product is None:
                    raise ValueError("A selected product no longer exists.")
                if product["stock"] < quantity:
                    raise ValueError(f"Not enough stock for {product['name']}.")
                total += product["price"] * quantity
            total = round(total, 2)
            paid = total if amount_paid is None else self._money(amount_paid, "Amount paid")
            if paid > total:
                raise ValueError("Amount paid cannot exceed the sale total.")
            customer_id = None
            if customer_name or customer_phone:
                if not customer_name:
                    raise ValueError("Enter a name for the customer.")
                existing = (
                    db.execute("SELECT id FROM customers WHERE phone=?", (customer_phone,)).fetchone()
                    if customer_phone
                    else None
                )
                if existing:
                    customer_id = existing["id"]
                    db.execute(
                        "UPDATE customers SET name=? WHERE id=?",
                        (customer_name, customer_id),
                    )
                else:
                    customer_id = db.execute(
                        "INSERT INTO customers(name,phone) VALUES(?,?)",
                        (customer_name, customer_phone),
                    ).lastrowid
            if paid < total and customer_id is None:
                raise ValueError("A customer name or phone is required for credit sales.")
            sale_id = db.execute(
                "INSERT INTO sales(receipt_number,customer_id,created_at,total,paid) VALUES(?,?,?,?,?)",
                (receipt, customer_id, now, total, paid),
            ).lastrowid
            sale_lines = []
            for product_id, quantity in quantities.items():
                product = by_id[product_id]
                db.execute(
                    "INSERT INTO sale_items(sale_id,product_id,part_number,name,quantity,unit_price) VALUES(?,?,?,?,?,?)",
                    (sale_id, product_id, product["part_number"], product["name"], quantity, product["price"]),
                )
                db.execute(
                    "UPDATE products SET stock=stock-? WHERE id=?",
                    (quantity, product_id),
                )
                sale_lines.append(
                    {
                        "part_number": product["part_number"],
                        "name": product["name"],
                        "quantity": quantity,
                        "unit_price": product["price"],
                        "line_total": round(quantity * product["price"], 2),
                    }
                )
        return {
            "receipt_number": receipt,
            "created_at": now,
            "customer_name": customer_name,
            "items": sale_lines,
            "total": total,
            "paid": paid,
            "balance": round(total - paid, 2),
        }

    def customers_with_credit(self):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT c.id,c.name,c.phone,ROUND(SUM(s.total-s.paid),2) AS balance
                FROM customers c JOIN sales s ON s.customer_id=c.id
                GROUP BY c.id HAVING balance > 0 ORDER BY c.name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def record_credit_payment(self, customer_id, amount):
        customer_id = self._positive_int(customer_id, "Customer")
        amount = self._money(amount, "Payment", allow_zero=False)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            sales = db.execute(
                "SELECT id,total,paid FROM sales WHERE customer_id=? AND paid<total ORDER BY created_at,id",
                (customer_id,),
            ).fetchall()
            balance = round(sum(sale["total"] - sale["paid"] for sale in sales), 2)
            if not sales or amount > balance:
                raise ValueError("Payment exceeds this customer's outstanding balance.")
            remaining = amount
            for sale in sales:
                due = round(sale["total"] - sale["paid"], 2)
                applied = min(remaining, due)
                db.execute("UPDATE sales SET paid=paid+? WHERE id=?", (applied, sale["id"]))
                remaining = round(remaining - applied, 2)
                if remaining <= 0:
                    break
            db.execute(
                "INSERT INTO credit_payments(customer_id,paid_at,amount) VALUES(?,?,?)",
                (customer_id, now, amount),
            )

    def create_grn(self, supplier_name, supplier_phone, lines):
        supplier_name = str(supplier_name or "").strip()
        if not supplier_name:
            raise ValueError("Supplier name is required.")
        if not isinstance(lines, list) or not lines:
            raise ValueError("Add at least one item to the goods received note.")
        quantities = {}
        for line in lines:
            product_id = self._positive_int(line.get("product_id"), "Product")
            quantity = self._positive_int(line.get("quantity"), "Quantity")
            unit_cost = self._money(line.get("unit_cost"), "Unit cost")
            if product_id in quantities:
                old_quantity, old_cost = quantities[product_id]
                if old_cost != unit_cost:
                    raise ValueError("Use one unit cost per product in each GRN.")
                quantities[product_id] = (old_quantity + quantity, unit_cost)
            else:
                quantities[product_id] = (quantity, unit_cost)
        reference = f"GRN-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2).upper()}"
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._lock, self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            supplier = db.execute(
                "SELECT id FROM suppliers WHERE name=?", (supplier_name,)
            ).fetchone()
            if supplier:
                supplier_id = supplier["id"]
                db.execute(
                    "UPDATE suppliers SET phone=? WHERE id=?",
                    (str(supplier_phone or "").strip(), supplier_id),
                )
            else:
                supplier_id = db.execute(
                    "INSERT INTO suppliers(name,phone) VALUES(?,?)",
                    (supplier_name, str(supplier_phone or "").strip()),
                ).lastrowid
            ids = list(quantities)
            products = db.execute(
                f"SELECT * FROM products WHERE id IN ({','.join('?' for _ in ids)})",
                ids,
            ).fetchall()
            by_id = {product["id"]: product for product in products}
            if len(by_id) != len(ids):
                raise ValueError("A selected product no longer exists.")
            total = round(
                sum(quantity * cost for quantity, cost in quantities.values()), 2
            )
            grn_id = db.execute(
                "INSERT INTO grns(supplier_id,reference,created_at,total) VALUES(?,?,?,?)",
                (supplier_id, reference, now, total),
            ).lastrowid
            for product_id, (quantity, unit_cost) in quantities.items():
                product = by_id[product_id]
                db.execute(
                    "INSERT INTO grn_items(grn_id,product_id,part_number,name,quantity,unit_cost) VALUES(?,?,?,?,?,?)",
                    (grn_id, product_id, product["part_number"], product["name"], quantity, unit_cost),
                )
                db.execute(
                    "UPDATE products SET stock=stock+?,cost=? WHERE id=?",
                    (quantity, unit_cost, product_id),
                )
        return {"reference": reference, "total": total, "created_at": now}

    def backup(self, directory):
        target_directory = Path(directory)
        target_directory.mkdir(parents=True, exist_ok=True)
        target = target_directory / f"motoparts-{date.today().isoformat()}.sqlite3"
        with self._lock, self.connect() as source:
            destination = sqlite3.connect(target)
            try:
                source.backup(destination)
            finally:
                destination.close()
        return target


class POSHandler(BaseHTTPRequestHandler):
    db = None
    sessions = {}
    session_lock = threading.Lock()
    web_root = Path(__file__).parent / "web"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def _send_json(self, status, value, headers=None):
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 1_000_000:
                raise ValueError
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
            return body
        except (ValueError, json.JSONDecodeError):
            raise ValueError("Invalid request body.") from None

    def _user(self):
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        morsel = cookies.get(SESSION_COOKIE)
        if morsel is None:
            return None
        with self.session_lock:
            return self.sessions.get(morsel.value)

    def _require_user(self, owner=False):
        user = self._user()
        if user is None:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Please sign in."})
            return None
        if owner and user["role"] != "owner":
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Owner access is required."})
            return None
        return user

    def _serve_file(self, name):
        path = (self.web_root / name).resolve()
        if path.parent != self.web_root.resolve() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
        }.get(path.suffix, "application/octet-stream")
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._serve_file("index.html")
        if parsed.path in ("/app.js", "/style.css"):
            return self._serve_file(parsed.path[1:])
        if parsed.path == "/api/status":
            return self._send_json(HTTPStatus.OK, {"setup_required": not self.db.has_users()})
        if parsed.path.startswith("/api/"):
            if self._require_user() is None:
                return
            if parsed.path == "/api/products":
                query = parse_qs(parsed.query).get("q", [""])[0]
                return self._send_json(HTTPStatus.OK, {"products": self.db.products(query)})
            if parsed.path == "/api/products/low-stock":
                return self._send_json(
                    HTTPStatus.OK, {"products": self.db.low_stock_products()}
                )
            if parsed.path == "/api/credits":
                return self._send_json(HTTPStatus.OK, {"customers": self.db.customers_with_credit()})
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        try:
            body = self._body()
            path = urlparse(self.path).path
            if path == "/api/setup":
                self.db.create_owner(body.get("username"), body.get("password"))
                user = self.db.authenticate(body.get("username"), body.get("password"))
                return self._login(user)
            if path == "/api/login":
                user = self.db.authenticate(body.get("username"), body.get("password"))
                if user is None:
                    return self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "Incorrect username or password."})
                return self._login(user)
            if path == "/api/logout":
                token = self._cookie_token()
                if token:
                    with self.session_lock:
                        self.sessions.pop(token, None)
                return self._send_json(
                    HTTPStatus.OK, {"ok": True},
                    { "Set-Cookie": f"{SESSION_COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0" },
                )
            if path == "/api/products":
                if self._require_user(owner=True) is None:
                    return
                self.db.save_product(body)
                return self._send_json(HTTPStatus.CREATED, {"ok": True})
            if path == "/api/users":
                if self._require_user(owner=True) is None:
                    return
                self.db.create_user(
                    body.get("username"), body.get("password"), body.get("role")
                )
                return self._send_json(HTTPStatus.CREATED, {"ok": True})
            if path == "/api/sales":
                if self._require_user() is None:
                    return
                sale = self.db.create_sale(
                    body.get("items"),
                    body.get("customer_name", ""),
                    body.get("customer_phone", ""),
                    body.get("amount_paid"),
                )
                return self._send_json(HTTPStatus.CREATED, sale)
            if path == "/api/grns":
                if self._require_user(owner=True) is None:
                    return
                grn = self.db.create_grn(
                    body.get("supplier_name"),
                    body.get("supplier_phone", ""),
                    body.get("items"),
                )
                return self._send_json(HTTPStatus.CREATED, grn)
            if path == "/api/credits/payment":
                if self._require_user(owner=True) is None:
                    return
                self.db.record_credit_payment(body.get("customer_id"), body.get("amount"))
                return self._send_json(HTTPStatus.OK, {"ok": True})
            self.send_error(HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except sqlite3.IntegrityError as exc:
            message = "That part number, barcode, or customer phone is already in use."
            if "FOREIGN KEY" in str(exc):
                message = "A referenced record does not exist."
            self._send_json(HTTPStatus.CONFLICT, {"error": message})

    def _cookie_token(self):
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        morsel = cookies.get(SESSION_COOKIE)
        return morsel.value if morsel else None

    def _login(self, user):
        token = secrets.token_urlsafe(32)
        with self.session_lock:
            self.sessions[token] = user
        return self._send_json(
            HTTPStatus.OK,
            {"user": user},
            {"Set-Cookie": f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/"},
        )


def run():
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    POSHandler.web_root = root / "web"
    data = data_directory()
    POSHandler.db = POSDatabase(data / "pos.sqlite3")
    try:
        POSHandler.db.backup(data / "backups")
    except sqlite3.Error as exc:
        print(f"Daily backup failed: {exc}")

    def schedule_backup():
        try:
            POSHandler.db.backup(data / "backups")
        except (OSError, sqlite3.Error) as exc:
            print(f"Daily backup failed: {exc}")
        timer = threading.Timer(24 * 60 * 60, schedule_backup)
        timer.daemon = True
        timer.start()

    timer = threading.Timer(24 * 60 * 60, schedule_backup)
    timer.daemon = True
    timer.start()

    server = ThreadingHTTPServer(("127.0.0.1", 8765), POSHandler)
    server.daemon_threads = True
    url = "http://127.0.0.1:8765/"
    threading.Timer(1, lambda: webbrowser.open(url)).start()
    print(f"{APP_NAME} running at {url}. Data and daily backups are stored in {data}.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
