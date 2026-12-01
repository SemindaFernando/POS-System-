import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from pos_system import POSDatabase, POSHandler
from http.server import ThreadingHTTPServer


class POSDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.db = POSDatabase(self.directory / "pos.sqlite3")

    def tearDown(self):
        self.temporary_directory.cleanup()

    def add_product(self, **overrides):
        values = {
            "part_number": "BRK-01",
            "model": "Honda Wave 110",
            "name": "Brake pad",
            "barcode": "123456789",
            "price": 25,
            "cost": 10,
            "stock": 10,
            "low_stock": 2,
        }
        values.update(overrides)
        self.db.save_product(values)
        return self.db.products()[0]

    def test_owner_and_cashier_passwords_are_authenticated_with_roles(self):
        self.assertFalse(self.db.has_users())
        self.db.create_owner("shopowner", "long-owner-password")
        self.db.create_user("cashier", "long-cashier-password", "cashier")
        self.assertEqual(self.db.authenticate("shopowner", "long-owner-password")["role"], "owner")
        self.assertEqual(self.db.authenticate("cashier", "long-cashier-password")["role"], "cashier")
        self.assertIsNone(self.db.authenticate("cashier", "wrong-password"))
        with self.assertRaises(ValueError):
            self.db.create_owner("second-owner", "long-owner-password")

    def test_search_matches_part_number_model_name_and_barcode(self):
        self.add_product()
        for query in ("BRK-01", "Honda Wave", "Brake pad", "123456789"):
            with self.subTest(query=query):
                self.assertEqual(len(self.db.products(query)), 1)

    def test_low_stock_alert_is_independent_of_search_and_rejects_fractional_stock(self):
        product = self.add_product(stock=1, low_stock=2)
        self.assertEqual(self.db.low_stock_products()[0]["id"], product["id"])
        with self.assertRaisesRegex(ValueError, "whole number"):
            self.db.save_product({
                "part_number": "FRACTIONAL",
                "name": "Invalid stock",
                "price": 1,
                "stock": 1.5,
            })

    def test_sale_reduces_stock_and_tracks_customer_credit(self):
        product = self.add_product()
        sale = self.db.create_sale(
            [{"product_id": product["id"], "quantity": 2}],
            customer_name="A. Customer",
            customer_phone="555-0101",
            amount_paid=20,
        )
        self.assertEqual(sale["total"], 50)
        self.assertEqual(sale["balance"], 30)
        self.assertEqual(self.db.products()[0]["stock"], 8)
        customer = self.db.customers_with_credit()[0]
        self.assertEqual(customer["balance"], 30)
        self.db.record_credit_payment(customer["id"], 15)
        self.assertEqual(self.db.customers_with_credit()[0]["balance"], 15)

    def test_sale_with_insufficient_stock_does_not_create_sale_or_change_stock(self):
        product = self.add_product(stock=1)
        with self.assertRaisesRegex(ValueError, "Not enough stock"):
            self.db.create_sale([{"product_id": product["id"], "quantity": 2}])
        self.assertEqual(self.db.products()[0]["stock"], 1)
        with self.db.connect() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM sales").fetchone()[0], 0)

    def test_grn_increases_stock_and_updates_cost(self):
        product = self.add_product(stock=2)
        grn = self.db.create_grn(
            "Bike Parts Supplier",
            "555-0102",
            [{"product_id": product["id"], "quantity": 5, "unit_cost": 12}],
        )
        updated = self.db.products()[0]
        self.assertTrue(grn["reference"].startswith("GRN-"))
        self.assertEqual(grn["total"], 60)
        self.assertEqual(updated["stock"], 7)
        self.assertEqual(updated["cost"], 12)

    def test_backup_is_a_valid_database_copy(self):
        self.add_product()
        backup = self.db.backup(self.directory / "backups")
        with sqlite3.connect(backup) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM products").fetchone()[0], 1)

    def test_owner_and_cashier_permissions_are_enforced_by_http_api(self):
        POSHandler.db = self.db
        POSHandler.sessions = {}
        server = ThreadingHTTPServer(("127.0.0.1", 0), POSHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection(*server.server_address)

        def request(path, payload=None, cookie=None):
            headers = {"Content-Type": "application/json"}
            if cookie:
                headers["Cookie"] = cookie
            body = json.dumps(payload) if payload is not None else None
            connection.request("POST", path, body=body, headers=headers)
            response = connection.getresponse()
            result = json.loads(response.read())
            return response.status, result, response.getheader("Set-Cookie")

        try:
            status, _, owner_cookie = request(
                "/api/setup",
                {"username": "owner", "password": "secure-owner-password"},
            )
            self.assertEqual(status, 200)
            owner_cookie = owner_cookie.split(";", 1)[0]
            self.assertEqual(
                request(
                    "/api/users",
                    {"username": "cashier", "password": "secure-cashier-password", "role": "cashier"},
                    owner_cookie,
                )[0],
                201,
            )
            cashier_cookie = request(
                "/api/login",
                {"username": "cashier", "password": "secure-cashier-password"},
            )[2].split(";", 1)[0]
            self.assertEqual(
                request(
                    "/api/products",
                    {"part_number": "DENIED", "name": "Denied part", "price": 10},
                    cashier_cookie,
                )[0],
                403,
            )
            self.assertEqual(
                request(
                    "/api/products",
                    {"part_number": "ALLOWED", "name": "Allowed part", "price": 10, "stock": 1},
                    owner_cookie,
                )[0],
                201,
            )
            self.assertEqual(
                request(
                    "/api/sales",
                    {"items": [{"product_id": 1, "quantity": 1}]},
                    cashier_cookie,
                )[0],
                201,
            )
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            POSHandler.sessions.clear()


if __name__ == "__main__":
    unittest.main()
