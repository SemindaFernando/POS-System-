import unittest

from pos.database import connect, init_schema
from pos.services import POSService, POSError


class LogicTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        init_schema(self.conn, demo=True)
        self.svc = POSService(self.conn)
        self.admin = self.svc.authenticate("admin", "admin123")
        self.uid = self.admin["user_id"]

    def tearDown(self):
        self.conn.close()

    def product(self, code):
        return self.svc.find_product_by_code(code)

    # ---- auth / users
    def test_login(self):
        self.assertEqual(self.admin["role_name"], "Admin")
        with self.assertRaises(POSError):
            self.svc.authenticate("admin", "wrong")
        with self.assertRaises(POSError):
            self.svc.authenticate("nobody", "x")

    def test_inactive_user_cannot_login(self):
        cashier = self.svc.authenticate("cashier", "cashier123")
        self.svc.save_user({"full_name": "Default Cashier", "username": "cashier",
                            "role_id": cashier["role_id"], "status": "INACTIVE"}, cashier["user_id"])
        with self.assertRaises(POSError):
            self.svc.authenticate("cashier", "cashier123")

    def test_cannot_remove_last_admin(self):
        with self.assertRaises(POSError):
            self.svc.save_user({"full_name": "x", "username": "admin",
                                "role_id": self.admin["role_id"], "status": "INACTIVE"}, self.uid)

    def test_password_change(self):
        self.svc.set_password(self.uid, "newpass1")
        self.svc.authenticate("admin", "newpass1")
        with self.assertRaises(POSError):
            self.svc.set_password(self.uid, "123")

    # ---- products
    def test_product_crud_and_opening_stock(self):
        cat = self.svc.choices("categories")[0][0]
        pid = self.svc.save_product({"category_id": cat, "product_code": "T1", "product_name": "Test",
                                     "buying_price": "10", "selling_price": "15",
                                     "stock_qty": "5", "reorder_level": "2", "barcode": ""}, None, self.uid)
        self.assertEqual(self.svc.get_product(pid)["stock_qty"], 5)
        self.assertEqual(self.svc.list_movements(pid)[0]["movement_type"], "ADJUSTMENT")
        with self.assertRaises(POSError):   # duplicate code
            self.svc.save_product({"category_id": cat, "product_code": "T1", "product_name": "Dup"}, None, self.uid)
        # editing never touches stock
        self.svc.save_product({"category_id": cat, "product_code": "T1", "product_name": "Test 2",
                               "buying_price": "11", "selling_price": "16", "stock_qty": "999",
                               "reorder_level": "2"}, pid)
        self.assertEqual(self.svc.get_product(pid)["stock_qty"], 5)

    def test_cannot_delete_product_with_history(self):
        with self.assertRaises(POSError):
            self.svc.delete_product(self.product("BEV001")["product_id"])

    def test_barcode_lookup(self):
        self.assertEqual(self.product("4790000000011")["product_code"], "BEV001")
        self.assertIsNone(self.product("nope"))

    # ---- sales
    def test_sale_reduces_stock_and_records_everything(self):
        p = self.product("BEV001")
        before = p["stock_qty"]
        res = self.svc.create_sale(self.uid, [(p["product_id"], 3)], discount=20,
                                   payment_method="Card", tendered=900)
        self.assertEqual(res["net_amount"], 3 * 290 - 20)
        self.assertEqual(res["change"], 900 - 850)
        self.assertEqual(self.product("BEV001")["stock_qty"], before - 3)
        d = self.svc.get_sale(res["sale_id"])
        self.assertEqual(d["payments"][0]["payment_method"], "Card")
        self.assertEqual(d["sale"]["sale_status"], "COMPLETED")
        mv = self.svc.list_movements(p["product_id"])[0]
        self.assertEqual((mv["movement_type"], mv["quantity"], mv["reference_id"]),
                         ("SALE", -3, res["sale_id"]))
        self.assertIn(res["invoice_number"], self.svc.receipt_text(res["sale_id"], tendered=900))

    def test_invoice_numbers_increment(self):
        pid = self.product("STN002")["product_id"]
        a = self.svc.create_sale(self.uid, [(pid, 1)])["invoice_number"]
        b = self.svc.create_sale(self.uid, [(pid, 1)])["invoice_number"]
        self.assertNotEqual(a, b)
        self.assertTrue(a.endswith("0001") and b.endswith("0002"))

    def test_sale_validation_leaves_no_trace(self):
        p = self.product("SNK002")   # stock 8
        with self.assertRaises(POSError):
            self.svc.create_sale(self.uid, [(p["product_id"], 9)])
        with self.assertRaises(POSError):
            self.svc.create_sale(self.uid, [])
        with self.assertRaises(POSError):
            self.svc.create_sale(self.uid, [(p["product_id"], 1)], discount=10**6)
        with self.assertRaises(POSError):
            self.svc.create_sale(self.uid, [(p["product_id"], 1)], tendered=1)
        self.assertEqual(self.product("SNK002")["stock_qty"], 8)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0], 0)

    def test_duplicate_cart_lines_are_merged_for_stock_check(self):
        p = self.product("SNK002")   # stock 8
        with self.assertRaises(POSError):
            self.svc.create_sale(self.uid, [(p["product_id"], 5), (p["product_id"], 5)])

    # ---- returns
    def test_partial_then_full_return_with_discount(self):
        p = self.product("BEV002")  # price 90
        before = p["stock_qty"]
        res = self.svc.create_sale(self.uid, [(p["product_id"], 4)], discount=36)  # 360 -> 324
        ctx = self.svc.get_return_context(res["invoice_number"])
        item = ctx["items"][0]
        out = self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 1}, "damaged")
        self.assertEqual(out["total_refund"], 81.0)          # 90 * (324/360)
        self.assertEqual(self.product("BEV002")["stock_qty"], before - 3)
        self.assertEqual(self.svc.get_sale(res["sale_id"])["sale"]["sale_status"], "PARTIALLY_RETURNED")
        with self.assertRaises(POSError):                    # only 3 left
            self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 4})
        self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 3})
        self.assertEqual(self.product("BEV002")["stock_qty"], before)
        self.assertEqual(self.svc.get_sale(res["sale_id"])["sale"]["sale_status"], "RETURNED")
        with self.assertRaises(POSError):
            self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 1})
        self.assertEqual(len(self.svc.list_returns()), 2)

    # ---- purchases
    def test_purchase_received_pending_cancel(self):
        sup = self.svc.choices("suppliers")[0][0]
        p = self.product("GRC001")
        before = p["stock_qty"]
        self.svc.create_purchase(self.uid, sup, [(p["product_id"], 10, 200)], "S-1", "RECEIVED")
        now = self.product("GRC001")
        self.assertEqual(now["stock_qty"], before + 10)
        self.assertEqual(now["buying_price"], 200)

        pid = self.svc.create_purchase(self.uid, sup, [(p["product_id"], 5, 205)], "S-2", "PENDING")
        self.assertEqual(self.product("GRC001")["stock_qty"], before + 10)   # not yet
        self.svc.receive_purchase(self.uid, pid)
        self.assertEqual(self.product("GRC001")["stock_qty"], before + 15)
        with self.assertRaises(POSError):
            self.svc.receive_purchase(self.uid, pid)                           # no double receive

        pid2 = self.svc.create_purchase(self.uid, sup, [(p["product_id"], 5, 205)], "", "PENDING")
        self.svc.cancel_purchase(pid2)
        with self.assertRaises(POSError):
            self.svc.receive_purchase(self.uid, pid2)
        self.assertEqual(self.product("GRC001")["stock_qty"], before + 15)
        self.assertEqual(self.svc.get_purchase_items(pid)[0]["subtotal"], 1025.0)

    # ---- stock
    def test_adjustments(self):
        pid = self.product("STN001")["product_id"]
        start = self.product("STN001")["stock_qty"]
        self.svc.adjust_stock(self.uid, pid, -4, "broken")
        self.assertEqual(self.product("STN001")["stock_qty"], start - 4)
        with self.assertRaises(POSError):
            self.svc.adjust_stock(self.uid, pid, -10**6, "too much")
        with self.assertRaises(POSError):
            self.svc.adjust_stock(self.uid, pid, 5, "")
        with self.assertRaises(POSError):
            self.svc.adjust_stock(self.uid, pid, 0, "zero")

    # ---- master data
    def test_master_data(self):
        cid = self.svc.save_row("customers", {"customer_name": " Test Cust ", "phone": ""})
        self.assertEqual(self.svc.list_rows("customers", "Test")[0]["customer_name"], "Test Cust")
        self.svc.delete_row("customers", cid)
        with self.assertRaises(POSError):
            self.svc.save_row("customers", {"customer_name": "  "})
        with self.assertRaises(POSError):   # category in use by products
            self.svc.delete_row("categories", self.svc.choices("categories")[0][0])

    # ---- reports
    def test_reports(self):
        p = self.product("BEV001")
        res = self.svc.create_sale(self.uid, [(p["product_id"], 2)])
        item = self.svc.get_return_context(res["invoice_number"])["items"][0]
        self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 1})
        today = self.conn.execute("SELECT date('now','localtime')").fetchone()[0]
        cols, rows, summary = self.svc.report_sales_by_day(today, today)
        self.assertEqual(len(cols), len(rows[0]))
        self.assertIn("Net sales 580.00", summary)
        self.assertIn("Refunds 290.00", summary)
        self.assertEqual(self.svc.report_top_products(today, today)[1][0][2], 2)
        self.assertEqual(self.svc.report_payment_methods(today, today)[1][0][0], "Cash")
        self.assertTrue(any(r[0] == "SNK002" for r in self.svc.report_low_stock()[1]))
        self.assertGreater(len(self.svc.report_stock_movements(today, today)[1]), 0)
        with self.assertRaises(POSError):
            self.svc.report_sales_by_day("bad", today)

    # ---- dashboard
    def test_dashboard_monthly_summary(self):
        p = self.product("BEV001")  # buy 220, sell 290
        res = self.svc.create_sale(self.uid, [(p["product_id"], 3)], discount=20, payment_method="Card")
        item = self.svc.get_return_context(res["invoice_number"])["items"][0]
        self.svc.create_return(self.uid, res["sale_id"], {item["sale_item_id"]: 1}, "damaged")

        now_year, now_month = map(int, self.conn.execute("SELECT strftime('%Y', 'now', 'localtime'), strftime('%m', 'now', 'localtime')").fetchone())
        data = self.svc.dashboard_summary(now_year, now_month)
        k = data["kpis"]
        self.assertEqual(k["invoice_count"], 1)
        self.assertEqual(k["gross_sales"], 870.0)
        self.assertEqual(k["discounts"], 20.0)
        self.assertEqual(k["net_sales"], 850.0)
        self.assertGreater(k["refunds"], 0)
        self.assertEqual(len(data["monthly_series"]), 12)
        self.assertEqual(data["monthly_series"][now_month - 1]["invoices"], 1)
        self.assertGreaterEqual(len(data["daily_series"]), 28)
        self.assertEqual(data["top_products"][0]["code"], "BEV001")
        self.assertEqual(data["payment_methods"][0]["method"], "Card")
        self.assertEqual(len(data["recent_sales"]), 1)
        self.assertIn(now_year, self.svc.dashboard_years())
        with self.assertRaises(POSError):
            self.svc.dashboard_summary(now_year, 13)


if __name__ == "__main__":
    unittest.main()
