"""Business logic. No Tkinter in here, so everything can be tested headlessly."""
import calendar
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .database import now_str
from .security import hash_password, verify_password

SHOP_NAME = "MY SHOP"          # printed at the top of receipts - change as needed
SHOP_ADDRESS = ""              # optional second line on receipts
CURRENCY = "Rs."

PAYMENT_METHODS = ["Cash", "Card", "Bank Transfer", "Mobile Wallet"]


class POSError(Exception):
    """A problem the user should be told about (validation, stock, permissions...)."""


def r2(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def _num(value, name, kind=float, minimum=0):
    text = str(value).strip() if value is not None else ""
    try:
        number = kind(text or 0)
    except ValueError:
        raise POSError(f"{name} must be a valid {'whole number' if kind is int else 'number'}.")
    if number < minimum:
        raise POSError(f"{name} cannot be less than {minimum}.")
    return number


def _date(value, name):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise POSError(f"{name} must be a date in YYYY-MM-DD format.")


def _friendly(err: sqlite3.IntegrityError) -> str:
    msg = str(err)
    if "UNIQUE" in msg:
        return "A record with the same value already exists (duplicate name, code, barcode or username)."
    if "FOREIGN KEY" in msg:
        return "This record is linked to other data, so it cannot be saved or deleted."
    if "CHECK" in msg:
        return "A value is out of range (for example, stock cannot go below zero)."
    if "NOT NULL" in msg:
        return "A required field is missing."
    return msg


# table -> (primary key, editable columns, required columns)
ENTITIES = {
    "roles": ("role_id", ["role_name", "description"], ["role_name"]),
    "customers": ("customer_id", ["customer_name", "phone", "address"], ["customer_name"]),
    "suppliers": ("supplier_id",
                  ["supplier_name", "contact_person", "phone", "email", "address"], ["supplier_name"]),
    "categories": ("category_id", ["category_name", "description"], ["category_name"]),
    "brands": ("brand_id", ["brand_name"], ["brand_name"]),
}


class POSService:
    def __init__(self, conn: sqlite3.Connection):
        self.db = conn

    # ------------------------------------------------------------------ helpers
    @contextmanager
    def _tx(self):
        """Run a block as one transaction; DB constraint errors become POSError."""
        try:
            with self.db:
                yield
        except sqlite3.IntegrityError as err:
            raise POSError(_friendly(err)) from err

    def _move(self, product_id, user_id, mtype, qty, ref_id=None, remarks=None):
        """Record a stock movement and apply it to products.stock_qty (qty is signed)."""
        self.db.execute(
            "INSERT INTO stock_movements(product_id, user_id, movement_type, reference_id,"
            " quantity, movement_date, remarks) VALUES (?,?,?,?,?,?,?)",
            (product_id, user_id, mtype, ref_id, qty, now_str(), remarks),
        )
        self.db.execute("UPDATE products SET stock_qty = stock_qty + ? WHERE product_id = ?",
                        (qty, product_id))

    def _next_number(self, table, column, prefix):
        stamp = datetime.now().strftime("%Y%m%d")
        tag = f"{prefix}-{stamp}-"
        rows = self.db.execute(
            f"SELECT {column} FROM {table} WHERE {column} LIKE ?", (f"{tag}%",)
        ).fetchall()
        highest = 0
        for row in rows:
            suffix = row[0][len(tag):]
            if suffix.isdigit():
                highest = max(highest, int(suffix))
        return f"{tag}{highest + 1:04d}"

    # ------------------------------------------------------------ simple master data
    def list_rows(self, entity, search=""):
        pk, cols, _ = ENTITIES[entity]
        sql = f"SELECT {pk}, {', '.join(cols)} FROM {entity}"
        params = []
        if search:
            sql += " WHERE " + " OR ".join(f"{c} LIKE ?" for c in cols)
            params = [f"%{search}%"] * len(cols)
        sql += f" ORDER BY {cols[0]} COLLATE NOCASE"
        return self.db.execute(sql, params).fetchall()

    def choices(self, entity):
        """[(id, label)] for combo boxes."""
        pk, cols, _ = ENTITIES[entity]
        return [(r[0], r[1]) for r in self.db.execute(
            f"SELECT {pk}, {cols[0]} FROM {entity} ORDER BY {cols[0]} COLLATE NOCASE")]

    def save_row(self, entity, data, row_id=None):
        pk, cols, required = ENTITIES[entity]
        clean = {c: (str(data.get(c) or "").strip() or None) for c in cols}
        for c in required:
            if not clean[c]:
                raise POSError(f"{c.replace('_', ' ').capitalize()} is required.")
        with self._tx():
            if row_id is None:
                cur = self.db.execute(
                    f"INSERT INTO {entity}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                    [clean[c] for c in cols])
                return cur.lastrowid
            self.db.execute(
                f"UPDATE {entity} SET {', '.join(f'{c}=?' for c in cols)} WHERE {pk}=?",
                [clean[c] for c in cols] + [row_id])
            return row_id

    def delete_row(self, entity, row_id):
        pk = ENTITIES[entity][0]
        try:
            with self.db:
                self.db.execute(f"DELETE FROM {entity} WHERE {pk}=?", (row_id,))
        except sqlite3.IntegrityError:
            raise POSError("This record is in use by other data, so it cannot be deleted.")

    # ------------------------------------------------------------------ users
    def authenticate(self, username, password):
        row = self.db.execute(
            "SELECT u.*, r.role_name FROM users u JOIN roles r ON r.role_id = u.role_id"
            " WHERE u.username = ?", (username.strip(),)).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            raise POSError("Incorrect username or password.")
        if row["status"] != "ACTIVE":
            raise POSError("This account is inactive. Please contact an administrator.")
        return dict(row)

    def list_users(self, search=""):
        sql = ("SELECT u.user_id, u.full_name, u.username, u.phone, u.status, u.role_id, r.role_name"
               " FROM users u JOIN roles r ON r.role_id = u.role_id")
        params = []
        if search:
            sql += " WHERE u.full_name LIKE ? OR u.username LIKE ?"
            params = [f"%{search}%"] * 2
        return self.db.execute(sql + " ORDER BY u.full_name COLLATE NOCASE", params).fetchall()

    def _active_admins(self, excluding=None):
        sql = ("SELECT COUNT(*) FROM users u JOIN roles r ON r.role_id=u.role_id"
               " WHERE r.role_name='Admin' AND u.status='ACTIVE'")
        params = []
        if excluding is not None:
            sql += " AND u.user_id != ?"
            params.append(excluding)
        return self.db.execute(sql, params).fetchone()[0]

    def save_user(self, data, user_id=None):
        full_name = str(data.get("full_name") or "").strip()
        username = str(data.get("username") or "").strip()
        if not full_name or not username:
            raise POSError("Full name and username are required.")
        if not data.get("role_id"):
            raise POSError("Please choose a role.")
        status = data.get("status") or "ACTIVE"
        phone = str(data.get("phone") or "").strip() or None
        if user_id is None:
            password = str(data.get("password") or "")
            if len(password) < 6:
                raise POSError("Password must be at least 6 characters.")
            with self._tx():
                cur = self.db.execute(
                    "INSERT INTO users(role_id, full_name, username, password_hash, phone, status)"
                    " VALUES (?,?,?,?,?,?)",
                    (data["role_id"], full_name, username, hash_password(password), phone, status))
                return cur.lastrowid
        # editing: do not allow removing the last active admin
        admin_role = self.db.execute("SELECT role_id FROM roles WHERE role_name='Admin'").fetchone()
        was_admin = self.db.execute(
            "SELECT 1 FROM users u JOIN roles r ON r.role_id=u.role_id"
            " WHERE u.user_id=? AND r.role_name='Admin' AND u.status='ACTIVE'", (user_id,)).fetchone()
        still_admin = admin_role and int(data["role_id"]) == admin_role["role_id"] and status == "ACTIVE"
        if was_admin and not still_admin and self._active_admins(excluding=user_id) == 0:
            raise POSError("There must be at least one active Admin user.")
        with self._tx():
            self.db.execute(
                "UPDATE users SET role_id=?, full_name=?, username=?, phone=?, status=? WHERE user_id=?",
                (data["role_id"], full_name, username, phone, status, user_id))
        return user_id

    def set_password(self, user_id, new_password):
        if len(new_password or "") < 6:
            raise POSError("Password must be at least 6 characters.")
        with self._tx():
            self.db.execute("UPDATE users SET password_hash=? WHERE user_id=?",
                            (hash_password(new_password), user_id))

    # ---------------------------------------------------------------- products
    def list_products(self, search="", low_only=False):
        sql = ("SELECT p.*, c.category_name, COALESCE(b.brand_name, '') AS brand_name"
               " FROM products p JOIN categories c ON c.category_id = p.category_id"
               " LEFT JOIN brands b ON b.brand_id = p.brand_id WHERE 1=1")
        params = []
        if search:
            sql += (" AND (p.product_code LIKE ? OR p.barcode LIKE ? OR p.product_name LIKE ?"
                    " OR c.category_name LIKE ?)")
            params += [f"%{search}%"] * 4
        if low_only:
            sql += " AND p.stock_qty <= p.reorder_level"
        return self.db.execute(sql + " ORDER BY p.product_name COLLATE NOCASE", params).fetchall()

    def find_product_by_code(self, code):
        """Exact match on product code or barcode (what a barcode scanner types)."""
        code = (code or "").strip()
        if not code:
            return None
        return self.db.execute(
            "SELECT * FROM products WHERE product_code = ? OR barcode = ?", (code, code)).fetchone()

    def get_product(self, product_id):
        return self.db.execute("SELECT * FROM products WHERE product_id=?", (product_id,)).fetchone()

    def save_product(self, data, product_id=None, user_id=None):
        code = str(data.get("product_code") or "").strip()
        name = str(data.get("product_name") or "").strip()
        if not code or not name:
            raise POSError("Product code and name are required.")
        if not data.get("category_id"):
            raise POSError("Please choose a category.")
        barcode = str(data.get("barcode") or "").strip() or None
        buying = r2(_num(data.get("buying_price"), "Buying price"))
        selling = r2(_num(data.get("selling_price"), "Selling price"))
        reorder = _num(data.get("reorder_level"), "Reorder level", int)
        brand_id = data.get("brand_id") or None
        with self._tx():
            if product_id is None:
                stock = _num(data.get("stock_qty"), "Opening stock", int)
                cur = self.db.execute(
                    "INSERT INTO products(category_id, brand_id, product_code, barcode, product_name,"
                    " buying_price, selling_price, stock_qty, reorder_level) VALUES (?,?,?,?,?,?,?,0,?)",
                    (data["category_id"], brand_id, code, barcode, name, buying, selling, reorder))
                product_id = cur.lastrowid
                if stock > 0:
                    if user_id is None:
                        raise POSError("A user is required to record opening stock.")
                    self._move(product_id, user_id, "ADJUSTMENT", stock, None, "Opening stock")
            else:
                self.db.execute(
                    "UPDATE products SET category_id=?, brand_id=?, product_code=?, barcode=?,"
                    " product_name=?, buying_price=?, selling_price=?, reorder_level=?"
                    " WHERE product_id=?",
                    (data["category_id"], brand_id, code, barcode, name, buying, selling,
                     reorder, product_id))
        return product_id

    def delete_product(self, product_id):
        try:
            with self.db:
                self.db.execute("DELETE FROM products WHERE product_id=?", (product_id,))
        except sqlite3.IntegrityError:
            raise POSError("This product has sales, purchases or stock history and cannot be deleted.")

    # ------------------------------------------------------------------- sales
    def create_sale(self, user_id, items, customer_id=None, discount=0,
                    payment_method="Cash", tendered=None):
        """items: iterable of (product_id, quantity). Prices always come from the database."""
        wanted = {}
        for pid, qty in items:
            wanted[int(pid)] = wanted.get(int(pid), 0) + int(qty)
        if not wanted:
            raise POSError("The cart is empty.")
        discount = r2(_num(discount, "Discount"))
        method = (payment_method or "").strip() or "Cash"
        with self._tx():
            lines, subtotal = [], 0.0
            for pid, qty in wanted.items():
                if qty <= 0:
                    raise POSError("Quantity must be at least 1.")
                p = self.get_product(pid)
                if p is None:
                    raise POSError("A product in the cart no longer exists.")
                if p["stock_qty"] < qty:
                    raise POSError(f"Not enough stock for {p['product_name']} "
                                   f"(available: {p['stock_qty']}, requested: {qty}).")
                total = r2(qty * p["selling_price"])
                lines.append((pid, qty, p["selling_price"], total))
                subtotal = r2(subtotal + total)
            if discount > subtotal:
                raise POSError("The discount cannot be more than the subtotal.")
            net = r2(subtotal - discount)
            paid = net if tendered in (None, "") else r2(_num(tendered, "Amount received"))
            if paid + 0.001 < net:
                raise POSError(f"The amount received is less than the total ({net:,.2f}).")
            stamp = now_str()
            invoice = self._next_number("sales", "invoice_number", "INV")
            cur = self.db.execute(
                "INSERT INTO sales(customer_id, user_id, invoice_number, sale_date, subtotal,"
                " discount, net_amount, sale_status) VALUES (?,?,?,?,?,?,?, 'COMPLETED')",
                (customer_id, user_id, invoice, stamp, subtotal, discount, net))
            sale_id = cur.lastrowid
            for pid, qty, price, total in lines:
                self.db.execute(
                    "INSERT INTO sale_items(sale_id, product_id, quantity, unit_price, subtotal)"
                    " VALUES (?,?,?,?,?)", (sale_id, pid, qty, price, total))
                self._move(pid, user_id, "SALE", -qty, sale_id, invoice)
            self.db.execute(
                "INSERT INTO payments(sale_id, payment_method, amount, payment_date) VALUES (?,?,?,?)",
                (sale_id, method, net, stamp))
        return {"sale_id": sale_id, "invoice_number": invoice, "net_amount": net,
                "paid": paid, "change": r2(paid - net)}

    def list_sales(self, date_from=None, date_to=None, search=""):
        sql = ("SELECT s.sale_id, s.invoice_number, s.sale_date, s.net_amount, s.sale_status,"
               " COALESCE(c.customer_name, 'Walk-in') AS customer_name, u.full_name AS cashier"
               " FROM sales s LEFT JOIN customers c ON c.customer_id = s.customer_id"
               " JOIN users u ON u.user_id = s.user_id WHERE 1=1")
        params = []
        if date_from:
            sql += " AND date(s.sale_date) >= ?"
            params.append(_date(date_from, "From date"))
        if date_to:
            sql += " AND date(s.sale_date) <= ?"
            params.append(_date(date_to, "To date"))
        if search:
            sql += " AND (s.invoice_number LIKE ? OR c.customer_name LIKE ?)"
            params += [f"%{search}%"] * 2
        return self.db.execute(sql + " ORDER BY s.sale_id DESC LIMIT 1000", params).fetchall()

    def get_sale(self, sale_id=None, invoice_number=None):
        where, arg = ("s.sale_id = ?", sale_id) if sale_id is not None else \
                     ("s.invoice_number = ?", (invoice_number or "").strip())
        sale = self.db.execute(
            "SELECT s.*, COALESCE(c.customer_name, 'Walk-in') AS customer_name, u.full_name AS cashier"
            " FROM sales s LEFT JOIN customers c ON c.customer_id = s.customer_id"
            f" JOIN users u ON u.user_id = s.user_id WHERE {where}", (arg,)).fetchone()
        if sale is None:
            raise POSError("Sale not found.")
        items = self.db.execute(
            "SELECT si.*, p.product_code, p.product_name FROM sale_items si"
            " JOIN products p ON p.product_id = si.product_id WHERE si.sale_id = ? ORDER BY si.sale_item_id",
            (sale["sale_id"],)).fetchall()
        payments = self.db.execute("SELECT * FROM payments WHERE sale_id = ?", (sale["sale_id"],)).fetchall()
        return {"sale": sale, "items": items, "payments": payments}

    def receipt_text(self, sale_id, tendered=None, width=42):
        d = self.get_sale(sale_id)
        s = d["sale"]
        line = "-" * width
        out = [SHOP_NAME.center(width)]
        if SHOP_ADDRESS:
            out.append(SHOP_ADDRESS.center(width))
        out += [line,
                f"Invoice : {s['invoice_number']}",
                f"Date    : {s['sale_date']}",
                f"Cashier : {s['cashier']}",
                f"Customer: {s['customer_name']}",
                line]
        for it in d["items"]:
            out.append(it["product_name"][:width])
            left = f"    {it['quantity']} x {it['unit_price']:,.2f}"
            out.append(left.ljust(width - 12) + f"{it['subtotal']:>12,.2f}")
        out.append(line)

        def row(label, value):
            return label.ljust(width - 14) + f"{value:>14,.2f}"
        out.append(row("Subtotal", s["subtotal"]))
        if s["discount"]:
            out.append(row("Discount", -s["discount"]))
        out.append(row(f"TOTAL ({CURRENCY})", s["net_amount"]))
        for p in d["payments"]:
            out.append(f"Paid by {p['payment_method']}".ljust(width - 14) + f"{p['amount']:>14,.2f}")
        if tendered is not None and tendered > s["net_amount"]:
            out.append(row("Cash received", tendered))
            out.append(row("Change", tendered - s["net_amount"]))
        if s["sale_status"] != "COMPLETED":
            out.append(f"Status: {s['sale_status']}")
        out += [line, "Thank you! Please come again.".center(width)]
        return "\n".join(out)

    # ----------------------------------------------------------------- returns
    def get_return_context(self, invoice_number):
        d = self.get_sale(invoice_number=invoice_number)
        s = d["sale"]
        ratio = (s["net_amount"] / s["subtotal"]) if s["subtotal"] else 1.0
        items = []
        for r in self.db.execute(
                "SELECT si.sale_item_id, si.product_id, p.product_code, p.product_name,"
                " si.quantity, si.unit_price,"
                " COALESCE((SELECT SUM(ri.quantity) FROM return_items ri"
                "           WHERE ri.sale_item_id = si.sale_item_id), 0) AS returned"
                " FROM sale_items si JOIN products p ON p.product_id = si.product_id"
                " WHERE si.sale_id = ? ORDER BY si.sale_item_id", (s["sale_id"],)):
            item = dict(r)
            item["returnable"] = item["quantity"] - item["returned"]
            items.append(item)
        return {"sale": s, "ratio": ratio, "items": items}

    def create_return(self, user_id, sale_id, quantities, reason=""):
        """quantities: {sale_item_id: quantity_to_return}. Stock is added back."""
        qtys = {int(k): int(v) for k, v in quantities.items() if int(v) > 0}
        if not qtys:
            raise POSError("Choose at least one item to return.")
        sale = self.get_sale(sale_id=sale_id)["sale"]
        ctx = self.get_return_context(sale["invoice_number"])
        by_id = {i["sale_item_id"]: i for i in ctx["items"]}
        with self._tx():
            lines, total = [], 0.0
            for sid, qty in qtys.items():
                item = by_id.get(sid)
                if item is None:
                    raise POSError("An item does not belong to this sale.")
                if qty > item["returnable"]:
                    raise POSError(f"Cannot return {qty} x {item['product_name']}: "
                                   f"only {item['returnable']} can still be returned.")
                refund = r2(qty * item["unit_price"] * ctx["ratio"])
                lines.append((item, qty, refund))
                total = r2(total + refund)
            cur = self.db.execute(
                "INSERT INTO sale_returns(sale_id, user_id, return_date, reason, total_refund)"
                " VALUES (?,?,?,?,?)",
                (sale_id, user_id, now_str(), (reason or "").strip() or None, total))
            return_id = cur.lastrowid
            for item, qty, refund in lines:
                self.db.execute(
                    "INSERT INTO return_items(return_id, sale_item_id, quantity, refund_amount)"
                    " VALUES (?,?,?,?)", (return_id, item["sale_item_id"], qty, refund))
                self._move(item["product_id"], user_id, "RETURN", qty, return_id,
                           f"Return for {sale['invoice_number']}")
            remaining = self.db.execute(
                "SELECT COALESCE(SUM(si.quantity - COALESCE((SELECT SUM(ri.quantity)"
                " FROM return_items ri WHERE ri.sale_item_id = si.sale_item_id), 0)), 0)"
                " FROM sale_items si WHERE si.sale_id = ?", (sale_id,)).fetchone()[0]
            self.db.execute("UPDATE sales SET sale_status = ? WHERE sale_id = ?",
                            ("RETURNED" if remaining == 0 else "PARTIALLY_RETURNED", sale_id))
        return {"return_id": return_id, "total_refund": total}

    def list_returns(self):
        return self.db.execute(
            "SELECT r.return_id, r.return_date, s.invoice_number, u.full_name AS cashier,"
            " r.total_refund, COALESCE(r.reason, '') AS reason"
            " FROM sale_returns r JOIN sales s ON s.sale_id = r.sale_id"
            " JOIN users u ON u.user_id = r.user_id ORDER BY r.return_id DESC LIMIT 500").fetchall()

    # --------------------------------------------------------------- purchases
    def create_purchase(self, user_id, supplier_id, items, invoice_number="", status="RECEIVED"):
        """items: iterable of (product_id, quantity, unit_cost)."""
        if status not in ("PENDING", "RECEIVED"):
            raise POSError("Invalid purchase status.")
        if not supplier_id:
            raise POSError("Please choose a supplier.")
        merged = {}
        for pid, qty, cost in items:
            qty = _num(qty, "Quantity", int, 1)
            cost = r2(_num(cost, "Unit cost"))
            key = (int(pid), cost)
            merged[key] = merged.get(key, 0) + qty
        if not merged:
            raise POSError("Add at least one product to the purchase.")
        with self._tx():
            total = r2(sum(q * c for (_, c), q in merged.items()))
            number = (invoice_number or "").strip() or self._next_number(
                "purchases", "invoice_number", "PUR")
            cur = self.db.execute(
                "INSERT INTO purchases(supplier_id, user_id, invoice_number, purchase_date,"
                " total_amount, status) VALUES (?,?,?,?,?,?)",
                (supplier_id, user_id, number, now_str(), total, status))
            purchase_id = cur.lastrowid
            for (pid, cost), qty in merged.items():
                self.db.execute(
                    "INSERT INTO purchase_items(purchase_id, product_id, quantity, unit_cost, subtotal)"
                    " VALUES (?,?,?,?,?)", (purchase_id, pid, qty, cost, r2(qty * cost)))
            if status == "RECEIVED":
                self._apply_purchase_stock(purchase_id, user_id)
        return purchase_id

    def _apply_purchase_stock(self, purchase_id, user_id):
        number = self.db.execute("SELECT invoice_number FROM purchases WHERE purchase_id=?",
                                 (purchase_id,)).fetchone()[0]
        for it in self.db.execute("SELECT * FROM purchase_items WHERE purchase_id=?", (purchase_id,)).fetchall():
            self._move(it["product_id"], user_id, "PURCHASE", it["quantity"], purchase_id, number)
            self.db.execute("UPDATE products SET buying_price=? WHERE product_id=?",
                            (it["unit_cost"], it["product_id"]))

    def receive_purchase(self, user_id, purchase_id):
        row = self.db.execute("SELECT status FROM purchases WHERE purchase_id=?", (purchase_id,)).fetchone()
        if row is None:
            raise POSError("Purchase not found.")
        if row["status"] != "PENDING":
            raise POSError("Only pending purchases can be received.")
        with self._tx():
            self.db.execute("UPDATE purchases SET status='RECEIVED' WHERE purchase_id=?", (purchase_id,))
            self._apply_purchase_stock(purchase_id, user_id)

    def cancel_purchase(self, purchase_id):
        row = self.db.execute("SELECT status FROM purchases WHERE purchase_id=?", (purchase_id,)).fetchone()
        if row is None:
            raise POSError("Purchase not found.")
        if row["status"] != "PENDING":
            raise POSError("Only pending purchases can be cancelled.")
        with self._tx():
            self.db.execute("UPDATE purchases SET status='CANCELLED' WHERE purchase_id=?", (purchase_id,))

    def list_purchases(self):
        return self.db.execute(
            "SELECT p.purchase_id, p.purchase_date, p.invoice_number, s.supplier_name,"
            " u.full_name AS user_name, p.total_amount, p.status FROM purchases p"
            " JOIN suppliers s ON s.supplier_id = p.supplier_id JOIN users u ON u.user_id = p.user_id"
            " ORDER BY p.purchase_id DESC LIMIT 500").fetchall()

    def get_purchase_items(self, purchase_id):
        return self.db.execute(
            "SELECT pi.*, p.product_code, p.product_name FROM purchase_items pi"
            " JOIN products p ON p.product_id = pi.product_id WHERE pi.purchase_id = ?"
            " ORDER BY pi.purchase_item_id", (purchase_id,)).fetchall()

    # ------------------------------------------------------------------- stock
    def adjust_stock(self, user_id, product_id, delta, remarks):
        delta = _num(delta, "Adjustment", int, -10**9)
        if delta == 0:
            raise POSError("The adjustment cannot be zero.")
        if not (remarks or "").strip():
            raise POSError("Please give a reason for the adjustment.")
        product = self.get_product(product_id)
        if product is None:
            raise POSError("Product not found.")
        if product["stock_qty"] + delta < 0:
            raise POSError(f"Stock cannot go below zero (current stock: {product['stock_qty']}).")
        with self._tx():
            self._move(product_id, user_id, "ADJUSTMENT", delta, None, remarks.strip())

    def list_movements(self, product_id=None, date_from=None, date_to=None, limit=500):
        sql = ("SELECT m.movement_id, m.movement_date, p.product_code, p.product_name,"
               " m.movement_type, m.quantity, m.reference_id, u.full_name AS user_name,"
               " COALESCE(m.remarks, '') AS remarks FROM stock_movements m"
               " JOIN products p ON p.product_id = m.product_id JOIN users u ON u.user_id = m.user_id"
               " WHERE 1=1")
        params = []
        if product_id:
            sql += " AND m.product_id = ?"
            params.append(product_id)
        if date_from:
            sql += " AND date(m.movement_date) >= ?"
            params.append(_date(date_from, "From date"))
        if date_to:
            sql += " AND date(m.movement_date) <= ?"
            params.append(_date(date_to, "To date"))
        return self.db.execute(sql + " ORDER BY m.movement_id DESC LIMIT ?", params + [limit]).fetchall()

    # ----------------------------------------------------------------- reports
    # Every report returns (column_names, rows, summary_text).
    def report_sales_by_day(self, date_from, date_to):
        d1, d2 = _date(date_from, "From date"), _date(date_to, "To date")
        sales = {r[0]: r for r in self.db.execute(
            "SELECT date(sale_date), COUNT(*), SUM(subtotal), SUM(discount), SUM(net_amount)"
            " FROM sales WHERE date(sale_date) BETWEEN ? AND ? GROUP BY date(sale_date)", (d1, d2))}
        refunds = {r[0]: r[1] for r in self.db.execute(
            "SELECT date(return_date), SUM(total_refund) FROM sale_returns"
            " WHERE date(return_date) BETWEEN ? AND ? GROUP BY date(return_date)", (d1, d2))}
        rows, totals = [], [0, 0.0, 0.0, 0.0, 0.0]
        for day in sorted(set(sales) | set(refunds)):
            _, n, sub, disc, net = sales.get(day, (day, 0, 0, 0, 0))
            ref = refunds.get(day, 0) or 0
            rows.append((day, n, f"{sub or 0:,.2f}", f"{disc or 0:,.2f}", f"{net or 0:,.2f}",
                         f"{ref:,.2f}", f"{(net or 0) - ref:,.2f}"))
            for i, v in enumerate((n, sub or 0, disc or 0, net or 0, ref)):
                totals[i] += v
        summary = (f"{totals[0]} invoices | Net sales {totals[3]:,.2f} | "
                   f"Refunds {totals[4]:,.2f} | Net after refunds {totals[3] - totals[4]:,.2f}")
        return (["Date", "Invoices", "Subtotal", "Discount", "Net sales", "Refunds", "Net after refunds"],
                rows, summary)

    def report_top_products(self, date_from, date_to):
        d1, d2 = _date(date_from, "From date"), _date(date_to, "To date")
        rows = [(r[0], r[1], r[2], f"{r[3]:,.2f}") for r in self.db.execute(
            "SELECT p.product_code, p.product_name, SUM(si.quantity), SUM(si.subtotal)"
            " FROM sale_items si JOIN sales s ON s.sale_id = si.sale_id"
            " JOIN products p ON p.product_id = si.product_id"
            " WHERE date(s.sale_date) BETWEEN ? AND ? GROUP BY p.product_id"
            " ORDER BY SUM(si.quantity) DESC LIMIT 25", (d1, d2))]
        return (["Code", "Product", "Qty sold", "Sales value"], rows,
                "Top 25 products by quantity sold (before returns)")

    def report_payment_methods(self, date_from, date_to):
        d1, d2 = _date(date_from, "From date"), _date(date_to, "To date")
        data = self.db.execute(
            "SELECT pay.payment_method, COUNT(*), SUM(pay.amount) FROM payments pay"
            " JOIN sales s ON s.sale_id = pay.sale_id WHERE date(s.sale_date) BETWEEN ? AND ?"
            " GROUP BY pay.payment_method ORDER BY SUM(pay.amount) DESC", (d1, d2)).fetchall()
        rows = [(r[0], r[1], f"{r[2]:,.2f}") for r in data]
        return (["Payment method", "Payments", "Amount"], rows,
                f"Total collected {sum(r[2] for r in data):,.2f}")

    def report_low_stock(self, *_):
        rows = [(r["product_code"], r["product_name"], r["category_name"], r["stock_qty"], r["reorder_level"])
                for r in self.list_products(low_only=True)]
        return (["Code", "Product", "Category", "In stock", "Reorder level"], rows,
                f"{len(rows)} product(s) at or below their reorder level")

    def report_stock_movements(self, date_from, date_to):
        rows = [(m["movement_date"], m["product_code"], m["product_name"], m["movement_type"],
                 m["quantity"], m["user_name"], m["remarks"])
                for m in self.list_movements(date_from=date_from, date_to=date_to, limit=5000)]
        return (["Date", "Code", "Product", "Type", "Qty", "User", "Remarks"], rows,
                f"{len(rows)} movement(s)")

    # --------------------------------------------------------------- dashboard
    def dashboard_years(self):
        """Sorted list of years with sales/returns plus the current year."""
        years = {datetime.now().year}
        for row in self.db.execute("SELECT DISTINCT substr(sale_date, 1, 4) FROM sales"):
            if row[0] and row[0].isdigit():
                years.add(int(row[0]))
        for row in self.db.execute("SELECT DISTINCT substr(return_date, 1, 4) FROM sale_returns"):
            if row[0] and row[0].isdigit():
                years.add(int(row[0]))
        return sorted(years, reverse=True)

    def dashboard_summary(self, year=None, month=None):
        """Monthly sales analytics, 12-month trend, daily breakdown, and inventory alerts."""
        now = datetime.now()
        year = now.year if year is None else _num(year, "Year", int, 2000)
        month = now.month if month is None else _num(month, "Month", int, 1)
        if not 1 <= month <= 12:
            raise POSError("Month must be between 1 and 12.")

        ym = f"{year:04d}-{month:02d}"
        prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
        prev_ym = f"{prev_year:04d}-{prev_month:02d}"
        today = now.strftime("%Y-%m-%d")

        def _month_totals(target_ym):
            s = self.db.execute(
                "SELECT COUNT(*), COALESCE(SUM(subtotal), 0), COALESCE(SUM(discount), 0),"
                " COALESCE(SUM(net_amount), 0) FROM sales WHERE substr(sale_date, 1, 7) = ?",
                (target_ym,),
            ).fetchone()
            ref = self.db.execute(
                "SELECT COALESCE(SUM(total_refund), 0) FROM sale_returns"
                " WHERE substr(return_date, 1, 7) = ?",
                (target_ym,),
            ).fetchone()[0]
            return s[0], r2(s[1]), r2(s[2]), r2(s[3]), r2(ref)

        inv_cnt, gross, disc, net, refunds = _month_totals(ym)
        net_after = r2(net - refunds)
        avg_bill = r2(net / inv_cnt) if inv_cnt else 0.0

        prev_cnt, _, _, prev_net, prev_ref = _month_totals(prev_ym)
        prev_net_after = r2(prev_net - prev_ref)
        if prev_net_after > 0:
            growth_pct = round(((net_after - prev_net_after) / prev_net_after) * 100.0, 1)
        else:
            growth_pct = None

        sold_cost = self.db.execute(
            "SELECT COALESCE(SUM(si.quantity * p.buying_price), 0)"
            " FROM sale_items si JOIN sales s ON s.sale_id = si.sale_id"
            " JOIN products p ON p.product_id = si.product_id"
            " WHERE substr(s.sale_date, 1, 7) = ?",
            (ym,),
        ).fetchone()[0]
        returned_cost = self.db.execute(
            "SELECT COALESCE(SUM(ri.quantity * p.buying_price), 0)"
            " FROM return_items ri JOIN sale_returns sr ON sr.return_id = ri.return_id"
            " JOIN sale_items si ON si.sale_item_id = ri.sale_item_id"
            " JOIN products p ON p.product_id = si.product_id"
            " WHERE substr(sr.return_date, 1, 7) = ?",
            (ym,),
        ).fetchone()[0]
        est_profit = r2(net_after - (sold_cost - returned_cost))

        t_sales = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(net_amount), 0) FROM sales WHERE substr(sale_date, 1, 10) = ?",
            (today,),
        ).fetchone()
        t_ref = self.db.execute(
            "SELECT COALESCE(SUM(total_refund), 0) FROM sale_returns WHERE substr(return_date, 1, 10) = ?",
            (today,),
        ).fetchone()[0]

        inv_health = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN stock_qty <= reorder_level THEN 1 ELSE 0 END), 0),"
            " COALESCE(SUM(CASE WHEN stock_qty <= 0 THEN 1 ELSE 0 END), 0) FROM products"
        ).fetchone()

        # 12-month series for selected year
        yr_str = f"{year:04d}"
        yr_sales = {
            int(r[0]): (r[1], r[2])
            for r in self.db.execute(
                "SELECT substr(sale_date, 6, 2), COUNT(*), COALESCE(SUM(net_amount), 0)"
                " FROM sales WHERE substr(sale_date, 1, 4) = ? GROUP BY substr(sale_date, 6, 2)",
                (yr_str,),
            )
        }
        yr_refunds = {
            int(r[0]): r[1]
            for r in self.db.execute(
                "SELECT substr(return_date, 6, 2), COALESCE(SUM(total_refund), 0)"
                " FROM sale_returns WHERE substr(return_date, 1, 4) = ? GROUP BY substr(return_date, 6, 2)",
                (yr_str,),
            )
        }
        monthly_series = []
        for m in range(1, 13):
            m_cnt, m_net = yr_sales.get(m, (0, 0.0))
            m_ref = yr_refunds.get(m, 0.0)
            monthly_series.append({
                "month": m,
                "label": calendar.month_abbr[m],
                "invoices": m_cnt,
                "net_sales": r2(m_net),
                "refunds": r2(m_ref),
                "net_after_refunds": r2(m_net - m_ref),
            })

        # Daily series for selected month
        days_in_month = calendar.monthrange(year, month)[1]
        dy_sales = {
            int(r[0]): (r[1], r[2])
            for r in self.db.execute(
                "SELECT substr(sale_date, 9, 2), COUNT(*), COALESCE(SUM(net_amount), 0)"
                " FROM sales WHERE substr(sale_date, 1, 7) = ? GROUP BY substr(sale_date, 9, 2)",
                (ym,),
            )
        }
        dy_refunds = {
            int(r[0]): r[1]
            for r in self.db.execute(
                "SELECT substr(return_date, 9, 2), COALESCE(SUM(total_refund), 0)"
                " FROM sale_returns WHERE substr(return_date, 1, 7) = ? GROUP BY substr(return_date, 9, 2)",
                (ym,),
            )
        }
        daily_series = []
        for d in range(1, days_in_month + 1):
            d_cnt, d_net = dy_sales.get(d, (0, 0.0))
            d_ref = dy_refunds.get(d, 0.0)
            daily_series.append({
                "day": d,
                "date": f"{ym}-{d:02d}",
                "invoices": d_cnt,
                "net_sales": r2(d_net),
                "refunds": r2(d_ref),
                "net_after_refunds": r2(d_net - d_ref),
            })

        top_products = [
            {"code": r[0], "name": r[1], "qty": r[2], "value": r2(r[3])}
            for r in self.db.execute(
                "SELECT p.product_code, p.product_name, SUM(si.quantity), SUM(si.subtotal)"
                " FROM sale_items si JOIN sales s ON s.sale_id = si.sale_id"
                " JOIN products p ON p.product_id = si.product_id"
                " WHERE substr(s.sale_date, 1, 7) = ? GROUP BY p.product_id"
                " ORDER BY SUM(si.subtotal) DESC, SUM(si.quantity) DESC LIMIT 6",
                (ym,),
            )
        ]

        payment_methods = [
            {"method": r[0], "count": r[1], "amount": r2(r[2])}
            for r in self.db.execute(
                "SELECT pay.payment_method, COUNT(*), SUM(pay.amount)"
                " FROM payments pay JOIN sales s ON s.sale_id = pay.sale_id"
                " WHERE substr(s.sale_date, 1, 7) = ? GROUP BY pay.payment_method"
                " ORDER BY SUM(pay.amount) DESC",
                (ym,),
            )
        ]

        recent_sales = [
            {
                "sale_id": r["sale_id"],
                "invoice_number": r["invoice_number"],
                "sale_date": r["sale_date"],
                "customer_name": r["customer_name"],
                "net_amount": r2(r["net_amount"]),
                "sale_status": r["sale_status"],
            }
            for r in self.db.execute(
                "SELECT s.sale_id, s.invoice_number, s.sale_date, s.net_amount, s.sale_status,"
                " COALESCE(c.customer_name, 'Walk-in') AS customer_name"
                " FROM sales s LEFT JOIN customers c ON c.customer_id = s.customer_id"
                " WHERE substr(s.sale_date, 1, 7) = ? ORDER BY s.sale_id DESC LIMIT 8",
                (ym,),
            )
        ]

        return {
            "year": year,
            "month": month,
            "month_label": calendar.month_name[month],
            "kpis": {
                "invoice_count": inv_cnt,
                "gross_sales": gross,
                "discounts": disc,
                "net_sales": net,
                "refunds": refunds,
                "net_after_refunds": net_after,
                "avg_bill": avg_bill,
                "est_profit": est_profit,
                "prev_net_after_refunds": prev_net_after,
                "prev_invoice_count": prev_cnt,
                "growth_pct": growth_pct,
                "today_invoices": t_sales[0],
                "today_net": r2(t_sales[1] - t_ref),
                "today_refunds": r2(t_ref),
                "total_products": inv_health[0],
                "low_stock_count": inv_health[1],
                "out_of_stock_count": inv_health[2],
            },
            "monthly_series": monthly_series,
            "daily_series": daily_series,
            "top_products": top_products,
            "payment_methods": payment_methods,
            "recent_sales": recent_sales,
        }

    # --------------------------------------------------------------- settings
    def get_setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row is not None else default

    def set_setting(self, key, value):
        with self._tx():
            self.db.execute(
                "INSERT INTO settings(key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )
