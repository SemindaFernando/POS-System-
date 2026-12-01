# Simple POS System (Desktop)

Python + Tkinter + SQLite. **No extra packages to install**; everything uses Python's standard library.
The database matches your ER diagram (15 tables).

## Run

1. Install Python 3.10+ (python.org installer on Windows/macOS includes Tkinter; on Ubuntu/Debian: `sudo apt install python3-tk`).
2. In this folder run:

   ```
   python main.py
   ```

The first run creates `pos.db` next to `main.py` with sample products. Use `python main.py --no-demo` for an empty system, or `--db D:\shop\pos.db` to choose where the database lives.

**Default logins (change these passwords in the Users tab first!)**

| Username | Password    | Role    |
|----------|-------------|---------|
| admin    | admin123    | Admin   |
| cashier  | cashier123  | Cashier |

## What's in it

| Tab | Who | What it does |
|-----|-----|--------------|
| POS | all | Barcode/name search, cart, discount, payment method, change calculation, receipt (save/copy) |
| Sales | all | Sales history by date/invoice, reprint receipts |
| Products | all (edit: Admin/Manager) | Products with category/brand, prices, reorder level; low stock shown in red |
| Customers | all | Customer list (sales can also be walk-in) |
| Returns | all | Look up an invoice, return some/all items, refund calculated after the discount, stock added back |
| Purchases | Admin/Manager | Supplier purchases: save as Received (stock added) or Pending, receive later, or cancel |
| Stock | Admin/Manager | Stock levels, manual adjustments with a reason, full movement history |
| Suppliers, Catalog | Admin/Manager | Suppliers, categories, brands |
| Reports | Admin/Manager | Sales by day (with refunds), top products, payment methods, low stock, stock movements; export to CSV |
| Users | Admin | Users, roles, password reset, activate/deactivate |

## Business rules

- Prices on a sale always come from the database; stock can never go negative.
- Every stock change (sale, purchase, return, adjustment) writes a row to `stock_movements`. Quantities are signed (sale = negative) and `reference_id` points to the sale/purchase/return.
- Sales, returns and purchases are saved as one transaction; if anything fails nothing is saved.
- Invoice numbers look like `INV-20261201-0001`.
- Refund per item = quantity x unit price x (net / subtotal) so discounts are shared fairly.
- Records with history (products, customers, categories...) cannot be deleted; deactivate users instead.
- Passwords are stored as salted PBKDF2 hashes. Keep the role names `Admin`, `Manager`, `Cashier` as they are; tab access is based on them (custom roles get Cashier access).

## Notes

- Table names: `users` (not `user`) and `sale_returns` (not `return`) because those are reserved words in many SQL databases.
- Shop name and currency on receipts: edit `SHOP_NAME`, `SHOP_ADDRESS`, `CURRENCY` at the top of `pos/services.py`.
- Backup = copy `pos.db`.
- Money is stored as 2-decimal numbers, which is fine for a single-shop system.

## Tests

```
python -m unittest discover -s tests
```

16 tests cover login, sales, stock, purchases, returns, adjustments, master data and reports.
