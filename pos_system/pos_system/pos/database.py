"""SQLite schema (matches the ER diagram) and seed data.

Naming note: the ER diagram uses USER and RETURN, which are reserved words in
several SQL dialects, so the tables are called `users` and `sale_returns`.
"""
import sqlite3
from datetime import datetime

from .security import hash_password

SCHEMA = """
CREATE TABLE IF NOT EXISTS roles (
    role_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name    TEXT NOT NULL UNIQUE,
    description  TEXT
);

CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id        INTEGER NOT NULL REFERENCES roles(role_id),
    full_name      TEXT NOT NULL,
    username       TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    phone          TEXT,
    status         TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE'))
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name  TEXT NOT NULL,
    phone          TEXT,
    address        TEXT
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_name   TEXT NOT NULL,
    contact_person  TEXT,
    phone           TEXT,
    email           TEXT,
    address         TEXT
);

CREATE TABLE IF NOT EXISTS categories (
    category_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name  TEXT NOT NULL UNIQUE,
    description    TEXT
);

CREATE TABLE IF NOT EXISTS brands (
    brand_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS products (
    product_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id    INTEGER NOT NULL REFERENCES categories(category_id),
    brand_id       INTEGER REFERENCES brands(brand_id),
    product_code   TEXT NOT NULL UNIQUE,
    barcode        TEXT UNIQUE,
    product_name   TEXT NOT NULL,
    buying_price   REAL NOT NULL DEFAULT 0 CHECK (buying_price >= 0),
    selling_price  REAL NOT NULL DEFAULT 0 CHECK (selling_price >= 0),
    stock_qty      INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    reorder_level  INTEGER NOT NULL DEFAULT 0 CHECK (reorder_level >= 0)
);

CREATE TABLE IF NOT EXISTS sales (
    sale_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id     INTEGER REFERENCES customers(customer_id),   -- NULL = walk-in
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    invoice_number  TEXT NOT NULL UNIQUE,
    sale_date       TEXT NOT NULL,                                -- YYYY-MM-DD HH:MM:SS
    subtotal        REAL NOT NULL,
    discount        REAL NOT NULL DEFAULT 0,
    net_amount      REAL NOT NULL,
    sale_status     TEXT NOT NULL DEFAULT 'COMPLETED'
                    CHECK (sale_status IN ('COMPLETED','PARTIALLY_RETURNED','RETURNED'))
);

CREATE TABLE IF NOT EXISTS sale_items (
    sale_item_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id       INTEGER NOT NULL REFERENCES sales(sale_id),
    product_id    INTEGER NOT NULL REFERENCES products(product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    REAL NOT NULL,
    subtotal      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id         INTEGER NOT NULL REFERENCES sales(sale_id),
    payment_method  TEXT NOT NULL,
    amount          REAL NOT NULL,
    payment_date    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS purchases (
    purchase_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id     INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    invoice_number  TEXT,
    purchase_date   TEXT NOT NULL,
    total_amount    REAL NOT NULL,
    status          TEXT NOT NULL DEFAULT 'RECEIVED'
                    CHECK (status IN ('PENDING','RECEIVED','CANCELLED'))
);

CREATE TABLE IF NOT EXISTS purchase_items (
    purchase_item_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id       INTEGER NOT NULL REFERENCES purchases(purchase_id),
    product_id        INTEGER NOT NULL REFERENCES products(product_id),
    quantity          INTEGER NOT NULL CHECK (quantity > 0),
    unit_cost         REAL NOT NULL,
    subtotal          REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sale_returns (
    return_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id       INTEGER NOT NULL REFERENCES sales(sale_id),
    user_id       INTEGER NOT NULL REFERENCES users(user_id),
    return_date   TEXT NOT NULL,
    reason        TEXT,
    total_refund  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS return_items (
    return_item_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id       INTEGER NOT NULL REFERENCES sale_returns(return_id),
    sale_item_id    INTEGER NOT NULL REFERENCES sale_items(sale_item_id),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    refund_amount   REAL NOT NULL
);

-- quantity is signed: + adds stock (PURCHASE, RETURN), - removes it (SALE).
-- reference_id points to the sale / purchase / return that caused the movement
-- (depending on movement_type); it is NULL for manual ADJUSTMENTs.
CREATE TABLE IF NOT EXISTS stock_movements (
    movement_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id     INTEGER NOT NULL REFERENCES products(product_id),
    user_id        INTEGER NOT NULL REFERENCES users(user_id),
    movement_type  TEXT NOT NULL CHECK (movement_type IN ('PURCHASE','SALE','RETURN','ADJUSTMENT')),
    reference_id   INTEGER,
    quantity       INTEGER NOT NULL,
    movement_date  TEXT NOT NULL,
    remarks        TEXT
);

CREATE INDEX IF NOT EXISTS idx_products_name   ON products(product_name);
CREATE INDEX IF NOT EXISTS idx_sales_date      ON sales(sale_date);
CREATE INDEX IF NOT EXISTS idx_sale_items_sale ON sale_items(sale_id);
CREATE INDEX IF NOT EXISTS idx_movements_prod  ON stock_movements(product_id);

CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT
);
"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect(path: str = "pos.db") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection, demo: bool = True) -> None:
    """Create tables; on a brand-new database also add roles, users and (optionally) demo data."""
    conn.executescript(SCHEMA)
    fresh = conn.execute("SELECT COUNT(*) FROM roles").fetchone()[0] == 0
    if fresh:
        _seed_core(conn)
        if demo:
            _seed_demo(conn)
        conn.commit()


def _seed_core(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO roles(role_name, description) VALUES (?, ?)",
        [
            ("Admin", "Full access, including user management"),
            ("Manager", "Everything except user management"),
            ("Cashier", "Billing, customers and returns"),
        ],
    )
    roles = {r["role_name"]: r["role_id"] for r in conn.execute("SELECT * FROM roles")}
    conn.executemany(
        "INSERT INTO users(role_id, full_name, username, password_hash, phone) VALUES (?,?,?,?,?)",
        [
            (roles["Admin"], "System Administrator", "admin", hash_password("admin123"), None),
            (roles["Cashier"], "Default Cashier", "cashier", hash_password("cashier123"), None),
        ],
    )


def _seed_demo(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO categories(category_name, description) VALUES (?, ?)",
        [("Beverages", "Drinks"), ("Snacks", "Packaged snacks"),
         ("Groceries", "Everyday groceries"), ("Stationery", "Books and pens")],
    )
    conn.executemany("INSERT INTO brands(brand_name) VALUES (?)",
                     [("Local Brand",), ("Premium Choice",)])
    cats = {r["category_name"]: r["category_id"] for r in conn.execute("SELECT * FROM categories")}
    brands = {r["brand_name"]: r["brand_id"] for r in conn.execute("SELECT * FROM brands")}
    products = [
        ("BEV001", "4790000000011", "Orange Juice 1L", "Beverages", "Local Brand", 220, 290, 40, 10),
        ("BEV002", "4790000000028", "Bottled Water 500ml", "Beverages", "Local Brand", 60, 90, 120, 30),
        ("SNK001", "4790000000035", "Potato Chips 100g", "Snacks", "Premium Choice", 150, 210, 60, 15),
        ("SNK002", "4790000000042", "Chocolate Bar", "Snacks", "Premium Choice", 130, 180, 8, 10),
        ("GRC001", "4790000000059", "Rice 1kg", "Groceries", "Local Brand", 190, 235, 80, 20),
        ("GRC002", "4790000000066", "Sugar 1kg", "Groceries", "Local Brand", 210, 260, 50, 20),
        ("STN001", "4790000000073", "Exercise Book 80pg", "Stationery", None, 90, 140, 100, 25),
        ("STN002", "4790000000080", "Blue Pen", "Stationery", None, 20, 40, 200, 50),
    ]
    admin_id = conn.execute("SELECT user_id FROM users WHERE username='admin'").fetchone()[0]
    stamp = now_str()
    for code, barcode, name, cat, brand, buy, sell, stock, reorder in products:
        cur = conn.execute(
            "INSERT INTO products(category_id, brand_id, product_code, barcode, product_name,"
            " buying_price, selling_price, stock_qty, reorder_level) VALUES (?,?,?,?,?,?,?,?,?)",
            (cats[cat], brands.get(brand), code, barcode, name, buy, sell, stock, reorder),
        )
        conn.execute(
            "INSERT INTO stock_movements(product_id, user_id, movement_type, reference_id,"
            " quantity, movement_date, remarks) VALUES (?,?,?,?,?,?,?)",
            (cur.lastrowid, admin_id, "ADJUSTMENT", None, stock, stamp, "Opening stock (demo data)"),
        )
    conn.executemany(
        "INSERT INTO customers(customer_name, phone, address) VALUES (?,?,?)",
        [("Nimal Perera", "0771234567", "Colombo 07"), ("Kamala Silva", "0712345678", "Kandy")],
    )
    conn.execute(
        "INSERT INTO suppliers(supplier_name, contact_person, phone, email, address) VALUES (?,?,?,?,?)",
        ("ABC Distributors", "Sunil Fernando", "0112223344", "sales@abc.example", "Colombo 10"),
    )
