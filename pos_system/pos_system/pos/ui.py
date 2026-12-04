"""Modern rounded Tkinter user interface. All business rules live in services.py."""
import calendar
import csv
import functools
import tkinter as tk
from datetime import date, datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

from .services import CURRENCY, PAYMENT_METHODS, POSError, SHOP_NAME, r2
from .widgets import (
    DONUT_PALETTE,
    MONO_FONT,
    THEME,
    BarChartCanvas,
    DonutChartCanvas,
    ModernScrollbar,
    PillBadge,
    RoundedButton,
    RoundedCard,
    RoundedEntry,
    RoundedSelect,
    RoundedTable,
    ScrollablePage,
    draw_rounded_rect,
    font,
    install_touch_and_wheel_scroll,
    money,
    set_theme_mode,
)

APP_TITLE = "Bike Spare Parts POS"

# Which views each role can see. Unknown (custom) roles get the Cashier set.
ALL_TABS = [
    "Dashboard", "POS", "Sales", "Products", "Customers",
    "Returns", "Purchases", "Stock", "Suppliers", "Catalog", "Reports", "Users",
]
ACCESS = {
    "Admin": set(ALL_TABS),
    "Manager": set(ALL_TABS) - {"Users"},
    "Cashier": {"POS", "Sales", "Products", "Customers", "Returns"},
}
NAV_META = {
    "Dashboard": ("◫", "Dashboard", "Monthly sales overview, trends, and KPIs"),
    "POS": ("⊞", "POS Billing", "Scan items, manage cart, and issue receipts"),
    "Sales": ("▤", "Sales History", "Search invoices and reprint receipts"),
    "Products": ("◩", "Products", "Manage catalog items, pricing, and reorder levels"),
    "Customers": ("◉", "Customers", "Manage customer directory"),
    "Returns": ("↺", "Returns", "Process partial or full invoice returns"),
    "Purchases": ("⇣", "Purchases", "Create and receive supplier stock orders"),
    "Stock": ("⊟", "Stock", "Monitor inventory levels and stock movements"),
    "Suppliers": ("◈", "Suppliers", "Manage vendor contacts and details"),
    "Catalog": ("◷", "Catalog", "Organize product categories and brands"),
    "Reports": ("▥", "Reports", "Generate business reports and export CSV"),
    "Users": ("⚙", "Users & Roles", "Manage staff accounts and role permissions"),
}


# ----------------------------------------------------------------------- helpers
def money_cur(value) -> str:
    return f"{CURRENCY} {money(value)}"


def safe(func):
    """Show POSError messages to the user instead of crashing the callback."""
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            return func(self, *args, **kwargs)
        except POSError as err:
            messagebox.showwarning("Cannot continue", str(err), parent=self)
    return wrapper


def setup_styles(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=font(10), background=THEME["bg_app"], foreground=THEME["text"])
    style.configure("TCombobox", fieldbackground=THEME["input_bg"], background=THEME["input_bg"],
                    foreground=THEME["text"], bordercolor=THEME["border_strong"],
                    arrowsize=14, padding=(8, 6))
    style.map("TCombobox", fieldbackground=[("readonly", THEME["input_bg"])],
              selectbackground=[("readonly", THEME["input_bg"])],
              selectforeground=[("readonly", THEME["text"])])

    style.configure("TCheckbutton", background=THEME["bg_card"], foreground=THEME["text"], font=font(9))
    style.map("TCheckbutton", background=[("active", THEME["bg_card"])])

    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Treeview",
                    background=THEME["bg_card"],
                    fieldbackground=THEME["bg_card"],
                    foreground=THEME["text"],
                    rowheight=36,
                    borderwidth=0,
                    relief="flat",
                    font=font(10))
    style.configure("Treeview.Heading",
                    background=THEME["bg_table_head"],
                    foreground=THEME["text"],
                    font=font(9, "bold"),
                    padding=(10, 10),
                    relief="flat",
                    borderwidth=0)
    style.map("Treeview.Heading", background=[("active", THEME["border"])])
    style.map("Treeview",
              background=[("selected", THEME["primary_soft"])],
              foreground=[("selected", THEME["text"])])


def make_tree(parent, columns, height=12):
    """Modern rounded bordered Treeview with zebra rows, hover highlight, and ModernScrollbar."""
    frame = RoundedTable(
        parent,
        bg_parent=THEME["bg_card"],
        radius=12,
        border_color=THEME["border"],
        fill_color=THEME["bg_card"],
        init_height=46 + height * 36 + 14,
    )
    tree = ttk.Treeview(frame.inner, columns=[c[0] for c in columns], show="headings",
                        height=height, selectmode="browse")
    for key, heading, width, anchor in columns:
        tree.heading(key, text=heading, anchor=anchor)
        tree.column(key, width=width, minwidth=max(45, width // 2), anchor=anchor, stretch=True)
    scroll = ModernScrollbar(frame.inner, command=tree.yview, bg_parent=THEME["bg_card"], width=10)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y", padx=(4, 0))

    tree.tag_configure("odd", background=THEME["bg_card"])
    tree.tag_configure("even", background=THEME["bg_subtle"])
    tree.tag_configure("ok", foreground=THEME["success"], background=THEME["success_soft"])
    tree.tag_configure("warn", foreground=THEME["warning_text"], background=THEME["warning_soft"])
    tree.tag_configure("low", foreground=THEME["danger"], background=THEME["danger_soft"])
    tree.tag_configure("out", foreground=THEME["text_secondary"], background=THEME["bg_subtle"])
    tree.tag_configure("hover", background=THEME["navy_soft"])

    tree._hover_iid = None
    tree._saved_tags = None

    def _restore_hover():
        prev = tree._hover_iid
        if prev and tree.exists(prev) and tree._saved_tags is not None:
            tree.item(prev, tags=tree._saved_tags)
        tree._hover_iid = None
        tree._saved_tags = None

    def _on_motion(event):
        iid = tree.identify_row(event.y)
        if iid == tree._hover_iid:
            return
        _restore_hover()
        if iid and tree.exists(iid):
            base = tuple(t for t in tree.item(iid, "tags") if t != "hover")
            tree._hover_iid = iid
            tree._saved_tags = base
            if "low" not in base:
                tree.item(iid, tags=base + ("hover",))

    tree.bind("<Motion>", _on_motion, add="+")
    tree.bind("<Leave>", lambda _e: _restore_hover(), add="+")
    return frame, tree


def clear_tree(tree):
    if hasattr(tree, "_hover_iid"):
        tree._hover_iid = None
        tree._saved_tags = None
    for item in tree.get_children():
        tree.delete(item)


def selected_id(tree):
    sel = tree.selection()
    return int(sel[0]) if sel else None


# ----------------------------------------------------------------------- dialogs
class FormDialog(tk.Toplevel):
    """Modern modal form with rounded inputs and buttons."""

    def __init__(self, parent, title, fields, initial, on_submit, on_done=None):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=THEME["bg_app"])
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.fields, self.on_submit, self.on_done = fields, on_submit, on_done
        self.vars, self.maps = {}, {}
        initial = initial or {}

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=18, shadow=True,
                           title=title, padding=18, auto_height=True)
        card.pack(fill="both", expand=True, padx=14, pady=14)
        body = card.body

        first = None
        for row, f in enumerate(fields):
            lbl_text = f["label"] + (" *" if f.get("required") else "")
            tk.Label(body, text=lbl_text, bg=THEME["bg_card"], fg=THEME["text_secondary"],
                     font=font(9, "bold")).grid(row=row, column=0, sticky="w", pady=7, padx=(0, 16))
            var = tk.StringVar()
            kind = f.get("type", "entry")
            if kind == "combo":
                choices = list(f["choices"])
                if f.get("allow_blank"):
                    choices = [(None, "")] + choices
                labels = [label for _, label in choices]
                self.maps[f["key"]] = {label: cid for cid, label in choices}
                widget = RoundedSelect(body, textvariable=var, values=labels, width=265,
                                       height=36, radius=10, bg_parent=THEME["bg_card"])
                current = initial.get(f["key"])
                match = next((label for cid, label in choices if cid == current), None)
                if match is not None:
                    var.set(match)
                elif labels and not f.get("allow_blank"):
                    var.set(labels[0])
            else:
                value = initial.get(f["key"])
                var.set("" if value is None else str(value))
                widget = RoundedEntry(
                    body, textvariable=var, width=265, height=36, radius=10,
                    bg_parent=THEME["bg_card"], show="*" if kind == "password" else "",
                )
            widget.grid(row=row, column=1, sticky="ew", pady=5)
            self.vars[f["key"]] = var
            first = first or widget

        buttons = tk.Frame(body, bg=THEME["bg_card"])
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(14, 0))
        RoundedButton(buttons, text="Save Changes", variant="primary", radius=10,
                      command=self._ok, bg_parent=THEME["bg_card"]).pack(side="right", padx=(8, 0))
        RoundedButton(buttons, text="Cancel", variant="secondary", radius=10,
                      command=self.destroy, bg_parent=THEME["bg_card"]).pack(side="right")

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        if first is not None:
            first.focus_set()
        self.wait_visibility()
        self.grab_set()

    def _ok(self):
        data = {}
        for f in self.fields:
            raw = self.vars[f["key"]].get()
            if f.get("type") == "combo":
                value = self.maps[f["key"]].get(raw)
            elif f.get("type") == "password":
                value = raw
            else:
                value = raw.strip()
            if f.get("required") and value in (None, ""):
                messagebox.showwarning("Missing value", f"{f['label']} is required.", parent=self)
                return
            data[f["key"]] = value
        try:
            self.on_submit(data)
        except POSError as err:
            messagebox.showwarning("Cannot save", str(err), parent=self)
            return
        self.destroy()
        if self.on_done:
            self.on_done()


class ProductPicker(tk.Toplevel):
    """Choose one product from several matches."""

    def __init__(self, parent, products):
        super().__init__(parent)
        self.title("Select a product")
        self.configure(bg=THEME["bg_app"])
        self.transient(parent.winfo_toplevel())
        self.result = None
        self.products = {p["product_id"]: p for p in products}

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                           title="Select a Product", subtitle="Multiple matching products found",
                           padding=14)
        card.pack(fill="both", expand=True, padx=14, pady=14)

        frame, self.tree = make_tree(card.body, [("code", "Code", 90, "w"), ("name", "Product", 260, "w"),
                                                 ("price", "Price", 90, "e"), ("stock", "Stock", 70, "e")])
        frame.pack(fill="both", expand=True)
        for idx, p in enumerate(products):
            self.tree.insert("", "end", iid=str(p["product_id"]),
                             tags=("even" if idx % 2 else "odd",),
                             values=(p["product_code"], p["product_name"],
                                     money(p["selling_price"]), p["stock_qty"]))
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])
        self.tree.bind("<Double-1>", lambda e: self._ok())
        self.tree.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

        bar = tk.Frame(card.body, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(12, 0))
        RoundedButton(bar, text="Select Product", variant="primary", radius=10,
                      command=self._ok, bg_parent=THEME["bg_card"]).pack(side="right", padx=(8, 0))
        RoundedButton(bar, text="Cancel", variant="secondary", radius=10,
                      command=self.destroy, bg_parent=THEME["bg_card"]).pack(side="right")
        self.wait_visibility()
        self.grab_set()
        self.tree.focus_set()
        self.wait_window(self)

    def _ok(self):
        pid = selected_id(self.tree)
        if pid is not None:
            self.result = self.products[pid]
            self.destroy()


def pick_product(parent, svc, text):
    """Resolve typed text (code, barcode or name part) to a single product row, or None."""
    text = (text or "").strip()
    if not text:
        messagebox.showinfo("Product", "Type a product code, barcode or name first.", parent=parent)
        return None
    exact = svc.find_product_by_code(text)
    if exact:
        return exact
    matches = svc.list_products(text)
    if not matches:
        messagebox.showinfo("Product", "No matching product found.", parent=parent)
        return None
    if len(matches) == 1:
        return matches[0]
    return ProductPicker(parent, matches[:100]).result


class TextWindow(tk.Toplevel):
    """Modern rounded receipt preview window with Save / Copy buttons."""

    def __init__(self, parent, text, title="Receipt"):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=THEME["bg_app"])
        self.transient(parent.winfo_toplevel())
        self.text = text

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=18, shadow=True,
                           title=title, padding=16, auto_height=True)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        box = tk.Text(card.body, width=44, height=min(32, text.count("\n") + 2),
                      font=(MONO_FONT, 10), wrap="none", bg=THEME["bg_subtle"],
                      fg=THEME["text"], relief="flat", bd=10)
        box.insert("1.0", text)
        box.configure(state="disabled")
        box.pack(fill="both", expand=True)

        bar = tk.Frame(card.body, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(12, 0))
        RoundedButton(bar, text="Save .txt", variant="primary", radius=10,
                      command=self.save, bg_parent=THEME["bg_card"]).pack(side="left", padx=(0, 8))
        RoundedButton(bar, text="Copy Text", variant="secondary", radius=10,
                      command=self.copy, bg_parent=THEME["bg_card"]).pack(side="left")
        RoundedButton(bar, text="Close", variant="subtle", radius=10,
                      command=self.destroy, bg_parent=THEME["bg_card"]).pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())

    def save(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            filetypes=[("Text files", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.text)

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.text)
        messagebox.showinfo("Copied", "Receipt text copied to clipboard.", parent=self)


# --------------------------------------------------------------- Dashboard tab
class DashboardTab(tk.Frame):
    """Executive Monthly Sales Dashboard with rounded KPI cards, Bar & Donut charts."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"])
        self.app = app
        self.svc = app.svc
        now = datetime.now()
        self.sel_year = tk.IntVar(value=now.year)
        self.sel_month_name = tk.StringVar(value=calendar.month_name[now.month])
        self.month_names = [calendar.month_name[m] for m in range(1, 13)]

        self.scroller = ScrollablePage(self, bg=THEME["bg_app"])
        self.scroller.pack(fill="both", expand=True)
        self.inner = self.scroller.inner

        self._build_ui()

    def _build_ui(self):
        pad = tk.Frame(self.inner, bg=THEME["bg_app"], padx=16, pady=14)
        pad.pack(fill="both", expand=True)

        # ---- Filter Header Card
        fcard = RoundedCard(pad, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                            padding=14, auto_height=True)
        fcard.pack(fill="x", pady=(0, 12))
        fbody = fcard.body

        left = tk.Frame(fbody, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        self.period_title = tk.Label(left, text="Monthly Sales Overview", bg=THEME["bg_card"],
                                     fg=THEME["text"], font=font(14, "bold"))
        self.period_title.pack(anchor="w")
        self.period_sub = tk.Label(left, text="", bg=THEME["bg_card"],
                                   fg=THEME["text_muted"], font=font(9))
        self.period_sub.pack(anchor="w", pady=(2, 0))

        ctrl = tk.Frame(fbody, bg=THEME["bg_card"])
        ctrl.pack(side="right")
        tk.Label(ctrl, text="Month", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left", padx=(0, 6))
        self.month_box = RoundedSelect(
            ctrl, textvariable=self.sel_month_name, values=self.month_names,
            width=128, height=34, radius=9, bg_parent=THEME["bg_card"],
            on_change=lambda _v: self.refresh())
        self.month_box.pack(side="left", padx=(0, 10))

        tk.Label(ctrl, text="Year", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left", padx=(0, 6))
        self.year_var_str = tk.StringVar(value=str(self.sel_year.get()))
        self.year_box = RoundedSelect(
            ctrl, textvariable=self.year_var_str, values=[str(self.sel_year.get())],
            width=84, height=34, radius=9, bg_parent=THEME["bg_card"],
            on_change=lambda _v: self.refresh())
        self.year_box.pack(side="left", padx=(0, 12))

        RoundedButton(ctrl, text="This Month", variant="subtle", radius=10,
                      command=self.set_this_month, bg_parent=THEME["bg_card"]).pack(side="left", padx=(0, 6))
        RoundedButton(ctrl, text="Last Month", variant="subtle", radius=10,
                      command=self.set_last_month, bg_parent=THEME["bg_card"]).pack(side="left", padx=(0, 6))
        RoundedButton(ctrl, text="Refresh", variant="primary", radius=10,
                      command=self.refresh, bg_parent=THEME["bg_card"]).pack(side="left")

        # ---- 4 Rounded KPI Cards
        kpi_row = tk.Frame(pad, bg=THEME["bg_app"])
        kpi_row.pack(fill="x", pady=(0, 12))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="kpi")

        self.kpi_widgets = {}
        specs = [
            ("net", "NET SALES (AFTER REFUNDS)", THEME["primary"], THEME["primary_soft"], "Rs", 0),
            ("invoices", "INVOICES & AVG BILL", THEME["navy"], THEME["navy_soft"], "№", 1),
            ("profit", "EST. GROSS PROFIT", THEME["success"], THEME["success_soft"], "↗", 2),
            ("stock", "INVENTORY HEALTH", THEME["warning"], THEME["warning_soft"], "◩", 3),
        ]
        for key, label, accent, soft_bg, icon_txt, col in specs:
            kcard = RoundedCard(
                kpi_row, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                padding=14, auto_height=True, accent_top=accent,
            )
            kcard.grid(row=0, column=col, sticky="nsew",
                       padx=(0 if col == 0 else 6, 0 if col == 3 else 6))
            box = kcard.body

            top_r = tk.Frame(box, bg=THEME["bg_card"])
            top_r.pack(fill="x")
            tk.Label(top_r, text=label, bg=THEME["bg_card"], fg=THEME["text_muted"],
                     font=font(8, "bold")).pack(side="left", anchor="w")
            ico = tk.Canvas(top_r, width=30, height=30, bg=THEME["bg_card"], highlightthickness=0)
            ico.pack(side="right")
            draw_rounded_rect(ico, 1, 1, 29, 29, r=10, fill=soft_bg, outline="")
            ico.create_text(15, 15, text=icon_txt, fill=accent, font=font(10, "bold"))

            val_lbl = tk.Label(box, text="-", bg=THEME["bg_card"], fg=THEME["text"],
                               font=font(18, "bold"))
            val_lbl.pack(anchor="w", pady=(4, 6))
            badge = PillBadge(box, text="...", bg_color=THEME["bg_subtle"],
                              fg_color=THEME["text_secondary"], bg_parent=THEME["bg_card"])
            badge.pack(anchor="w")
            sub_lbl = tk.Label(box, text="", bg=THEME["bg_card"], fg=THEME["text_muted"],
                               font=font(9))
            sub_lbl.pack(anchor="w", pady=(8, 0))
            self.kpi_widgets[key] = (val_lbl, badge, sub_lbl, box)

        stock_box = self.kpi_widgets["stock"][3]
        self.stock_link = tk.Label(stock_box, text="View Stock & Alerts →", bg=THEME["bg_card"],
                                   fg=THEME["primary"], font=font(9, "bold"), cursor="hand2")
        self.stock_link.pack(anchor="w", pady=(4, 0))
        self.stock_link.bind("<Button-1>", lambda e: self.app.navigate("Stock"))

        # ---- Charts Row (12-Month Trend + Daily Breakdown)
        charts = tk.Frame(pad, bg=THEME["bg_app"])
        charts.pack(fill="x", pady=(0, 12))
        charts.columnconfigure(0, weight=1, uniform="ch")
        charts.columnconfigure(1, weight=1, uniform="ch")

        m_card = RoundedCard(charts, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                             title="Monthly Sales Trend",
                             subtitle="Click any month bar to inspect that month", padding=14)
        m_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.year_total_pill = PillBadge(m_card.header_right, text="", bg_color=THEME["primary_soft"],
                                         fg_color=THEME["primary"], bg_parent=THEME["bg_card"])
        self.year_total_pill.pack(anchor="e")
        self.monthly_chart = BarChartCanvas(
            m_card.body, height=235, bar_color=THEME["chart_bar_muted"],
            highlight_color=THEME["primary"], on_click=self._on_month_bar_click)
        self.monthly_chart.pack(fill="both", expand=True)

        d_card = RoundedCard(charts, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                             title="Daily Sales Breakdown",
                             subtitle="Net sales (after refunds) for each day of the month", padding=14)
        d_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.daily_peak_pill = PillBadge(d_card.header_right, text="", bg_color=THEME["success_soft"],
                                         fg_color=THEME["success"], bg_parent=THEME["bg_card"])
        self.daily_peak_pill.pack(anchor="e")
        self.daily_chart = BarChartCanvas(
            d_card.body, height=235, bar_color=THEME["chart_daily"],
            highlight_color=THEME["primary"], hover_color=THEME["chart_daily_hover"])
        self.daily_chart.pack(fill="both", expand=True)

        # ---- Bottom Insights Row (Top Products + Payment Donut)
        insights = tk.Frame(pad, bg=THEME["bg_app"])
        insights.pack(fill="x", pady=(0, 12))
        insights.columnconfigure(0, weight=3, uniform="ins")
        insights.columnconfigure(1, weight=2, uniform="ins")

        tp_card = RoundedCard(insights, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                              title="Top Products (Selected Month)",
                              subtitle="Ranked by sales revenue", padding=14, auto_height=True)
        tp_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.tp_body = tp_card.body

        pm_card = RoundedCard(insights, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                              title="Payment Methods",
                              subtitle="Collected revenue split", padding=14, auto_height=True)
        pm_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        pm_split = tk.Frame(pm_card.body, bg=THEME["bg_card"])
        pm_split.pack(fill="both", expand=True)
        self.pm_donut = DonutChartCanvas(pm_split, size=176, bg=THEME["bg_card"])
        self.pm_donut.pack(side="left", padx=(0, 14))
        self.pm_legend = tk.Frame(pm_split, bg=THEME["bg_card"])
        self.pm_legend.pack(side="left", fill="both", expand=True)

        # ---- Recent Sales Table Card
        rc_card = RoundedCard(pad, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                              title="Recent Sales (Selected Month)",
                              subtitle="Double-click an invoice to view or print receipt", padding=14)
        rc_card.pack(fill="both", expand=True)
        RoundedButton(rc_card.header_right, text="Open Sales History →", variant="subtle",
                      radius=10, command=lambda: self.app.navigate("Sales"),
                      bg_parent=THEME["bg_card"]).pack()
        tframe, self.recent_tree = make_tree(rc_card.body, [
            ("inv", "Invoice", 160, "w"),
            ("date", "Date & Time", 160, "w"),
            ("cust", "Customer", 220, "w"),
            ("net", "Net Amount", 130, "e"),
            ("status", "Status", 150, "w"),
        ], height=6)
        tframe.pack(fill="both", expand=True)
        self.recent_tree.bind("<Double-1>", lambda e: self._open_recent_receipt())

    def _selected_ym(self):
        try:
            year = int(self.year_var_str.get())
        except ValueError:
            year = datetime.now().year
        try:
            month = self.month_names.index(self.sel_month_name.get()) + 1
        except ValueError:
            month = datetime.now().month
        return year, month

    def set_this_month(self):
        now = datetime.now()
        self.year_var_str.set(str(now.year))
        self.sel_month_name.set(calendar.month_name[now.month])
        self.refresh()

    def set_last_month(self):
        y, m = self._selected_ym()
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        self.year_var_str.set(str(y))
        self.sel_month_name.set(calendar.month_name[m])
        self.refresh()

    def _on_month_bar_click(self, idx, _item):
        self.sel_month_name.set(self.month_names[idx])
        self.refresh()

    @safe
    def refresh(self):
        years = self.svc.dashboard_years()
        cur_year, cur_month = self._selected_ym()
        if cur_year not in years:
            years = sorted(set(years) | {cur_year}, reverse=True)
        self.year_box["values"] = [str(y) for y in years]
        self.year_var_str.set(str(cur_year))

        data = self.svc.dashboard_summary(cur_year, cur_month)
        k = data["kpis"]
        self.period_title.configure(text=f"Monthly Sales — {data['month_label']} {data['year']}")
        self.period_sub.configure(
            text=f"Today: {money_cur(k['today_net'])} ({k['today_invoices']} invoice(s))  •  "
                 f"Selected month gross: {money_cur(k['gross_sales'])}"
        )

        # KPI 1
        v1, b1, s1, _ = self.kpi_widgets["net"]
        v1.configure(text=money_cur(k["net_after_refunds"]))
        g = k["growth_pct"]
        if g is None:
            b1.set(f"Prev: {money_cur(k['prev_net_after_refunds'])}", THEME["bg_subtle"], THEME["text_secondary"])
        elif g >= 0:
            b1.set(f"▲ +{g:.1f}% vs last month", THEME["success_soft"], THEME["success"])
        else:
            b1.set(f"▼ {g:.1f}% vs last month", THEME["danger_soft"], THEME["danger"])
        s1.configure(text=f"Discounts: {money_cur(k['discounts'])}  |  Refunds: {money_cur(k['refunds'])}")

        # KPI 2
        v2, b2, s2, _ = self.kpi_widgets["invoices"]
        v2.configure(text=f"{k['invoice_count']:,}")
        b2.set(f"Avg bill: {money_cur(k['avg_bill'])}", THEME["navy_soft"], THEME["navy"])
        s2.configure(text=f"Prev month: {k['prev_invoice_count']} invoice(s)")

        # KPI 3
        v3, b3, s3, _ = self.kpi_widgets["profit"]
        v3.configure(text=money_cur(k["est_profit"]))
        margin = (k["est_profit"] / k["net_after_refunds"] * 100.0) if k["net_after_refunds"] > 0 else 0.0
        b3.set(f"Est. margin: {margin:.1f}%",
               THEME["success_soft"] if k["est_profit"] >= 0 else THEME["danger_soft"],
               THEME["success"] if k["est_profit"] >= 0 else THEME["danger"])
        s3.configure(text="Based on current product buying price")

        # KPI 4
        v4, b4, s4, _ = self.kpi_widgets["stock"]
        low = k["low_stock_count"]
        out = k["out_of_stock_count"]
        v4.configure(text=f"{low} Low" if low else "Healthy")
        if out > 0:
            b4.set(f"{out} out of stock", THEME["danger_soft"], THEME["danger"])
        elif low > 0:
            b4.set("Reorder recommended", THEME["warning_soft"], THEME["warning_text"])
        else:
            b4.set("All above reorder level", THEME["success_soft"], THEME["success"])
        s4.configure(text=f"{k['total_products']} total product(s)")

        # 12-Month Chart
        yr_total = sum(m["net_after_refunds"] for m in data["monthly_series"])
        self.year_total_pill.set(f"{data['year']} Total: {money_cur(yr_total)}",
                                 THEME["primary_soft"], THEME["primary"])
        m_items = [
            {
                "label": m["label"],
                "value": max(0.0, m["net_after_refunds"]),
                "tooltip": [
                    f"{calendar.month_name[m['month']]} {data['year']}",
                    f"Net sales: {money_cur(m['net_sales'])}",
                    f"Refunds:   {money_cur(m['refunds'])}",
                    f"Net final: {money_cur(m['net_after_refunds'])}",
                    f"Invoices:  {m['invoices']}",
                ],
            }
            for m in data["monthly_series"]
        ]
        self.monthly_chart.set_data(m_items, highlight_index=data["month"] - 1)

        # Daily Chart
        peak = max(data["daily_series"], key=lambda d: d["net_after_refunds"], default=None)
        if peak and peak["net_after_refunds"] > 0:
            self.daily_peak_pill.set(f"Peak Day {peak['day']}: {money_cur(peak['net_after_refunds'])}",
                                     THEME["success_soft"], THEME["success"])
        else:
            self.daily_peak_pill.set("No sales", THEME["bg_subtle"], THEME["text_muted"])
        d_items = [
            {
                "label": str(d["day"]),
                "value": max(0.0, d["net_after_refunds"]),
                "tooltip": [
                    d["date"],
                    f"Net final: {money_cur(d['net_after_refunds'])}",
                    f"Refunds:   {money_cur(d['refunds'])}",
                    f"Invoices:  {d['invoices']}",
                ],
            }
            for d in data["daily_series"]
        ]
        self.daily_chart.set_data(d_items)

        # Top Products (rounded horizontal bars)
        self._render_product_bars(data["top_products"])

        # Payment Methods Donut + Legend
        self._render_payment_donut(data["payment_methods"])

        # Recent Sales
        clear_tree(self.recent_tree)
        for idx, s in enumerate(data["recent_sales"]):
            tag = "warn" if s["sale_status"] == "PARTIALLY_RETURNED" else (
                "low" if s["sale_status"] == "RETURNED" else ("even" if idx % 2 else "odd"))
            self.recent_tree.insert("", "end", iid=str(s["sale_id"]), tags=(tag,), values=(
                s["invoice_number"], s["sale_date"], s["customer_name"],
                money_cur(s["net_amount"]), s["sale_status"]))

    def _render_product_bars(self, products):
        for w in self.tp_body.winfo_children():
            w.destroy()
        if not products:
            tk.Label(self.tp_body, text="No products sold in this month.", bg=THEME["bg_card"],
                     fg=THEME["text_muted"], font=font(10)).pack(anchor="w", pady=18)
            return
        max_v = max(p["value"] for p in products) or 1.0
        for idx, p in enumerate(products):
            row = tk.Frame(self.tp_body, bg=THEME["bg_card"])
            row.pack(fill="x", pady=5)
            top = tk.Frame(row, bg=THEME["bg_card"])
            top.pack(fill="x")
            tk.Label(top, text=f"{idx + 1}. {p['name']} ({p['qty']} sold)", bg=THEME["bg_card"],
                     fg=THEME["text"], font=font(9, "bold"), anchor="w").pack(side="left")
            tk.Label(top, text=money_cur(p["value"]), bg=THEME["bg_card"],
                     fg=THEME["text_secondary"], font=font(9, "bold"), anchor="e").pack(side="right")

            bar_cv = tk.Canvas(row, height=8, bg=THEME["bg_card"], highlightthickness=0, bd=0)
            bar_cv.pack(fill="x", pady=(4, 0))
            pct = max(0.04, min(1.0, p["value"] / max_v))
            bar_cv.bind("<Configure>", lambda e, c=bar_cv, f=pct: self._draw_progress(c, f, THEME["primary"]))

    @staticmethod
    def _draw_progress(cv, frac, color):
        cv.delete("all")
        w = max(20, cv.winfo_width())
        draw_rounded_rect(cv, 0, 0, w, 8, r=4, fill=THEME["border"], outline="")
        draw_rounded_rect(cv, 0, 0, max(10, w * frac), 8, r=4, fill=color, outline="")

    def _render_payment_donut(self, methods):
        for w in self.pm_legend.winfo_children():
            w.destroy()
        total = sum(m["amount"] for m in methods)
        slices = []
        for idx, m in enumerate(methods):
            color = DONUT_PALETTE[idx % len(DONUT_PALETTE)]
            slices.append((m["method"], m["amount"], color))
        self.pm_donut.set_data(
            slices,
            center_title=money_cur(total) if total > 0 else "0.00",
            center_sub="Total collected" if total > 0 else "",
        )
        if not methods:
            tk.Label(self.pm_legend, text="No payments recorded\nin this month.",
                     bg=THEME["bg_card"], fg=THEME["text_muted"], font=font(9),
                     justify="left").pack(anchor="w", pady=20)
            return
        for idx, m in enumerate(methods):
            color = DONUT_PALETTE[idx % len(DONUT_PALETTE)]
            pct = (m["amount"] / total * 100.0) if total > 0 else 0.0
            row = tk.Frame(self.pm_legend, bg=THEME["bg_card"])
            row.pack(fill="x", pady=5)
            dot = tk.Canvas(row, width=12, height=12, bg=THEME["bg_card"], highlightthickness=0)
            dot.pack(side="left", padx=(0, 8), pady=2)
            dot.create_oval(1, 1, 11, 11, fill=color, outline="")
            info = tk.Frame(row, bg=THEME["bg_card"])
            info.pack(side="left", fill="x", expand=True)
            tk.Label(info, text=f"{m['method']} ({pct:.0f}%)", bg=THEME["bg_card"],
                     fg=THEME["text"], font=font(9, "bold"), anchor="w").pack(anchor="w")
            tk.Label(info, text=f"{money_cur(m['amount'])}  •  {m['count']} payment(s)",
                     bg=THEME["bg_card"], fg=THEME["text_muted"], font=font(8), anchor="w").pack(anchor="w")

    @safe
    def _open_recent_receipt(self):
        sid = selected_id(self.recent_tree)
        if sid is not None:
            TextWindow(self, self.svc.receipt_text(sid), "Receipt")


# --------------------------------------------------------------- generic CRUD list
class CrudFrame(tk.Frame):
    """Searchable rounded card table with Add / Edit / Delete buttons."""

    def __init__(self, parent, *, columns, id_key, loader, row_values, fields, saver, noun,
                 deleter=None, allow_add=True, allow_edit=True, tag_fn=None,
                 extra_buttons=(), height=14, embedded=False):
        super().__init__(parent, bg=THEME["bg_app"], padx=0 if embedded else 16, pady=0 if embedded else 14)
        self.id_key, self.loader, self.row_values = id_key, loader, row_values
        self.fields, self.saver, self.noun, self.deleter = fields, saver, noun, deleter
        self.tag_fn = tag_fn
        self.rows = {}

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True, padding=14)
        card.pack(fill="both", expand=True)
        body = card.body

        bar = tk.Frame(body, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(0, 12))
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.refresh())
        RoundedEntry(bar, textvariable=self.search, width=250, height=36, radius=10,
                     bg_parent=THEME["bg_card"], prefix="⌕", allow_clear=True).pack(side="left", padx=(0, 12))

        if allow_add:
            RoundedButton(bar, text=f"+ Add {noun}", variant="primary", radius=10,
                          command=self.add, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        if allow_edit:
            RoundedButton(bar, text="Edit", variant="secondary", radius=10,
                          command=self.edit, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        if deleter:
            RoundedButton(bar, text="Delete", variant="danger", radius=10,
                          command=self.delete, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        for label, func in extra_buttons:
            RoundedButton(bar, text=label, variant="subtle", radius=10,
                          command=lambda f=func: self.run_extra(f),
                          bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(bar, text="Refresh", variant="subtle", radius=10,
                      command=self.refresh, bg_parent=THEME["bg_card"]).pack(side="right")

        frame, self.tree = make_tree(body, columns, height=height)
        frame.pack(fill="both", expand=True)
        if allow_edit:
            self.tree.bind("<Double-1>", lambda e: self.edit())
        self.count = tk.StringVar()
        tk.Label(body, textvariable=self.count, bg=THEME["bg_card"], fg=THEME["text_muted"],
                 font=font(9)).pack(anchor="w", pady=(8, 0))
        self.refresh()

    def _fields(self, initial):
        return self.fields(initial) if callable(self.fields) else self.fields

    @safe
    def refresh(self):
        clear_tree(self.tree)
        rows = self.loader(self.search.get().strip())
        self.rows = {r[self.id_key]: r for r in rows}
        for idx, r in enumerate(rows):
            is_low = self.tag_fn and self.tag_fn(r)
            tags = ("low",) if is_low else (("even",) if idx % 2 else ("odd",))
            self.tree.insert("", "end", iid=str(r[self.id_key]), values=self.row_values(r), tags=tags)
        self.count.set(f"{len(rows)} record(s)")

    def _need_selection(self):
        rid = selected_id(self.tree)
        if rid is None:
            messagebox.showinfo("Select a row", f"Please select a {self.noun} first.", parent=self)
        return rid

    def add(self):
        FormDialog(self, f"Add {self.noun}", self._fields({}), {},
                   on_submit=lambda data: self.saver(data, None), on_done=self.refresh)

    def edit(self):
        rid = self._need_selection()
        if rid is None:
            return
        initial = dict(self.rows[rid])
        FormDialog(self, f"Edit {self.noun}", self._fields(initial), initial,
                   on_submit=lambda data: self.saver(data, rid), on_done=self.refresh)

    @safe
    def delete(self):
        rid = self._need_selection()
        if rid is None:
            return
        if messagebox.askyesno("Delete", f"Delete this {self.noun}?", parent=self):
            self.deleter(rid)
            self.refresh()

    @safe
    def run_extra(self, func):
        rid = self._need_selection()
        if rid is not None:
            func(rid)


# ----------------------------------------------------------------- tab factories
def make_products_tab(parent, app):
    svc, editable = app.svc, app.is_manager

    def fields(initial):
        f = [
            dict(key="product_code", label="Product code", required=True),
            dict(key="barcode", label="Barcode"),
            dict(key="product_name", label="Product name", required=True),
            dict(key="category_id", label="Category", type="combo",
                 choices=svc.choices("categories"), required=True),
            dict(key="brand_id", label="Brand", type="combo",
                 choices=svc.choices("brands"), allow_blank=True),
            dict(key="buying_price", label="Buying price"),
            dict(key="selling_price", label="Selling price", required=True),
            dict(key="reorder_level", label="Reorder level"),
        ]
        if not initial:
            f.append(dict(key="stock_qty", label="Opening stock"))
        return f

    return CrudFrame(
        parent, noun="product", id_key="product_id",
        columns=[("code", "Code", 90, "w"), ("barcode", "Barcode", 125, "w"), ("name", "Product", 220, "w"),
                 ("cat", "Category", 110, "w"), ("brand", "Brand", 110, "w"), ("buy", "Buying", 85, "e"),
                 ("sell", "Selling", 85, "e"), ("stock", "Stock", 70, "e"), ("reorder", "Reorder", 70, "e")],
        loader=lambda s: svc.list_products(s),
        row_values=lambda p: (p["product_code"], p["barcode"] or "", p["product_name"], p["category_name"],
                              p["brand_name"], money(p["buying_price"]), money(p["selling_price"]),
                              p["stock_qty"], p["reorder_level"]),
        fields=fields,
        saver=lambda data, rid: svc.save_product(data, rid, app.user["user_id"]),
        deleter=svc.delete_product if editable else None,
        allow_add=editable, allow_edit=editable,
        tag_fn=lambda p: p["stock_qty"] <= p["reorder_level"])


def make_customers_tab(parent, app):
    svc = app.svc
    return CrudFrame(
        parent, noun="customer", id_key="customer_id",
        columns=[("name", "Name", 220, "w"), ("phone", "Phone", 140, "w"), ("addr", "Address", 340, "w")],
        loader=lambda s: svc.list_rows("customers", s),
        row_values=lambda r: (r["customer_name"], r["phone"] or "", r["address"] or ""),
        fields=[dict(key="customer_name", label="Name", required=True),
                dict(key="phone", label="Phone"), dict(key="address", label="Address")],
        saver=lambda data, rid: svc.save_row("customers", data, rid),
        deleter=(lambda rid: svc.delete_row("customers", rid)) if app.is_manager else None)


def make_suppliers_tab(parent, app):
    svc = app.svc
    return CrudFrame(
        parent, noun="supplier", id_key="supplier_id",
        columns=[("name", "Supplier", 200, "w"), ("contact", "Contact person", 150, "w"),
                 ("phone", "Phone", 110, "w"), ("email", "Email", 180, "w"), ("addr", "Address", 220, "w")],
        loader=lambda s: svc.list_rows("suppliers", s),
        row_values=lambda r: (r["supplier_name"], r["contact_person"] or "", r["phone"] or "",
                              r["email"] or "", r["address"] or ""),
        fields=[dict(key="supplier_name", label="Supplier name", required=True),
                dict(key="contact_person", label="Contact person"), dict(key="phone", label="Phone"),
                dict(key="email", label="Email"), dict(key="address", label="Address")],
        saver=lambda data, rid: svc.save_row("suppliers", data, rid),
        deleter=lambda rid: svc.delete_row("suppliers", rid))


class CatalogTab(tk.Frame):
    """Categories and brands side by side."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        svc = app.svc
        self.columnconfigure(0, weight=1, uniform="cat")
        self.columnconfigure(1, weight=1, uniform="cat")
        self.rowconfigure(0, weight=1)

        left = tk.Frame(self, bg=THEME["bg_app"])
        right = tk.Frame(self, bg=THEME["bg_app"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(left, text="Categories", bg=THEME["bg_app"], fg=THEME["text"],
                 font=font(11, "bold")).pack(anchor="w", pady=(0, 6))
        self.cats = CrudFrame(
            left, noun="category", id_key="category_id",
            columns=[("name", "Category", 160, "w"), ("desc", "Description", 220, "w")],
            loader=lambda s: svc.list_rows("categories", s),
            row_values=lambda r: (r["category_name"], r["description"] or ""),
            fields=[dict(key="category_name", label="Category name", required=True),
                    dict(key="description", label="Description")],
            saver=lambda data, rid: svc.save_row("categories", data, rid),
            deleter=lambda rid: svc.delete_row("categories", rid),
            embedded=True)
        self.cats.pack(fill="both", expand=True)

        tk.Label(right, text="Brands", bg=THEME["bg_app"], fg=THEME["text"],
                 font=font(11, "bold")).pack(anchor="w", pady=(0, 6))
        self.brands = CrudFrame(
            right, noun="brand", id_key="brand_id",
            columns=[("name", "Brand", 260, "w")],
            loader=lambda s: svc.list_rows("brands", s),
            row_values=lambda r: (r["brand_name"],),
            fields=[dict(key="brand_name", label="Brand name", required=True)],
            saver=lambda data, rid: svc.save_row("brands", data, rid),
            deleter=lambda rid: svc.delete_row("brands", rid),
            embedded=True)
        self.brands.pack(fill="both", expand=True)

    def refresh(self):
        self.cats.refresh()
        self.brands.refresh()


class UsersTab(tk.Frame):
    """Users on the left, roles on the right (Admin only)."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        svc = app.svc
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        left = tk.Frame(self, bg=THEME["bg_app"])
        right = tk.Frame(self, bg=THEME["bg_app"])
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        def user_fields(initial):
            f = [dict(key="full_name", label="Full name", required=True),
                 dict(key="username", label="Username", required=True),
                 dict(key="role_id", label="Role", type="combo", choices=svc.choices("roles"), required=True),
                 dict(key="phone", label="Phone"),
                 dict(key="status", label="Status", type="combo",
                      choices=[("ACTIVE", "Active"), ("INACTIVE", "Inactive")], required=True)]
            if not initial:
                f.append(dict(key="password", label="Password (min 6)", type="password", required=True))
            return f

        def reset_password(user_id):
            FormDialog(self, "Reset password",
                       [dict(key="password", label="New password (min 6)", type="password", required=True)],
                       {}, on_submit=lambda d: svc.set_password(user_id, d["password"]))

        tk.Label(left, text="Staff Users", bg=THEME["bg_app"], fg=THEME["text"],
                 font=font(11, "bold")).pack(anchor="w", pady=(0, 6))
        self.users = CrudFrame(
            left, noun="user", id_key="user_id",
            columns=[("name", "Full name", 160, "w"), ("user", "Username", 110, "w"),
                     ("role", "Role", 90, "w"), ("phone", "Phone", 100, "w"), ("status", "Status", 80, "w")],
            loader=lambda s: svc.list_users(s),
            row_values=lambda r: (r["full_name"], r["username"], r["role_name"], r["phone"] or "", r["status"]),
            fields=user_fields,
            saver=lambda data, rid: svc.save_user(data, rid),
            extra_buttons=[("Reset Password", reset_password)],
            tag_fn=lambda r: r["status"] != "ACTIVE",
            embedded=True)
        self.users.pack(fill="both", expand=True)

        tk.Label(right, text="Roles (keep Admin / Manager / Cashier)", bg=THEME["bg_app"],
                 fg=THEME["text"], font=font(11, "bold")).pack(anchor="w", pady=(0, 6))
        self.roles = CrudFrame(
            right, noun="role", id_key="role_id",
            columns=[("name", "Role", 100, "w"), ("desc", "Description", 220, "w")],
            loader=lambda s: svc.list_rows("roles", s),
            row_values=lambda r: (r["role_name"], r["description"] or ""),
            fields=[dict(key="role_name", label="Role name", required=True),
                    dict(key="description", label="Description")],
            saver=lambda data, rid: svc.save_row("roles", data, rid),
            deleter=lambda rid: svc.delete_row("roles", rid),
            embedded=True)
        self.roles.pack(fill="both", expand=True)

    def refresh(self):
        self.users.refresh()
        self.roles.refresh()


# ---------------------------------------------------------------------- POS tab
class POSTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        self.app, self.svc = app, app.svc
        self.cart = {}
        self.products = {}
        self.customer_map = {}

        self.columnconfigure(0, weight=5, uniform="pos")
        self.columnconfigure(1, weight=5, uniform="pos")
        self.rowconfigure(0, weight=1)

        # ---- Left rounded card: Product finder
        left_card = RoundedCard(
            self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
            title="Find & Scan Product",
            subtitle="Scan barcode or search by code / name, then press Enter", padding=14)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left = left_card.body

        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.load_products())
        self.search_entry = RoundedEntry(
            left, textvariable=self.search, height=40, radius=12,
            bg_parent=THEME["bg_card"], prefix="⌕", input_font=font(11), allow_clear=True)
        self.search_entry.pack(fill="x", pady=(0, 10))
        self.search_entry.bind_return(lambda e: self.on_enter())

        RoundedButton(left, text="+ Add Selected to Cart", variant="primary", radius=11,
                      height=38, command=self.add_selected,
                      bg_parent=THEME["bg_card"]).pack(side="bottom", anchor="e", pady=(10, 0))

        frame, self.ptree = make_tree(left, [("code", "Code", 85, "w"), ("name", "Product", 220, "w"),
                                             ("price", "Price", 85, "e"), ("stock", "Stock", 65, "e")])
        frame.pack(fill="both", expand=True)
        self.ptree.bind("<Double-1>", lambda e: self.add_selected())
        self.ptree.bind("<Return>", lambda e: self.add_selected())

        # ---- Right rounded card: Cart & Payment
        right_card = RoundedCard(
            self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
            title="Current Sale",
            subtitle="Review cart items, apply discount, and complete checkout", padding=14)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.cart_badge = PillBadge(right_card.header_right, text="0 items",
                                    bg_color=THEME["primary_soft"], fg_color=THEME["primary"],
                                    bg_parent=THEME["bg_card"])
        self.cart_badge.pack(anchor="e")
        right = right_card.body

        # Pack bottom checkout controls FIRST so PAY button is never clipped on smaller screens
        RoundedButton(right, text="PAY & PRINT RECEIPT", variant="primary", radius=12,
                      height=44, btn_font=font(11, "bold"), command=self.pay,
                      bg_parent=THEME["bg_card"]).pack(side="bottom", fill="x", pady=(10, 0))

        form = tk.Frame(right, bg=THEME["bg_card"])
        form.pack(side="bottom", fill="x")
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)
        self.customer = tk.StringVar()
        self.discount = tk.StringVar(value="0")
        self.method = tk.StringVar(value=PAYMENT_METHODS[0])
        self.tendered = tk.StringVar()

        tk.Label(form, text="Customer", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).grid(row=0, column=0, sticky="w", pady=4, padx=(0, 8))
        self.customer_box = RoundedSelect(form, textvariable=self.customer, values=[],
                                          width=240, height=34, radius=9, bg_parent=THEME["bg_card"])
        self.customer_box.grid(row=0, column=1, columnspan=3, sticky="ew", pady=4)

        tk.Label(form, text="Discount", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        RoundedEntry(form, textvariable=self.discount, width=105, height=34, radius=9,
                     justify="right", bg_parent=THEME["bg_card"]).grid(row=1, column=1, sticky="ew", pady=4, padx=(0, 12))

        tk.Label(form, text="Payment", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).grid(row=1, column=2, sticky="w", pady=4, padx=(0, 8))
        RoundedSelect(form, textvariable=self.method, values=PAYMENT_METHODS,
                      width=135, height=34, radius=9, bg_parent=THEME["bg_card"]).grid(row=1, column=3, sticky="ew", pady=4)

        tk.Label(form, text="Received", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        RoundedEntry(form, textvariable=self.tendered, width=105, height=34, radius=9,
                     justify="right", bg_parent=THEME["bg_card"]).grid(row=2, column=1, sticky="ew", pady=4, padx=(0, 12))

        tk.Label(form, text="Change", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).grid(row=2, column=2, sticky="w", pady=4, padx=(0, 8))
        self.change_pill = PillBadge(form, text=money_cur(0), bg_color=THEME["success_soft"],
                                     fg_color=THEME["success"], bg_parent=THEME["bg_card"],
                                     badge_font=font(10, "bold"))
        self.change_pill.grid(row=2, column=3, sticky="e", pady=4)

        # Rounded dark total banner
        banner = RoundedCard(right, bg_parent=THEME["bg_card"], card_bg=THEME["bg_sidebar"],
                             border_color=THEME["navy_border"], radius=14, shadow=False, padding=11, auto_height=True)
        banner.pack(side="bottom", fill="x", pady=(0, 8))
        bbody = banner.body
        self.subtotal_var = tk.StringVar()
        self.total_var = tk.StringVar()

        top_b = tk.Frame(bbody, bg=THEME["bg_sidebar"])
        top_b.pack(fill="x")
        tk.Label(top_b, text="Subtotal", bg=THEME["bg_sidebar"], fg="#B8C4D6", font=font(9)).pack(side="left")
        tk.Label(top_b, textvariable=self.subtotal_var, bg=THEME["bg_sidebar"],
                 fg="#FFFFFF", font=font(10, "bold")).pack(side="right")

        mid_b = tk.Frame(bbody, bg=THEME["bg_sidebar"])
        mid_b.pack(fill="x", pady=(3, 0))
        tk.Label(mid_b, text="TOTAL DUE", bg=THEME["bg_sidebar"], fg="#FFFFFF",
                 font=font(12, "bold")).pack(side="left")
        tk.Label(mid_b, textvariable=self.total_var, bg=THEME["bg_sidebar"],
                 fg=THEME["primary"], font=font(19, "bold")).pack(side="right")

        bar = tk.Frame(right, bg=THEME["bg_card"])
        bar.pack(side="bottom", fill="x", pady=(8, 6))
        for text, cmd, var, w in [
            ("+", lambda: self.change_qty(1), "subtle", 40),
            ("-", lambda: self.change_qty(-1), "subtle", 40),
            ("Set Qty", self.set_qty, "subtle", 74),
            ("Remove", self.remove_item, "subtle", 74),
            ("Clear Cart", self.clear_cart, "danger", 88),
        ]:
            side = "right" if text == "Clear Cart" else "left"
            RoundedButton(bar, text=text, variant=var, radius=9, height=32, width=w,
                          command=cmd, bg_parent=THEME["bg_card"]).pack(side=side, padx=2)

        frame, self.ctree = make_tree(right, [("code", "Code", 70, "w"), ("name", "Item", 170, "w"),
                                              ("qty", "Qty", 45, "e"), ("price", "Price", 75, "e"),
                                              ("total", "Total", 85, "e")], height=5)
        frame.pack(fill="both", expand=True)

        self.discount.trace_add("write", lambda *_: self.update_totals())
        self.tendered.trace_add("write", lambda *_: self.update_totals())
        self.update_totals()

    def refresh(self):
        current = self.customer.get()
        self.customer_map = {"Walk-in customer": None}
        for c in self.svc.list_rows("customers"):
            label = c["customer_name"] + (f" - {c['phone']}" if c["phone"] else "")
            if label in self.customer_map:
                label += f" #{c['customer_id']}"
            self.customer_map[label] = c["customer_id"]
        self.customer_box["values"] = list(self.customer_map)
        self.customer.set(current if current in self.customer_map else "Walk-in customer")
        self.load_products()
        self.search_entry.focus_set()

    def load_products(self):
        clear_tree(self.ptree)
        self.products = {}
        for idx, p in enumerate(self.svc.list_products(self.search.get().strip())[:200]):
            self.products[p["product_id"]] = p
            if p["stock_qty"] <= 0:
                tag = "out"
            elif p["stock_qty"] <= p["reorder_level"]:
                tag = "low"
            else:
                tag = "even" if idx % 2 else "odd"
            self.ptree.insert("", "end", iid=str(p["product_id"]), tags=(tag,),
                              values=(p["product_code"], p["product_name"], money(p["selling_price"]),
                                      p["stock_qty"]))

    def on_enter(self):
        product = self.svc.find_product_by_code(self.search.get())
        if product is None:
            kids = self.ptree.get_children()
            if len(kids) != 1:
                return
            product = self.products[int(kids[0])]
        if self.add_product(product):
            self.search.set("")

    def add_selected(self):
        pid = selected_id(self.ptree)
        if pid is not None:
            self.add_product(self.products[pid])

    def add_product(self, product):
        pid = product["product_id"]
        qty = self.cart[pid]["qty"] + 1 if pid in self.cart else 1
        if qty > product["stock_qty"]:
            messagebox.showwarning("Out of stock",
                                   f"Only {product['stock_qty']} of {product['product_name']} in stock.",
                                   parent=self)
            return False
        self.cart[pid] = {"code": product["product_code"], "name": product["product_name"],
                          "price": product["selling_price"], "qty": qty}
        self.render_cart()
        return True

    def render_cart(self):
        clear_tree(self.ctree)
        for idx, (pid, e) in enumerate(self.cart.items()):
            tag = "even" if idx % 2 else "odd"
            self.ctree.insert("", "end", iid=str(pid), tags=(tag,), values=(
                e["code"], e["name"], e["qty"], money(e["price"]), money(e["price"] * e["qty"])))
        self.update_totals()

    def change_qty(self, delta):
        pid = selected_id(self.ctree)
        if pid is None or pid not in self.cart:
            return
        new = self.cart[pid]["qty"] + delta
        if new <= 0:
            del self.cart[pid]
        else:
            stock = self.svc.get_product(pid)["stock_qty"]
            if new > stock:
                messagebox.showwarning("Out of stock", f"Only {stock} in stock.", parent=self)
                return
            self.cart[pid]["qty"] = new
        self.render_cart()
        if pid in self.cart:
            self.ctree.selection_set(str(pid))

    def set_qty(self):
        pid = selected_id(self.ctree)
        if pid is None or pid not in self.cart:
            return
        stock = self.svc.get_product(pid)["stock_qty"]
        if stock <= 0:
            messagebox.showwarning("Out of stock", "This product is currently out of stock.", parent=self)
            return
        qty = simpledialog.askinteger("Quantity", f"Quantity (in stock: {stock}):", parent=self,
                                      initialvalue=min(self.cart[pid]["qty"], stock), minvalue=1, maxvalue=stock)
        if qty:
            self.cart[pid]["qty"] = qty
            self.render_cart()

    def remove_item(self):
        pid = selected_id(self.ctree)
        if pid in self.cart:
            del self.cart[pid]
            self.render_cart()

    def clear_cart(self):
        self.cart.clear()
        self.discount.set("0")
        self.tendered.set("")
        self.render_cart()

    def totals(self):
        subtotal = r2(sum(e["price"] * e["qty"] for e in self.cart.values()))
        try:
            discount = float(self.discount.get() or 0)
        except ValueError:
            discount = 0.0
        discount = max(0.0, min(discount, subtotal))
        return subtotal, discount, r2(subtotal - discount)

    def update_totals(self):
        subtotal, _, net = self.totals()
        units = sum(e["qty"] for e in self.cart.values())
        self.cart_badge.set(f"{len(self.cart)} item(s) • {units} qty",
                            THEME["primary_soft"], THEME["primary"])
        self.subtotal_var.set(money_cur(subtotal))
        self.total_var.set(money_cur(net))
        try:
            received = float(self.tendered.get()) if self.tendered.get().strip() else None
        except ValueError:
            received = None
        chg = max(received - net, 0) if received is not None else 0.0
        self.change_pill.set(money_cur(chg), THEME["success_soft"], THEME["success"])

    @safe
    def pay(self):
        if not self.cart:
            raise POSError("The cart is empty.")
        text = self.tendered.get().strip()
        res = self.svc.create_sale(
            self.app.user["user_id"],
            [(pid, e["qty"]) for pid, e in self.cart.items()],
            customer_id=self.customer_map.get(self.customer.get()),
            discount=self.discount.get(), payment_method=self.method.get(),
            tendered=text or None)
        received = float(text) if text else None
        self.clear_cart()
        self.load_products()
        TextWindow(self, self.svc.receipt_text(res["sale_id"], tendered=received),
                   f"Receipt {res['invoice_number']}")
        self.search_entry.focus_set()


# -------------------------------------------------------------------- sales tab
class SalesTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        self.svc = app.svc
        today = date.today().isoformat()
        self.d_from, self.d_to, self.search = tk.StringVar(value=today), tk.StringVar(value=today), tk.StringVar()

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True, padding=14)
        card.pack(fill="both", expand=True)
        body = card.body

        bar = tk.Frame(body, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(0, 12))
        for label, var, width in [("From", self.d_from, 105), ("To", self.d_to, 105), ("Invoice / Customer", self.search, 200)]:
            tk.Label(bar, text=label, bg=THEME["bg_card"], fg=THEME["text_secondary"],
                     font=font(9, "bold")).pack(side="left", padx=(0, 6))
            re = RoundedEntry(bar, textvariable=var, width=width, height=34, radius=9, bg_parent=THEME["bg_card"])
            re.pack(side="left", padx=(0, 12))
            re.bind_return(lambda e: self.load())
        RoundedButton(bar, text="Filter", variant="primary", radius=9,
                      command=self.load, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(bar, text="Today", variant="subtle", radius=9,
                      command=self.set_today, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(bar, text="All dates", variant="subtle", radius=9,
                      command=self.set_all, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(bar, text="View Receipt", variant="primary", radius=9,
                      command=self.view, bg_parent=THEME["bg_card"]).pack(side="right")

        frame, self.tree = make_tree(body, [
            ("inv", "Invoice", 155, "w"), ("date", "Date", 155, "w"), ("cust", "Customer", 190, "w"),
            ("cashier", "Cashier", 145, "w"), ("net", "Net amount", 120, "e"), ("status", "Status", 145, "w")])
        frame.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.view())
        self.total = tk.StringVar()
        tk.Label(body, textvariable=self.total, bg=THEME["bg_card"], fg=THEME["text"],
                 font=font(10, "bold")).pack(anchor="w", pady=(8, 0))

    def set_today(self):
        self.d_from.set(date.today().isoformat())
        self.d_to.set(date.today().isoformat())
        self.load()

    def set_all(self):
        self.d_from.set("")
        self.d_to.set("")
        self.load()

    def refresh(self):
        self.load()

    @safe
    def load(self):
        rows = self.svc.list_sales(self.d_from.get().strip() or None, self.d_to.get().strip() or None,
                                   self.search.get().strip())
        clear_tree(self.tree)
        for idx, r in enumerate(rows):
            tag = "warn" if r["sale_status"] == "PARTIALLY_RETURNED" else (
                "low" if r["sale_status"] == "RETURNED" else ("even" if idx % 2 else "odd"))
            self.tree.insert("", "end", iid=str(r["sale_id"]), tags=(tag,), values=(
                r["invoice_number"], r["sale_date"], r["customer_name"], r["cashier"],
                money_cur(r["net_amount"]), r["sale_status"]))
        self.total.set(f"{len(rows)} sale(s)  •  Total: {money_cur(sum(r['net_amount'] for r in rows))}")

    @safe
    def view(self):
        sid = selected_id(self.tree)
        if sid is None:
            messagebox.showinfo("Select a sale", "Please select a sale first.", parent=self)
            return
        TextWindow(self, self.svc.receipt_text(sid), "Receipt")


# ---------------------------------------------------------------- purchases tab
class PurchasesTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        self.app, self.svc = app, app.svc
        self.lines = []
        self.supplier_map = {}

        top_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                               title="New Supplier Purchase",
                               subtitle="Add line items and save as Received or Pending",
                               padding=14, auto_height=True)
        top_card.pack(fill="x", pady=(0, 12))
        top = top_card.body

        self.supplier, self.inv = tk.StringVar(), tk.StringVar()
        self.prod_text, self.qty, self.cost = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar()

        row1 = tk.Frame(top, bg=THEME["bg_card"])
        row1.pack(fill="x", pady=3)
        tk.Label(row1, text="Supplier", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        self.supplier_box = RoundedSelect(row1, textvariable=self.supplier, values=[],
                                          width=235, height=34, radius=9, bg_parent=THEME["bg_card"])
        self.supplier_box.pack(side="left", padx=(6, 18))
        tk.Label(row1, text="Supplier invoice no.", bg=THEME["bg_card"],
                 fg=THEME["text_secondary"], font=font(9, "bold")).pack(side="left")
        RoundedEntry(row1, textvariable=self.inv, width=180, height=34, radius=9,
                     bg_parent=THEME["bg_card"]).pack(side="left", padx=8)

        row2 = tk.Frame(top, bg=THEME["bg_card"])
        row2.pack(fill="x", pady=8)
        tk.Label(row2, text="Product", bg=THEME["bg_card"],
                 fg=THEME["text_secondary"], font=font(9, "bold")).pack(side="left")
        re_prod = RoundedEntry(row2, textvariable=self.prod_text, width=220, height=34, radius=9,
                               bg_parent=THEME["bg_card"], prefix="⌕")
        re_prod.pack(side="left", padx=(6, 12))
        re_prod.bind_return(lambda e: self.add_line())
        tk.Label(row2, text="Qty", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        RoundedEntry(row2, textvariable=self.qty, width=68, height=34, radius=9,
                     justify="right", bg_parent=THEME["bg_card"]).pack(side="left", padx=(6, 12))
        tk.Label(row2, text="Unit cost", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        RoundedEntry(row2, textvariable=self.cost, width=105, height=34, radius=9,
                     justify="right", bg_parent=THEME["bg_card"]).pack(side="left", padx=(6, 12))
        RoundedButton(row2, text="+ Add line", variant="primary", radius=9,
                      command=self.add_line, bg_parent=THEME["bg_card"]).pack(side="left")

        frame, self.ltree = make_tree(top, [("code", "Code", 90, "w"), ("name", "Product", 260, "w"),
                                            ("qty", "Qty", 60, "e"), ("cost", "Unit cost", 90, "e"),
                                            ("total", "Total", 100, "e")], height=3)
        frame.pack(fill="x", pady=6)

        row3 = tk.Frame(top, bg=THEME["bg_card"])
        row3.pack(fill="x", pady=(6, 0))
        RoundedButton(row3, text="Remove line", variant="danger", radius=9,
                      command=self.remove_line, bg_parent=THEME["bg_card"]).pack(side="left")
        self.total = tk.StringVar(value=f"Total: {money_cur(0)}")
        tk.Label(row3, textvariable=self.total, bg=THEME["bg_card"], fg=THEME["text"],
                 font=font(11, "bold")).pack(side="left", padx=18)
        RoundedButton(row3, text="Save & RECEIVE Stock", variant="primary", radius=10, height=36,
                      command=lambda: self.save("RECEIVED"), bg_parent=THEME["bg_card"]).pack(side="right", padx=(6, 0))
        RoundedButton(row3, text="Save as PENDING", variant="secondary", radius=10, height=36,
                      command=lambda: self.save("PENDING"), bg_parent=THEME["bg_card"]).pack(side="right")

        hist_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                                title="Purchase History", padding=14)
        hist_card.pack(fill="both", expand=True)
        RoundedButton(hist_card.header_right, text="View items", variant="subtle", radius=9,
                      command=self.view_items, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(hist_card.header_right, text="Mark received", variant="primary", radius=9,
                      command=self.receive, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(hist_card.header_right, text="Cancel pending", variant="danger", radius=9,
                      command=self.cancel, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)

        frame, self.htree = make_tree(hist_card.body, [
            ("date", "Date", 145, "w"), ("inv", "Invoice", 155, "w"), ("sup", "Supplier", 190, "w"),
            ("user", "Entered by", 130, "w"), ("total", "Total", 110, "e"), ("status", "Status", 100, "w")], height=6)
        frame.pack(fill="both", expand=True)
        self.htree.bind("<Double-1>", lambda e: self.view_items())

    def refresh(self):
        current = self.supplier.get()
        self.supplier_map = {label: sid for sid, label in self.svc.choices("suppliers")}
        self.supplier_box["values"] = list(self.supplier_map)
        self.supplier.set(current if current in self.supplier_map else "")
        self.load_history()

    def load_history(self):
        clear_tree(self.htree)
        for p in self.svc.list_purchases():
            tag = "ok" if p["status"] == "RECEIVED" else ("warn" if p["status"] == "PENDING" else "low")
            self.htree.insert("", "end", iid=str(p["purchase_id"]), tags=(tag,), values=(
                p["purchase_date"], p["invoice_number"], p["supplier_name"], p["user_name"],
                money_cur(p["total_amount"]), p["status"]))

    @safe
    def add_line(self):
        product = pick_product(self, self.svc, self.prod_text.get())
        if product is None:
            return
        try:
            qty = int(self.qty.get() or 1)
        except ValueError:
            raise POSError("Quantity must be a whole number.")
        if qty < 1:
            raise POSError("Quantity must be at least 1.")
        try:
            cost = float(self.cost.get()) if self.cost.get().strip() else float(product["buying_price"])
        except ValueError:
            raise POSError("Unit cost must be a number.")
        if cost < 0:
            raise POSError("Unit cost cannot be negative.")
        self.lines.append({"product_id": product["product_id"], "code": product["product_code"],
                           "name": product["product_name"], "qty": qty, "cost": cost})
        self.prod_text.set("")
        self.cost.set("")
        self.qty.set("1")
        self.render_lines()

    def render_lines(self):
        clear_tree(self.ltree)
        for i, ln in enumerate(self.lines):
            self.ltree.insert("", "end", iid=str(i), tags=("even" if i % 2 else "odd",), values=(
                ln["code"], ln["name"], ln["qty"], money(ln["cost"]), money(ln["qty"] * ln["cost"])))
        self.total.set(f"Total: {money_cur(sum(l['qty'] * l['cost'] for l in self.lines))}")

    def remove_line(self):
        idx = selected_id(self.ltree)
        if idx is not None:
            del self.lines[idx]
            self.render_lines()

    @safe
    def save(self, status):
        if not self.lines:
            raise POSError("Add at least one product line.")
        self.svc.create_purchase(
            self.app.user["user_id"], self.supplier_map.get(self.supplier.get()),
            [(l["product_id"], l["qty"], l["cost"]) for l in self.lines], self.inv.get(), status)
        self.lines = []
        self.inv.set("")
        self.render_lines()
        self.load_history()
        messagebox.showinfo("Saved", "Stock has been updated." if status == "RECEIVED"
                            else "Saved as pending. Use 'Mark received' when the goods arrive.", parent=self)

    def _selected_purchase(self):
        pid = selected_id(self.htree)
        if pid is None:
            messagebox.showinfo("Select a purchase", "Please select a purchase first.", parent=self)
        return pid

    @safe
    def view_items(self):
        pid = self._selected_purchase()
        if pid is None:
            return
        lines = [f"Purchase #{pid}", "-" * 42]
        for it in self.svc.get_purchase_items(pid):
            lines.append(it["product_name"][:42])
            left = f"    {it['quantity']} x {it['unit_cost']:,.2f}"
            lines.append(left.ljust(30) + f"{it['subtotal']:>12,.2f}")
        TextWindow(self, "\n".join(lines), "Purchase items")

    @safe
    def receive(self):
        pid = self._selected_purchase()
        if pid is not None and messagebox.askyesno("Receive", "Add this purchase to stock?", parent=self):
            self.svc.receive_purchase(self.app.user["user_id"], pid)
            self.load_history()

    @safe
    def cancel(self):
        pid = self._selected_purchase()
        if pid is not None and messagebox.askyesno("Cancel", "Cancel this pending purchase?", parent=self):
            self.svc.cancel_purchase(pid)
            self.load_history()


# ------------------------------------------------------------------ returns tab
class ReturnsTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        self.app, self.svc = app, app.svc
        self.ctx, self.qty = None, {}

        top_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                               title="Process Return",
                               subtitle="Look up an invoice and double-click rows to set return quantities",
                               padding=14, auto_height=True)
        top_card.pack(fill="x", pady=(0, 12))
        top = top_card.body

        row = tk.Frame(top, bg=THEME["bg_card"])
        row.pack(fill="x")
        tk.Label(row, text="Invoice number", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        self.invoice = tk.StringVar()
        re_inv = RoundedEntry(row, textvariable=self.invoice, width=220, height=34, radius=9,
                              bg_parent=THEME["bg_card"])
        re_inv.pack(side="left", padx=8)
        re_inv.bind_return(lambda e: self.load())
        RoundedButton(row, text="Load Sale", variant="primary", radius=9,
                      command=self.load, bg_parent=THEME["bg_card"]).pack(side="left")

        self.info = tk.StringVar(value="Enter the invoice number from the receipt.")
        tk.Label(top, textvariable=self.info, bg=THEME["bg_card"], fg=THEME["text_muted"],
                 font=font(9, "bold")).pack(anchor="w", pady=8)

        frame, self.tree = make_tree(top, [
            ("code", "Code", 90, "w"), ("name", "Product", 240, "w"), ("sold", "Sold", 60, "e"),
            ("returned", "Already returned", 120, "e"), ("price", "Unit price", 95, "e"),
            ("ret", "Return now", 95, "e")], height=5)
        frame.pack(fill="x")
        self.tree.bind("<Double-1>", lambda e: self.set_qty())

        row2 = tk.Frame(top, bg=THEME["bg_card"])
        row2.pack(fill="x", pady=(10, 0))
        tk.Label(row2, text="Reason", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        self.reason = tk.StringVar()
        RoundedEntry(row2, textvariable=self.reason, width=300, height=34, radius=9,
                     bg_parent=THEME["bg_card"]).pack(side="left", padx=8)
        self.refund = tk.StringVar(value=f"Refund: {money_cur(0)}")
        tk.Label(row2, textvariable=self.refund, bg=THEME["bg_card"], fg=THEME["danger"],
                 font=font(12, "bold")).pack(side="left", padx=14)
        RoundedButton(row2, text="Process Return", variant="primary", radius=10,
                      command=self.process, bg_parent=THEME["bg_card"]).pack(side="right")

        hist_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                                title="Return History", padding=14)
        hist_card.pack(fill="both", expand=True)
        frame, self.htree = make_tree(hist_card.body, [
            ("date", "Date", 155, "w"), ("inv", "Invoice", 155, "w"), ("by", "Handled by", 145, "w"),
            ("refund", "Refund", 110, "e"), ("reason", "Reason", 300, "w")], height=6)
        frame.pack(fill="both", expand=True)

    def refresh(self):
        clear_tree(self.htree)
        for idx, r in enumerate(self.svc.list_returns()):
            self.htree.insert("", "end", iid=str(r["return_id"]),
                              tags=("even" if idx % 2 else "odd",), values=(
                r["return_date"], r["invoice_number"], r["cashier"], money_cur(r["total_refund"]), r["reason"]))

    @safe
    def load(self):
        invoice = self.invoice.get().strip()
        if not invoice:
            raise POSError("Enter an invoice number.")
        self.ctx = self.svc.get_return_context(invoice)
        self.qty = {}
        s = self.ctx["sale"]
        self.info.set(f"{s['invoice_number']}  |  {s['sale_date']}  |  {s['customer_name']}  |  "
                      f"Net {money_cur(s['net_amount'])}  |  {s['sale_status']}")
        self.render()

    def render(self):
        clear_tree(self.tree)
        total = 0.0
        for idx, it in enumerate(self.ctx["items"]):
            q = self.qty.get(it["sale_item_id"], 0)
            total += r2(q * it["unit_price"] * self.ctx["ratio"])
            self.tree.insert("", "end", iid=str(it["sale_item_id"]),
                             tags=("even" if idx % 2 else "odd",), values=(
                it["product_code"], it["product_name"], it["quantity"], it["returned"],
                money(it["unit_price"]), q))
        self.refund.set(f"Refund: {money_cur(total)}")

    def set_qty(self):
        sid = selected_id(self.tree)
        if sid is None or not self.ctx:
            return
        item = next(i for i in self.ctx["items"] if i["sale_item_id"] == sid)
        if item["returnable"] <= 0:
            messagebox.showinfo("Return", "Everything on this line has already been returned.", parent=self)
            return
        q = simpledialog.askinteger("Return quantity", f"How many to return? (max {item['returnable']})",
                                    parent=self, minvalue=0, maxvalue=item["returnable"],
                                    initialvalue=self.qty.get(sid, 0))
        if q is not None:
            self.qty[sid] = q
            self.render()

    @safe
    def process(self):
        if not self.ctx:
            raise POSError("Load a sale first.")
        if not any(self.qty.values()):
            raise POSError("Choose at least one item to return (double-click a row).")
        if not messagebox.askyesno("Confirm return", f"{self.refund.get()}\n\nProcess this return and add the "
                                   "items back to stock?", parent=self):
            return
        res = self.svc.create_return(self.app.user["user_id"], self.ctx["sale"]["sale_id"],
                                     self.qty, self.reason.get())
        messagebox.showinfo("Return processed", f"Refund to the customer: {money_cur(res['total_refund'])}",
                            parent=self)
        self.reason.set("")
        self.load()
        self.refresh()


# -------------------------------------------------------------------- stock tab
class StockTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        self.app, self.svc = app, app.svc

        top_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                               title="Current Stock Levels", padding=14)
        top_card.pack(fill="both", expand=True, pady=(0, 12))
        top = top_card.body

        bar = tk.Frame(top, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(0, 10))
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.load_products())
        RoundedEntry(bar, textvariable=self.search, width=230, height=34, radius=9,
                     bg_parent=THEME["bg_card"], prefix="⌕", allow_clear=True).pack(side="left", padx=(0, 12))
        self.low_only = tk.BooleanVar()
        ttk.Checkbutton(bar, text="Low stock only", variable=self.low_only,
                        command=self.load_products).pack(side="left")
        RoundedButton(bar, text="Adjust Stock", variant="primary", radius=9,
                      command=self.adjust, bg_parent=THEME["bg_card"]).pack(side="left", padx=12)
        RoundedButton(bar, text="Show all movements", variant="subtle", radius=9,
                      command=self.show_all, bg_parent=THEME["bg_card"]).pack(side="right")

        frame, self.ptree = make_tree(top, [
            ("code", "Code", 90, "w"), ("name", "Product", 260, "w"), ("cat", "Category", 120, "w"),
            ("stock", "In stock", 85, "e"), ("reorder", "Reorder level", 100, "e"), ("status", "Status", 95, "w")],
            height=8)
        frame.pack(fill="both", expand=True)
        self.ptree.bind("<<TreeviewSelect>>", lambda e: self.load_movements())

        mv_card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                              title="Stock Movement Ledger", padding=14)
        mv_card.pack(fill="both", expand=True)
        self.mv_title = tk.StringVar()
        tk.Label(mv_card.body, textvariable=self.mv_title, bg=THEME["bg_card"], fg=THEME["text_muted"],
                 font=font(9, "bold")).pack(anchor="w", pady=(0, 6))
        frame, self.mtree = make_tree(mv_card.body, [
            ("date", "Date", 145, "w"), ("code", "Code", 80, "w"), ("name", "Product", 180, "w"),
            ("type", "Type", 95, "w"), ("qty", "Qty", 60, "e"), ("ref", "Ref #", 60, "e"),
            ("user", "User", 120, "w"), ("remarks", "Remarks", 220, "w")], height=7)
        frame.pack(fill="both", expand=True)

    def refresh(self):
        self.load_products()
        self.load_movements()

    @safe
    def load_products(self):
        keep = selected_id(self.ptree)
        clear_tree(self.ptree)
        for idx, p in enumerate(self.svc.list_products(self.search.get().strip(), self.low_only.get())):
            low = p["stock_qty"] <= p["reorder_level"]
            tag = "low" if low else ("even" if idx % 2 else "odd")
            self.ptree.insert("", "end", iid=str(p["product_id"]), tags=(tag,), values=(
                p["product_code"], p["product_name"], p["category_name"], p["stock_qty"],
                p["reorder_level"], "LOW" if low else "OK"))
        if keep is not None and self.ptree.exists(str(keep)):
            self.ptree.selection_set(str(keep))

    @safe
    def load_movements(self):
        pid = selected_id(self.ptree)
        clear_tree(self.mtree)
        self.mv_title.set("Showing movements for the selected product" if pid else "Showing latest movements (all products)")
        for idx, m in enumerate(self.svc.list_movements(product_id=pid, limit=300)):
            self.mtree.insert("", "end", tags=("even" if idx % 2 else "odd",), values=(
                m["movement_date"], m["product_code"], m["product_name"], m["movement_type"],
                f"{m['quantity']:+d}", m["reference_id"] or "", m["user_name"], m["remarks"]))

    def show_all(self):
        self.ptree.selection_remove(self.ptree.selection())
        self.load_movements()

    def adjust(self):
        pid = selected_id(self.ptree)
        if pid is None:
            messagebox.showinfo("Select a product", "Please select a product first.", parent=self)
            return
        name = self.svc.get_product(pid)["product_name"]
        FormDialog(self, f"Adjust stock - {name}",
                   [dict(key="delta", label="Change (+ add, - remove)", required=True),
                    dict(key="remarks", label="Reason", required=True)], {},
                   on_submit=lambda d: self.svc.adjust_stock(self.app.user["user_id"], pid, d["delta"], d["remarks"]),
                   on_done=self.refresh)


# ------------------------------------------------------------------ reports tab
class ReportsTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=THEME["bg_app"], padx=16, pady=14)
        svc = app.svc
        self.reports = {
            "Sales by day": svc.report_sales_by_day,
            "Top selling products": svc.report_top_products,
            "Payment methods": svc.report_payment_methods,
            "Low stock items": svc.report_low_stock,
            "Stock movements": svc.report_stock_movements,
        }
        first = date.today().replace(day=1).isoformat()
        self.d_from, self.d_to = tk.StringVar(value=first), tk.StringVar(value=date.today().isoformat())
        self.which = tk.StringVar(value="Sales by day")
        self.cols, self.rows = [], []

        card = RoundedCard(self, bg_parent=THEME["bg_app"], radius=16, shadow=True,
                           title="Business Reports",
                           subtitle="Run date-range analytics and export results to CSV", padding=14)
        card.pack(fill="both", expand=True)
        body = card.body

        bar = tk.Frame(body, bg=THEME["bg_card"])
        bar.pack(fill="x", pady=(0, 12))
        tk.Label(bar, text="Report", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        RoundedSelect(bar, textvariable=self.which, values=list(self.reports),
                      width=205, height=34, radius=9, bg_parent=THEME["bg_card"]).pack(side="left", padx=(6, 14))
        tk.Label(bar, text="From", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        RoundedEntry(bar, textvariable=self.d_from, width=105, height=34, radius=9,
                     bg_parent=THEME["bg_card"]).pack(side="left", padx=(6, 10))
        tk.Label(bar, text="To", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(side="left")
        RoundedEntry(bar, textvariable=self.d_to, width=105, height=34, radius=9,
                     bg_parent=THEME["bg_card"]).pack(side="left", padx=(6, 14))
        RoundedButton(bar, text="Run Report", variant="primary", radius=9,
                      command=self.run, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)
        RoundedButton(bar, text="Export CSV", variant="secondary", radius=9,
                      command=self.export, bg_parent=THEME["bg_card"]).pack(side="left", padx=3)

        frame, self.tree = make_tree(body, [("c", "", 100, "w")], height=18)
        frame.pack(fill="both", expand=True)
        self.summary = tk.StringVar(value="Choose a report and press Run Report.")
        tk.Label(body, textvariable=self.summary, bg=THEME["bg_card"], fg=THEME["text"],
                 font=font(10, "bold")).pack(anchor="w", pady=(8, 0))

    def refresh(self):
        pass

    @safe
    def run(self):
        cols, rows, summary = self.reports[self.which.get()](self.d_from.get().strip(), self.d_to.get().strip())
        self.cols, self.rows = cols, rows
        clear_tree(self.tree)
        self.tree["columns"] = cols
        numeric_cols = {
            "Invoices", "Subtotal", "Discount", "Net sales", "Refunds",
            "Net after refunds", "Qty sold", "Sales value", "Payments",
            "Amount", "In stock", "Reorder level", "Qty",
        }
        for c in cols:
            anc = "e" if c in numeric_cols else "w"
            self.tree.heading(c, text=c, anchor=anc)
            self.tree.column(c, width=130, minwidth=65, anchor=anc, stretch=True)
        for idx, r in enumerate(rows):
            self.tree.insert("", "end", tags=("even" if idx % 2 else "odd",), values=r)
        self.summary.set(summary)

    def export(self):
        if not self.rows:
            messagebox.showinfo("Export", "Run a report first.", parent=self)
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialfile=f"{self.which.get().replace(' ', '_').lower()}_{stamp}.csv")
        if path:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                writer = csv.writer(fh)
                writer.writerow(self.cols)
                writer.writerows(self.rows)
            messagebox.showinfo("Export", f"Saved to {path}", parent=self)


# -------------------------------------------------------------------- modern login
class LoginFrame(tk.Frame):
    """Split-screen modern sign-in page with vector brand hero and floating rounded auth card."""

    def __init__(self, parent, on_login, on_toggle_theme=None):
        super().__init__(parent, bg=THEME["bg_app"])
        self.on_login = on_login

        self.columnconfigure(0, weight=5, uniform="login")
        self.columnconfigure(1, weight=6, uniform="login")
        self.rowconfigure(0, weight=1)

        # ---- Left Hero Panel (atmospheric dark canvas with glowing geometric shapes)
        self.hero = tk.Canvas(self, bg=THEME["bg_sidebar"], highlightthickness=0, bd=0)
        self.hero.grid(row=0, column=0, sticky="nsew")
        self.hero.bind("<Configure>", self._draw_hero)

        # ---- Right Auth Panel
        right = tk.Frame(self, bg=THEME["bg_app"])
        right.grid(row=0, column=1, sticky="nsew")

        if on_toggle_theme is not None:
            mode_lbl = "☀  Light Mode" if THEME["mode"] == "dark" else "☾  Dark Mode"
            RoundedButton(
                right, text=mode_lbl, variant="secondary", radius=10, height=34,
                command=on_toggle_theme, bg_parent=THEME["bg_app"],
            ).place(relx=1.0, x=-24, y=20, anchor="ne")

        card = RoundedCard(right, bg_parent=THEME["bg_app"], radius=22, shadow=True,
                           padding=30, auto_height=True)
        card.place(relx=0.5, rely=0.49, anchor="center", width=420)
        body = card.body

        PillBadge(body, text=SHOP_NAME.upper(), bg_color=THEME["primary_soft"],
                  fg_color=THEME["primary"], bg_parent=THEME["bg_card"]).pack(anchor="w")
        tk.Label(body, text="Welcome back", bg=THEME["bg_card"], fg=THEME["text"],
                 font=font(22, "bold")).pack(anchor="w", pady=(10, 2))
        tk.Label(body, text="Sign in to access your POS & sales dashboard",
                 bg=THEME["bg_card"], fg=THEME["text_muted"], font=font(10)).pack(anchor="w", pady=(0, 18))

        self.err_lbl = tk.Label(body, text="", bg=THEME["danger_soft"], fg=THEME["danger"],
                                font=font(9, "bold"), anchor="w", padx=12, pady=8)

        self.username = tk.StringVar()
        self.password = tk.StringVar()
        self.show_pw = tk.BooleanVar(value=False)

        self.user_lbl = tk.Label(body, text="Username", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                                 font=font(9, "bold"))
        self.user_lbl.pack(anchor="w", pady=(0, 5))
        self.user_entry = RoundedEntry(
            body, textvariable=self.username, width=340, height=42, radius=12,
            bg_parent=THEME["bg_card"], prefix="◉", input_font=font(10))
        self.user_entry.pack(fill="x", pady=(0, 14))

        tk.Label(body, text="Password", bg=THEME["bg_card"], fg=THEME["text_secondary"],
                 font=font(9, "bold")).pack(anchor="w", pady=(0, 5))
        self.pw_entry = RoundedEntry(
            body, textvariable=self.password, show="*", width=340, height=42, radius=12,
            bg_parent=THEME["bg_card"], prefix="◈", input_font=font(10))
        self.pw_entry.pack(fill="x")

        opts = tk.Frame(body, bg=THEME["bg_card"])
        opts.pack(fill="x", pady=(10, 18))
        ttk.Checkbutton(opts, text="Show password", variable=self.show_pw,
                        command=self._toggle_pw).pack(side="left")

        RoundedButton(body, text="Sign in to Workspace  →", variant="primary", radius=12,
                      height=44, btn_font=font(10, "bold"), command=self.submit,
                      bg_parent=THEME["bg_card"]).pack(fill="x")

        self.user_entry.bind_return(lambda e: self.pw_entry.focus_set())
        self.pw_entry.bind_return(lambda e: self.submit())
        self.user_entry.focus_set()

    def _draw_hero(self, event):
        c = self.hero
        c.delete("all")
        w, h = event.width, event.height
        if w < 100 or h < 100:
            return
        # Clean automotive geometric accents in Navy tones (no excessive colors)
        c.create_oval(-90, -90, 240, 240, fill=THEME["bg_sidebar_card"], outline="")
        c.create_oval(w - 220, h - 220, w + 90, h + 90, fill=THEME["bg_sidebar_card"], outline="")
        c.create_line(0, h - 140, w, h - 210, fill=THEME["navy_border"], width=1)

        px = max(36, int(w * 0.12))
        py = max(56, int(h * 0.21))

        # Vector rounded Racing Orange emblem
        draw_rounded_rect(c, px, py, px + 54, py + 54, r=16, fill=THEME["primary"], outline="")
        draw_rounded_rect(c, px + 14, py + 15, px + 40, py + 24, r=4, fill="#FFFFFF", outline="")
        draw_rounded_rect(c, px + 14, py + 29, px + 26, py + 39, r=4, fill="#FDE2C8", outline="")
        draw_rounded_rect(c, px + 30, py + 29, px + 40, py + 39, r=4, fill="#FFFFFF", outline="")

        c.create_text(px, py + 74, text=APP_TITLE, anchor="nw",
                      fill="#FFFFFF", font=font(24, "bold"))
        c.create_text(px, py + 118, text="Fast spare-parts billing, stock control,\nand clear monthly sales analytics.",
                      anchor="nw", fill="#B8C4D6", font=font(11))

        # Feature highlight pills
        feats = [
            ("⊞", "Instant barcode & quick cart billing"),
            ("◫", "Monthly sales dashboard & profit insights"),
            ("⊟", "Full spare-parts inventory & return ledger"),
        ]
        fy = py + 198
        for icon, text in feats:
            draw_rounded_rect(c, px, fy, min(w - px, px + 340), fy + 40, r=12,
                              fill=THEME["bg_sidebar_card"], outline=THEME["navy_border"], width=1)
            c.create_text(px + 20, fy + 20, text=icon, fill=THEME["primary"], font=font(11, "bold"))
            c.create_text(px + 42, fy + 20, text=text, anchor="w", fill="#FFFFFF", font=font(9, "bold"))
            fy += 52

        c.create_text(px, h - 34, text=f"{SHOP_NAME}  •  Automotive POS Suite",
                      anchor="sw", fill=THEME["text_secondary"], font=font(9))

    def _toggle_pw(self):
        self.pw_entry.configure_show("" if self.show_pw.get() else "*")

    def show_error(self, message):
        self.err_lbl.configure(text=message)
        self.err_lbl.pack(fill="x", pady=(0, 12), before=self.user_lbl)

    def submit(self):
        self.err_lbl.pack_forget()
        self.on_login(self.username.get(), self.password.get())
        self.password.set("")


# -------------------------------------------------------------------- app shell
class SidebarNavItem(tk.Canvas):
    """Smooth rounded pill navigation item for the sidebar."""

    def __init__(self, parent, icon, label, on_click):
        super().__init__(parent, height=33, bg=THEME["bg_sidebar"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.icon = icon
        self.label = label
        self.on_click = on_click
        self.active = False
        self.hover = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self.on_click())

    def set_active(self, active):
        self.active = active
        self._draw()

    def _set_hover(self, state):
        self.hover = state
        self._draw()

    def _draw(self):
        self.delete("all")
        w = max(80, self.winfo_width())
        h = 33
        if self.active:
            draw_rounded_rect(self, 2, 1, w - 2, h - 1, r=10, fill=THEME["bg_sidebar_active"], outline="")
            fg = "#FFFFFF"
            ico_fg = "#FFFFFF"
        elif self.hover:
            draw_rounded_rect(self, 2, 1, w - 2, h - 1, r=10, fill=THEME["bg_sidebar_hover"], outline="")
            fg = "#FFFFFF"
            ico_fg = THEME["primary"]
        else:
            fg = "#D4DCE8"
            ico_fg = "#94A3B8"

        self.create_text(20, h / 2, text=self.icon, fill=ico_fg, font=font(10, "bold"))
        self.create_text(42, h / 2, text=self.label, anchor="w", fill=fg, font=font(9, "bold"))


TAB_BUILDERS = {
    "Dashboard": DashboardTab,
    "POS": POSTab,
    "Sales": SalesTab,
    "Products": make_products_tab,
    "Customers": make_customers_tab,
    "Purchases": PurchasesTab,
    "Returns": ReturnsTab,
    "Stock": StockTab,
    "Suppliers": make_suppliers_tab,
    "Catalog": CatalogTab,
    "Reports": ReportsTab,
    "Users": UsersTab,
}


class App(tk.Tk):
    def __init__(self, svc):
        super().__init__()
        self.svc = svc
        self.user = None
        self.is_manager = False
        self.pages = {}
        self.nav_buttons = {}
        self.active_name = None
        self.login_frame = None

        self.title(APP_TITLE)
        saved_mode = self.svc.get_setting("theme_mode", "light")
        set_theme_mode(saved_mode)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        win_w = min(1340, max(980, sw - 60))
        win_h = min(820, max(600, sh - 70))
        pos_x = max(0, (sw - win_w) // 2)
        pos_y = max(0, (sh - win_h) // 2 - 15)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(980, 580)
        self.configure(bg=THEME["bg_app"])
        setup_styles(self)
        install_touch_and_wheel_scroll(self)

        self.container = tk.Frame(self, bg=THEME["bg_app"])
        self.container.pack(fill="both", expand=True)
        self.show_login()

    def toggle_theme(self):
        """Switch between Light and Dark modes while preserving active tab & POS cart."""
        new_mode = "dark" if THEME["mode"] == "light" else "light"
        set_theme_mode(new_mode)
        self.svc.set_setting("theme_mode", new_mode)
        setup_styles(self)
        self.configure(bg=THEME["bg_app"])
        self.container.configure(bg=THEME["bg_app"])

        if self.user is None:
            typed_user = self.login_frame.username.get() if self.login_frame else ""
            self.show_login()
            if typed_user and self.login_frame:
                self.login_frame.username.set(typed_user)
            return

        prev_tab = self.active_name
        pos_state = None
        if "POS" in self.pages:
            pos = self.pages["POS"]
            pos_state = {
                "cart": dict(pos.cart),
                "customer": pos.customer.get(),
                "discount": pos.discount.get(),
                "method": pos.method.get(),
                "tendered": pos.tendered.get(),
            }
        self.show_main(initial_tab=prev_tab)
        if pos_state and "POS" in self.pages:
            pos = self.pages["POS"]
            pos.cart = pos_state["cart"]
            if pos_state["customer"] in pos.customer_map:
                pos.customer.set(pos_state["customer"])
            pos.discount.set(pos_state["discount"])
            pos.method.set(pos_state["method"])
            pos.tendered.set(pos_state["tendered"])
            pos.render_cart()

    def _clear(self):
        for child in self.container.winfo_children():
            child.destroy()
        self.pages = {}
        self.nav_buttons = {}
        self.active_name = None
        self.login_frame = None

    def show_login(self):
        self._clear()
        self.user = None
        self.login_frame = LoginFrame(self.container, self.login, on_toggle_theme=self.toggle_theme)
        self.login_frame.pack(fill="both", expand=True)

    def login(self, username, password):
        try:
            self.user = self.svc.authenticate(username, password)
        except POSError as err:
            if self.login_frame is not None and self.login_frame.winfo_exists():
                self.login_frame.show_error(str(err))
            else:
                messagebox.showerror("Sign in failed", str(err), parent=self)
            return
        self.is_manager = self.user["role_name"] in ("Admin", "Manager")
        self.show_main()

    def show_main(self, initial_tab=None):
        self._clear()
        allowed = ACCESS.get(self.user["role_name"], ACCESS["Cashier"])

        # ---- Left Sidebar
        sidebar = tk.Frame(self.container, bg=THEME["bg_sidebar"], width=232)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=THEME["bg_sidebar"], padx=16, pady=12)
        brand.pack(fill="x")
        logo = tk.Canvas(brand, width=36, height=36, bg=THEME["bg_sidebar"], highlightthickness=0)
        logo.pack(side="left", padx=(0, 10))
        draw_rounded_rect(logo, 1, 1, 35, 35, r=10, fill=THEME["primary"], outline="")
        draw_rounded_rect(logo, 9, 10, 27, 16, r=2, fill="#FFFFFF", outline="")
        draw_rounded_rect(logo, 9, 19, 17, 26, r=2, fill="#FDE2C8", outline="")
        draw_rounded_rect(logo, 19, 19, 27, 26, r=2, fill="#FFFFFF", outline="")

        btxt = tk.Frame(brand, bg=THEME["bg_sidebar"])
        btxt.pack(side="left")
        tk.Label(btxt, text="Bike Parts POS", bg=THEME["bg_sidebar"], fg="#FFFFFF",
                 font=font(12, "bold")).pack(anchor="w")
        tk.Label(btxt, text=SHOP_NAME, bg=THEME["bg_sidebar"], fg=THEME["primary"],
                 font=font(8, "bold")).pack(anchor="w")

        tk.Frame(sidebar, bg=THEME["navy_border"], height=1).pack(fill="x", padx=14, pady=(0, 8))

        nav_list = tk.Frame(sidebar, bg=THEME["bg_sidebar"], padx=10)
        nav_list.pack(fill="both", expand=True)

        for name in ALL_TABS:
            if name not in allowed:
                continue
            icon, label, _ = NAV_META[name]
            item = SidebarNavItem(nav_list, icon, label, lambda n=name: self.navigate(n))
            item.pack(fill="x", pady=1)
            self.nav_buttons[name] = item

        # Rounded user profile card in sidebar
        ucard = RoundedCard(sidebar, bg_parent=THEME["bg_sidebar"], card_bg=THEME["bg_sidebar_card"],
                            border_color=THEME["navy_border"], radius=14, shadow=False, padding=10, auto_height=True)
        ucard.pack(fill="x", padx=12, pady=12)
        ubody = ucard.body

        urow = tk.Frame(ubody, bg=THEME["bg_sidebar_card"])
        urow.pack(fill="x", pady=(0, 8))
        initials = "".join(p[0].upper() for p in self.user["full_name"].split()[:2]) or "U"
        av = tk.Canvas(urow, width=34, height=34, bg=THEME["bg_sidebar_card"], highlightthickness=0)
        av.pack(side="left", padx=(0, 10))
        av.create_oval(1, 1, 33, 33, fill=THEME["primary"], outline="")
        av.create_text(17, 17, text=initials, fill="#FFFFFF", font=font(10, "bold"))

        uinfo = tk.Frame(urow, bg=THEME["bg_sidebar_card"])
        uinfo.pack(side="left", fill="x", expand=True)
        tk.Label(uinfo, text=self.user["full_name"], bg=THEME["bg_sidebar_card"], fg="#FFFFFF",
                 font=font(9, "bold"), anchor="w").pack(anchor="w")
        tk.Label(uinfo, text=self.user["role_name"], bg=THEME["bg_sidebar_card"], fg="#B8C4D6",
                 font=font(8), anchor="w").pack(anchor="w")

        RoundedButton(ubody, text="Log out", variant="dark", radius=9, height=30,
                      command=self.show_login, bg_parent=THEME["bg_sidebar_card"]).pack(fill="x")

        # ---- Right Main Shell (Dark Navy Navigation Bar + Light/Dark Workspace)
        main_shell = tk.Frame(self.container, bg=THEME["bg_app"])
        main_shell.pack(side="left", fill="both", expand=True)

        topbar = tk.Frame(main_shell, bg=THEME["topbar_bg"], padx=20, pady=12)
        topbar.pack(fill="x")
        tleft = tk.Frame(topbar, bg=THEME["topbar_bg"])
        tleft.pack(side="left")
        self.page_title_var = tk.StringVar()
        self.page_sub_var = tk.StringVar()
        tk.Label(tleft, textvariable=self.page_title_var, bg=THEME["topbar_bg"],
                 fg=THEME["topbar_fg"], font=font(15, "bold")).pack(anchor="w")
        tk.Label(tleft, textvariable=self.page_sub_var, bg=THEME["topbar_bg"],
                 fg=THEME["topbar_sub"], font=font(9)).pack(anchor="w")

        tright = tk.Frame(topbar, bg=THEME["topbar_bg"])
        tright.pack(side="right")
        PillBadge(tright, text=datetime.now().strftime("%a, %d %b %Y"),
                  bg_color=THEME["bg_sidebar_card"], fg_color="#E1E6ED",
                  bg_parent=THEME["topbar_bg"]).pack(side="left", padx=(0, 8))
        mode_lbl = "☀ Light" if THEME["mode"] == "dark" else "☾ Dark"
        RoundedButton(
            tright, text=mode_lbl, variant="dark", radius=10,
            height=34, command=self.toggle_theme, bg_parent=THEME["topbar_bg"],
        ).pack(side="left", padx=(0, 8))
        if "POS" in allowed:
            self.quick_pos_btn = RoundedButton(
                tright, text="+ New Sale (POS)", variant="primary", radius=10,
                height=34, command=lambda: self.navigate("POS"), bg_parent=THEME["topbar_bg"])
            self.quick_pos_btn.pack(side="left")
        else:
            self.quick_pos_btn = None

        tk.Frame(main_shell, bg=THEME["primary"], height=2).pack(fill="x")

        self.stage = tk.Frame(main_shell, bg=THEME["bg_app"])
        self.stage.pack(fill="both", expand=True)
        self.stage.rowconfigure(0, weight=1)
        self.stage.columnconfigure(0, weight=1)

        for name in ALL_TABS:
            if name in allowed:
                widget = TAB_BUILDERS[name](self.stage, self)
                widget.grid(row=0, column=0, sticky="nsew")
                self.pages[name] = widget

        default_tab = "Dashboard" if "Dashboard" in self.pages else next(iter(self.pages))
        target_tab = initial_tab if initial_tab in self.pages else default_tab
        self.navigate(target_tab)

    def navigate(self, name):
        if name not in self.pages:
            return
        self.active_name = name
        for n, btn in self.nav_buttons.items():
            btn.set_active(n == name)

        _, title, sub = NAV_META[name]
        self.page_title_var.set(title)
        self.page_sub_var.set(sub)
        if self.quick_pos_btn is not None:
            if name == "POS":
                self.quick_pos_btn.pack_forget()
            else:
                self.quick_pos_btn.pack(side="left")

        page = self.pages[name]
        page.tkraise()
        try:
            page.refresh()
        except Exception as err:
            messagebox.showerror("Error", str(err), parent=self)
