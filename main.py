import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import datetime
import random
import string

# ──────────────────────────────────────────────────────────────────
#  MATPLOTLIB IMPORT 
# ──────────────────────────────────────────────────────────────────
try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import matplotlib.patches as mpatches
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


# ══════════════════════════════════════════════════════════════════
#  CONSTANTS & THEME
# ══════════════════════════════════════════════════════════════════

DB_PATH = "inventory.db"
LOW_STOCK_THRESHOLD = 10

COLORS = {
    "bg_dark":       "#0D1117",
    "bg_panel":      "#161B22",
    "bg_card":       "#1C2128",
    "bg_input":      "#21262D",
    "border":        "#30363D",
    "accent":        "#58A6FF",
    "accent_green":  "#3FB950",
    "accent_red":    "#F85149",
    "accent_yellow": "#D29922",
    "accent_purple": "#BC8CFF",
    "accent_orange": "#FFA657",
    "text_primary":  "#E6EDF3",
    "text_secondary":"#8B949E",
    "text_muted":    "#484F58",
    "hover":         "#263340",
    "selected":      "#1F3A52",
    "sidebar_width": 220,
}

FONTS = {
    "title":    ("Segoe UI", 22, "bold"),
    "heading":  ("Segoe UI", 14, "bold"),
    "subhead":  ("Segoe UI", 11, "bold"),
    "body":     ("Segoe UI", 10),
    "body_b":   ("Segoe UI", 10, "bold"),
    "small":    ("Segoe UI", 9),
    "mono":     ("Consolas", 10),
    "mono_b":   ("Consolas", 11, "bold"),
    "big":      ("Segoe UI", 28, "bold"),
}


# ══════════════════════════════════════════════════════════════════
#  DATABASE LAYER
# ══════════════════════════════════════════════════════════════════

class Database:
    """All SQLite operations in one place."""

    def __init__(self, path: str = DB_PATH):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._enable_wal()
        self._create_tables()
        self._seed_demo_data()

    # ── internal ──────────────────────────────────────────────────

    def _enable_wal(self):
        self.conn.execute("PRAGMA journal_mode=WAL")

    def _create_tables(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL UNIQUE,
            contact     TEXT,
            email       TEXT,
            phone       TEXT,
            address     TEXT,
            created_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS products (
            id          TEXT    PRIMARY KEY,
            name        TEXT    NOT NULL,
            category    TEXT    NOT NULL,
            price       REAL    NOT NULL CHECK(price >= 0),
            quantity    INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
            supplier_id INTEGER REFERENCES suppliers(id),
            barcode     TEXT    UNIQUE,
            description TEXT,
            created_at  TEXT    DEFAULT (datetime('now')),
            updated_at  TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS sales (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id  TEXT    NOT NULL REFERENCES products(id),
            qty_sold    INTEGER NOT NULL CHECK(qty_sold > 0),
            unit_price  REAL    NOT NULL,
            total       REAL    GENERATED ALWAYS AS (qty_sold * unit_price) STORED,
            sale_date   TEXT    DEFAULT (datetime('now')),
            notes       TEXT
        );

        CREATE TABLE IF NOT EXISTS stock_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id  TEXT    NOT NULL REFERENCES products(id),
            change_type TEXT    NOT NULL,   -- 'ADD' | 'REMOVE' | 'ADJUST'
            qty_change  INTEGER NOT NULL,
            qty_before  INTEGER NOT NULL,
            qty_after   INTEGER NOT NULL,
            log_date    TEXT    DEFAULT (datetime('now')),
            notes       TEXT
        );
        """)
        self.conn.commit()

    def _seed_demo_data(self):
        """Populate with demo data only on first run."""
        if self.conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] > 0:
            return

        suppliers = [
            ("TechWorld Supplies",  "Ali Hassan",    "ali@techworld.pk",    "0300-1234567", "Lahore"),
            ("Global Electronics",  "Sara Khan",     "sara@globalelec.pk",  "0311-9876543", "Karachi"),
            ("Office Depot PK",     "Usman Raza",    "usman@officedepot.pk","0321-5554321", "Islamabad"),
            ("HomeGoods Direct",    "Fatima Malik",  "fatima@homegds.pk",   "0333-7778888", "Peshawar"),
        ]
        self.conn.executemany(
            "INSERT OR IGNORE INTO suppliers(name,contact,email,phone,address) VALUES(?,?,?,?,?)",
            suppliers
        )
        self.conn.commit()

        sup_ids = [r[0] for r in self.conn.execute("SELECT id FROM suppliers").fetchall()]

        demo_products = [
            ("Laptop Pro 15",       "Electronics",  85000, 24, 1),
            ("Wireless Mouse",      "Electronics",   1200, 87, 1),
            ("Mechanical Keyboard", "Electronics",   4500, 15, 1),
            ("USB-C Hub 7-Port",    "Electronics",   2800, 6,  2),
            ("4K Monitor 27\"",     "Electronics",  42000, 8,  2),
            ("Office Chair Ergo",   "Furniture",    18000, 12, 4),
            ("Standing Desk",       "Furniture",    35000, 5,  4),
            ("Notebook A4 (Pack)",  "Stationery",    350,  120, 3),
            ("Ball-Point Pens×12",  "Stationery",    180,  200, 3),
            ("Whiteboard Marker",   "Stationery",    220,  45,  3),
            ("Hand Sanitizer 500ml","Health",        350,  7,   4),
            ("N95 Mask (Box 50)",   "Health",        650,  30,  4),
            ("Coffee Mug 350ml",    "Kitchen",       480,  55,  4),
            ("Water Bottle 1L",     "Kitchen",       650,  9,   4),
            ("HDMI Cable 2m",       "Electronics",   450,  62,  2),
        ]

        for name, cat, price, qty, sup_idx in demo_products:
            pid = self._generate_pid()
            bc  = self._generate_barcode()
            sup = sup_ids[sup_idx - 1] if sup_idx <= len(sup_ids) else None
            self.conn.execute(
                "INSERT INTO products(id,name,category,price,quantity,supplier_id,barcode) VALUES(?,?,?,?,?,?,?)",
                (pid, name, cat, price, qty, sup, bc)
            )

        # seed some historical sales
        all_pids = [r[0] for r in self.conn.execute("SELECT id FROM products").fetchall()]
        for _ in range(60):
            pid   = random.choice(all_pids)
            qty   = random.randint(1, 5)
            price = self.conn.execute("SELECT price FROM products WHERE id=?", (pid,)).fetchone()[0]
            days_ago = random.randint(0, 30)
            sale_dt  = (datetime.datetime.now() - datetime.timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
            self.conn.execute(
                "INSERT INTO sales(product_id,qty_sold,unit_price,sale_date) VALUES(?,?,?,?)",
                (pid, qty, price, sale_dt)
            )
        self.conn.commit()

    # ── helpers ───────────────────────────────────────────────────

    @staticmethod
    def _generate_pid() -> str:
        return "PRD-" + "".join(random.choices(string.digits, k=6))

    @staticmethod
    def _generate_barcode() -> str:
        return "".join(random.choices(string.digits, k=13))

    # ── products ──────────────────────────────────────────────────

    def add_product(self, name, category, price, quantity, supplier_id, description="") -> str:
        pid = self._generate_pid()
        bc  = self._generate_barcode()
        self.conn.execute(
            "INSERT INTO products(id,name,category,price,quantity,supplier_id,barcode,description) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (pid, name, category, float(price), int(quantity), supplier_id or None, bc, description)
        )
        if quantity > 0:
            self.conn.execute(
                "INSERT INTO stock_log(product_id,change_type,qty_change,qty_before,qty_after,notes) "
                "VALUES(?,?,?,?,?,?)",
                (pid, "ADD", quantity, 0, quantity, "Initial stock")
            )
        self.conn.commit()
        return pid

    def update_product(self, pid, name, category, price, supplier_id, description):
        self.conn.execute(
            "UPDATE products SET name=?,category=?,price=?,supplier_id=?,description=?,"
            "updated_at=datetime('now') WHERE id=?",
            (name, category, float(price), supplier_id or None, description, pid)
        )
        self.conn.commit()

    def delete_product(self, pid):
        self.conn.execute("DELETE FROM products WHERE id=?", (pid,))
        self.conn.commit()

    def get_product(self, pid) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()

    def search_products(self, query: str = "", category: str = "All") -> list:
        sql = """
            SELECT p.*, s.name AS supplier_name
            FROM products p
            LEFT JOIN suppliers s ON p.supplier_id = s.id
            WHERE (LOWER(p.name) LIKE ? OR LOWER(p.id) LIKE ? OR LOWER(p.barcode) LIKE ?)
        """
        params = [f"%{query.lower()}%", f"%{query.lower()}%", f"%{query.lower()}%"]
        if category != "All":
            sql += " AND p.category=?"
            params.append(category)
        sql += " ORDER BY p.name"
        return self.conn.execute(sql, params).fetchall()

    def get_categories(self) -> list:
        rows = self.conn.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
        return ["All"] + [r[0] for r in rows]

    def get_low_stock(self, threshold: int = LOW_STOCK_THRESHOLD) -> list:
        return self.conn.execute(
            "SELECT p.*, s.name AS supplier_name FROM products p "
            "LEFT JOIN suppliers s ON p.supplier_id=s.id "
            "WHERE p.quantity <= ? ORDER BY p.quantity",
            (threshold,)
        ).fetchall()

    # ── stock ops ─────────────────────────────────────────────────

    def adjust_stock(self, pid, delta: int, change_type: str, notes: str = ""):
        row = self.conn.execute("SELECT quantity FROM products WHERE id=?", (pid,)).fetchone()
        if not row:
            raise ValueError("Product not found")
        before = row[0]
        after  = before + delta
        if after < 0:
            raise ValueError(f"Insufficient stock. Available: {before}")
        self.conn.execute(
            "UPDATE products SET quantity=?, updated_at=datetime('now') WHERE id=?",
            (after, pid)
        )
        self.conn.execute(
            "INSERT INTO stock_log(product_id,change_type,qty_change,qty_before,qty_after,notes) "
            "VALUES(?,?,?,?,?,?)",
            (pid, change_type, delta, before, after, notes)
        )
        self.conn.commit()
        return before, after

    # ── sales ─────────────────────────────────────────────────────

    def record_sale(self, pid, qty, notes=""):
        row = self.conn.execute("SELECT price, quantity FROM products WHERE id=?", (pid,)).fetchone()
        if not row:
            raise ValueError("Product not found")
        price, stock = row
        if qty > stock:
            raise ValueError(f"Only {stock} units available")
        self.conn.execute(
            "INSERT INTO sales(product_id,qty_sold,unit_price,notes) VALUES(?,?,?,?)",
            (pid, qty, price, notes)
        )
        before, after = self.adjust_stock(pid, -qty, "REMOVE", f"Sale: {qty} units")
        # commit done inside adjust_stock, but we also need the sale committed
        self.conn.commit()
        return price * qty  # return total

    def get_sales(self, days: int = 30) -> list:
        cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
        return self.conn.execute(
            "SELECT s.*, p.name AS product_name FROM sales s "
            "JOIN products p ON s.product_id=p.id "
            "WHERE s.sale_date >= ? ORDER BY s.sale_date DESC",
            (cutoff,)
        ).fetchall()

    def get_top_selling(self, limit: int = 5) -> list:
        return self.conn.execute(
            "SELECT p.name, SUM(s.qty_sold) AS total_qty, SUM(s.total) AS total_revenue "
            "FROM sales s JOIN products p ON s.product_id=p.id "
            "GROUP BY s.product_id ORDER BY total_qty DESC LIMIT ?",
            (limit,)
        ).fetchall()

    def get_daily_sales(self, days: int = 14) -> list:
        cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
        return self.conn.execute(
            "SELECT DATE(sale_date) AS day, SUM(total) AS revenue, SUM(qty_sold) AS units "
            "FROM sales WHERE sale_date >= ? GROUP BY day ORDER BY day",
            (cutoff,)
        ).fetchall()

    # ── suppliers ─────────────────────────────────────────────────

    def get_suppliers(self) -> list:
        return self.conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()

    def add_supplier(self, name, contact, email, phone, address):
        self.conn.execute(
            "INSERT INTO suppliers(name,contact,email,phone,address) VALUES(?,?,?,?,?)",
            (name, contact, email, phone, address)
        )
        self.conn.commit()

    def delete_supplier(self, sid):
        self.conn.execute("DELETE FROM suppliers WHERE id=?", (sid,))
        self.conn.commit()

    # ── reports ───────────────────────────────────────────────────

    def inventory_value(self) -> float:
        r = self.conn.execute("SELECT SUM(price*quantity) FROM products").fetchone()[0]
        return r or 0.0

    def total_products(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]

    def total_sales_today(self) -> float:
        r = self.conn.execute(
            "SELECT SUM(total) FROM sales WHERE DATE(sale_date)=DATE('now')"
        ).fetchone()[0]
        return r or 0.0

    def total_sales_month(self) -> float:
        r = self.conn.execute(
            "SELECT SUM(total) FROM sales WHERE strftime('%Y-%m',sale_date)=strftime('%Y-%m','now')"
        ).fetchone()[0]
        return r or 0.0

    def category_breakdown(self) -> list:
        return self.conn.execute(
            "SELECT category, COUNT(*) AS cnt, SUM(quantity) AS total_qty, "
            "SUM(price*quantity) AS total_val FROM products GROUP BY category ORDER BY total_val DESC"
        ).fetchall()

    def stock_log_history(self, pid=None, limit=50) -> list:
        if pid:
            return self.conn.execute(
                "SELECT l.*, p.name AS product_name FROM stock_log l "
                "JOIN products p ON l.product_id=p.id "
                "WHERE l.product_id=? ORDER BY l.log_date DESC LIMIT ?",
                (pid, limit)
            ).fetchall()
        return self.conn.execute(
            "SELECT l.*, p.name AS product_name FROM stock_log l "
            "JOIN products p ON l.product_id=p.id "
            "ORDER BY l.log_date DESC LIMIT ?",
            (limit,)
        ).fetchall()


# ══════════════════════════════════════════════════════════════════
#  REUSABLE UI WIDGETS
# ══════════════════════════════════════════════════════════════════

def styled_button(parent, text, command, color=None, width=None, **kw):
    bg = color or COLORS["accent"]
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=COLORS["text_primary"],
        font=FONTS["body_b"],
        bd=0, relief="flat", cursor="hand2",
        padx=14, pady=7,
        activebackground=COLORS["hover"],
        activeforeground=COLORS["text_primary"],
        **kw
    )
    if width:
        btn.config(width=width)

    def on_enter(e):
        btn.config(bg=_darken(bg))
    def on_leave(e):
        btn.config(bg=bg)

    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)
    return btn


def _darken(hex_color: str, factor: float = 0.85) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    return "#{:02x}{:02x}{:02x}".format(int(r*factor), int(g*factor), int(b*factor))


def labeled_entry(parent, label_text, row, col=0, width=26, default="", **grid_kw):
    tk.Label(parent, text=label_text, bg=COLORS["bg_card"],
             fg=COLORS["text_secondary"], font=FONTS["small"]).grid(
        row=row, column=col, sticky="w", padx=(8,4), pady=(8,0)
    )
    var = tk.StringVar(value=default)
    e = tk.Entry(parent, textvariable=var, width=width,
                 bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                 insertbackground=COLORS["accent"],
                 relief="flat", font=FONTS["body"],
                 bd=0, highlightthickness=1,
                 highlightbackground=COLORS["border"],
                 highlightcolor=COLORS["accent"])
    e.grid(row=row+1, column=col, sticky="ew", padx=(8,4), pady=(2,4), **grid_kw)
    return var, e


def section_title(parent, text, icon="●"):
    f = tk.Frame(parent, bg=COLORS["bg_panel"])
    f.pack(fill="x", padx=0, pady=(0,2))
    tk.Label(f, text=f"  {icon}  {text}", bg=COLORS["bg_panel"],
             fg=COLORS["text_primary"], font=FONTS["heading"]).pack(side="left", pady=8)
    tk.Frame(f, bg=COLORS["border"], height=1).pack(side="bottom", fill="x")
    return f


def make_treeview(parent, columns, heights=18):
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Dark.Treeview",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_card"],
        rowheight=28,
        font=FONTS["body"]
    )
    style.configure("Dark.Treeview.Heading",
        background=COLORS["bg_input"],
        foreground=COLORS["accent"],
        font=FONTS["body_b"],
        relief="flat"
    )
    style.map("Dark.Treeview",
        background=[("selected", COLORS["selected"])],
        foreground=[("selected", COLORS["text_primary"])]
    )

    tree = ttk.Treeview(parent, columns=columns, show="headings",
                        style="Dark.Treeview", height=heights)
    return tree


def card_frame(parent, **pack_kw):
    f = tk.Frame(parent, bg=COLORS["bg_card"], bd=0,
                 highlightthickness=1, highlightbackground=COLORS["border"])
    f.pack(**pack_kw)
    return f


def stat_card(parent, title, value, icon, accent, col):
    f = tk.Frame(parent, bg=COLORS["bg_card"],
                 highlightthickness=1, highlightbackground=COLORS["border"])
    f.grid(row=0, column=col, padx=8, pady=8, sticky="nsew", ipadx=16, ipady=12)

    tk.Label(f, text=icon, bg=COLORS["bg_card"], fg=accent,
             font=("Segoe UI Emoji", 22)).pack(anchor="w", padx=12, pady=(12,0))
    lbl_val = tk.Label(f, text=value, bg=COLORS["bg_card"],
                       fg=accent, font=FONTS["big"])
    lbl_val.pack(anchor="w", padx=12)
    tk.Label(f, text=title, bg=COLORS["bg_card"],
             fg=COLORS["text_secondary"], font=FONTS["small"]).pack(anchor="w", padx=12, pady=(0,10))
    return lbl_val


# ══════════════════════════════════════════════════════════════════
#  MODAL DIALOGS
# ══════════════════════════════════════════════════════════════════

class ProductDialog(tk.Toplevel):
    """Add / Edit product dialog."""

    def __init__(self, parent, db: Database, product_row=None, on_save=None):
        super().__init__(parent)
        self.db = db
        self.product_row = product_row
        self.on_save = on_save
        self.result = None

        title = "Edit Product" if product_row else "Add New Product"
        self.title(title)
        self.geometry("480x560")
        self.resizable(False, False)
        self.configure(bg=COLORS["bg_card"])
        self.grab_set()
        self._center()
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 480) // 2
        y = (self.winfo_screenheight() - 560) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        # Header
        hdr = tk.Frame(self, bg=COLORS["accent"], height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        title_text = "✏  Edit Product" if self.product_row else "➕  Add New Product"
        tk.Label(hdr, text=title_text, bg=COLORS["accent"],
                 fg="white", font=FONTS["subhead"]).pack(side="left", padx=16, pady=10)

        body = tk.Frame(self, bg=COLORS["bg_card"])
        body.pack(fill="both", expand=True, padx=20, pady=16)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        p = self.product_row
        self.var_name, _ = labeled_entry(body, "Product Name *", 0, 0,
                                          default=p["name"] if p else "", columnspan=2)
        self.var_cat, _  = labeled_entry(body, "Category *", 2, 0,
                                          default=p["category"] if p else "")
        self.var_price, _ = labeled_entry(body, "Price (PKR) *", 2, 1,
                                           default=str(p["price"]) if p else "")

        # Quantity only for new products
        if not p:
            self.var_qty, _ = labeled_entry(body, "Initial Quantity *", 4, 0,
                                             default="0")
        else:
            self.var_qty = tk.StringVar(value=str(p["quantity"]))

        # Supplier dropdown
        tk.Label(body, text="Supplier", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).grid(
            row=4 if not p else 4, column=1, sticky="w", padx=(8,4), pady=(8,0)
        )
        suppliers = self.db.get_suppliers()
        sup_names = ["— None —"] + [s["name"] for s in suppliers]
        self.sup_ids = [None] + [s["id"] for s in suppliers]
        self.var_sup = tk.StringVar()
        self.cb_sup = ttk.Combobox(body, textvariable=self.var_sup,
                                    values=sup_names, state="readonly", width=22)
        style = ttk.Style()
        style.configure("TCombobox", fieldbackground=COLORS["bg_input"],
                         background=COLORS["bg_input"], foreground=COLORS["text_primary"])
        if p and p["supplier_id"]:
            for i, sid in enumerate(self.sup_ids):
                if sid == p["supplier_id"]:
                    self.cb_sup.current(i)
                    break
        else:
            self.cb_sup.current(0)
        self.cb_sup.grid(row=5, column=1, sticky="ew", padx=(8,4), pady=(2,4))

        # Description
        tk.Label(body, text="Description", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).grid(
            row=6, column=0, columnspan=2, sticky="w", padx=(8,4), pady=(8,0)
        )
        self.txt_desc = tk.Text(body, height=4, bg=COLORS["bg_input"],
                                 fg=COLORS["text_primary"], font=FONTS["body"],
                                 insertbackground=COLORS["accent"],
                                 relief="flat", bd=0,
                                 highlightthickness=1,
                                 highlightbackground=COLORS["border"],
                                 highlightcolor=COLORS["accent"])
        self.txt_desc.grid(row=7, column=0, columnspan=2, sticky="ew",
                            padx=(8,4), pady=(2,4))
        if p and p["description"]:
            self.txt_desc.insert("1.0", p["description"])

        # Buttons
        btn_row = tk.Frame(self, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", padx=20, pady=(0,16))
        styled_button(btn_row, "Cancel", self.destroy,
                       color=COLORS["bg_input"]).pack(side="right", padx=(4,0))
        styled_button(btn_row, "  Save  ", self._save,
                       color=COLORS["accent_green"]).pack(side="right")

    def _save(self):
        name  = self.var_name.get().strip()
        cat   = self.var_cat.get().strip()
        price_s = self.var_price.get().strip()
        qty_s   = self.var_qty.get().strip()
        desc  = self.txt_desc.get("1.0", "end-1c").strip()

        # Validation
        if not name:
            messagebox.showerror("Validation", "Product name is required.", parent=self)
            return
        if not cat:
            messagebox.showerror("Validation", "Category is required.", parent=self)
            return
        try:
            price = float(price_s)
            if price < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Enter a valid non-negative price.", parent=self)
            return
        try:
            qty = int(qty_s)
            if qty < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Enter a valid non-negative quantity.", parent=self)
            return

        sup_idx = self.cb_sup.current()
        sup_id  = self.sup_ids[sup_idx] if sup_idx >= 0 else None

        try:
            if self.product_row:
                self.db.update_product(self.product_row["id"], name, cat, price, sup_id, desc)
                messagebox.showinfo("Success", f"Product '{name}' updated.", parent=self)
            else:
                pid = self.db.add_product(name, cat, price, qty, sup_id, desc)
                messagebox.showinfo("Success", f"Product added!\nID: {pid}", parent=self)
            if self.on_save:
                self.on_save()
            self.destroy()
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)


class SaleDialog(tk.Toplevel):
    """Record a sale dialog."""

    def __init__(self, parent, db: Database, product_row, on_save=None):
        super().__init__(parent)
        self.db = db
        self.product_row = product_row
        self.on_save = on_save

        self.title("Record Sale")
        self.geometry("380x300")
        self.resizable(False, False)
        self.configure(bg=COLORS["bg_card"])
        self.grab_set()
        self._center()
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 380) // 2
        y = (self.winfo_screenheight() - 300) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        hdr = tk.Frame(self, bg=COLORS["accent_green"], height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="🛒  Record Sale", bg=COLORS["accent_green"],
                 fg="white", font=FONTS["subhead"]).pack(side="left", padx=16)

        body = tk.Frame(self, bg=COLORS["bg_card"])
        body.pack(fill="both", expand=True, padx=20, pady=16)

        p = self.product_row
        info_text = f"{p['name']}\nStock: {p['quantity']}  |  Price: PKR {p['price']:,.2f}"
        tk.Label(body, text=info_text, bg=COLORS["bg_card"],
                 fg=COLORS["text_primary"], font=FONTS["body_b"],
                 justify="left").pack(anchor="w", pady=(0,12))

        tk.Frame(body, bg=COLORS["border"], height=1).pack(fill="x", pady=4)

        tk.Label(body, text="Quantity to Sell *", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(anchor="w", pady=(8,2))
        self.var_qty = tk.StringVar(value="1")
        tk.Entry(body, textvariable=self.var_qty, width=20,
                 bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                 insertbackground=COLORS["accent"], relief="flat",
                 font=FONTS["mono_b"], bd=0, highlightthickness=1,
                 highlightbackground=COLORS["border"],
                 highlightcolor=COLORS["accent"]).pack(anchor="w", pady=(0,8))

        tk.Label(body, text="Notes (optional)", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(anchor="w", pady=(0,2))
        self.var_notes = tk.StringVar()
        tk.Entry(body, textvariable=self.var_notes, width=36,
                 bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                 insertbackground=COLORS["accent"], relief="flat",
                 font=FONTS["body"], bd=0, highlightthickness=1,
                 highlightbackground=COLORS["border"],
                 highlightcolor=COLORS["accent"]).pack(anchor="w")

        btn_row = tk.Frame(self, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", padx=20, pady=(0,16))
        styled_button(btn_row, "Cancel", self.destroy,
                       color=COLORS["bg_input"]).pack(side="right", padx=(4,0))
        styled_button(btn_row, "Confirm Sale", self._confirm,
                       color=COLORS["accent_green"]).pack(side="right")

    def _confirm(self):
        try:
            qty = int(self.var_qty.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Enter a positive integer quantity.", parent=self)
            return
        notes = self.var_notes.get().strip()
        try:
            total = self.db.record_sale(self.product_row["id"], qty, notes)
            messagebox.showinfo(
                "Sale Recorded",
                f"✅  {qty} × {self.product_row['name']}\n"
                f"Total Revenue: PKR {total:,.2f}",
                parent=self
            )
            if self.on_save:
                self.on_save()
            self.destroy()
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)


class StockAdjustDialog(tk.Toplevel):
    """Adjust stock quantity."""

    def __init__(self, parent, db: Database, product_row, on_save=None):
        super().__init__(parent)
        self.db = db
        self.product_row = product_row
        self.on_save = on_save

        self.title("Adjust Stock")
        self.geometry("360x260")
        self.resizable(False, False)
        self.configure(bg=COLORS["bg_card"])
        self.grab_set()
        self._center()
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 360) // 2
        y = (self.winfo_screenheight() - 260) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        hdr = tk.Frame(self, bg=COLORS["accent_orange"], height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="📦  Adjust Stock", bg=COLORS["accent_orange"],
                 fg="white", font=FONTS["subhead"]).pack(side="left", padx=16)

        body = tk.Frame(self, bg=COLORS["bg_card"])
        body.pack(fill="both", expand=True, padx=20, pady=16)

        p = self.product_row
        tk.Label(body, text=f"{p['name']}  —  Stock: {p['quantity']}",
                 bg=COLORS["bg_card"], fg=COLORS["text_primary"],
                 font=FONTS["body_b"]).pack(anchor="w", pady=(0,12))

        tk.Label(body, text="Operation", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(anchor="w", pady=(0,2))
        self.var_op = tk.StringVar(value="ADD")
        op_frame = tk.Frame(body, bg=COLORS["bg_card"])
        op_frame.pack(anchor="w", pady=(0,8))
        for op, lbl in [("ADD","Add Stock"), ("REMOVE","Remove Stock"), ("ADJUST","Set Exact")]:
            tk.Radiobutton(op_frame, text=lbl, variable=self.var_op, value=op,
                            bg=COLORS["bg_card"], fg=COLORS["text_primary"],
                            selectcolor=COLORS["bg_input"],
                            activebackground=COLORS["bg_card"],
                            font=FONTS["small"]).pack(side="left", padx=4)

        tk.Label(body, text="Quantity *", bg=COLORS["bg_card"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(anchor="w", pady=(0,2))
        self.var_qty = tk.StringVar(value="1")
        tk.Entry(body, textvariable=self.var_qty, width=16,
                 bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                 insertbackground=COLORS["accent"], relief="flat",
                 font=FONTS["mono_b"], bd=0, highlightthickness=1,
                 highlightbackground=COLORS["border"],
                 highlightcolor=COLORS["accent"]).pack(anchor="w")

        btn_row = tk.Frame(self, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", padx=20, pady=(0,16))
        styled_button(btn_row, "Cancel", self.destroy,
                       color=COLORS["bg_input"]).pack(side="right", padx=(4,0))
        styled_button(btn_row, "Apply", self._apply,
                       color=COLORS["accent_orange"]).pack(side="right")

    def _apply(self):
        try:
            qty = int(self.var_qty.get())
            if qty < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Enter a valid non-negative integer.", parent=self)
            return
        op = self.var_op.get()
        p  = self.product_row
        try:
            if op == "ADJUST":
                delta = qty - p["quantity"]
                ct    = "ADJUST"
            elif op == "ADD":
                delta = qty
                ct    = "ADD"
            else:
                delta = -qty
                ct    = "REMOVE"
            before, after = self.db.adjust_stock(p["id"], delta, ct)
            messagebox.showinfo(
                "Done",
                f"{p['name']}\n{before} → {after} units",
                parent=self
            )
            if self.on_save:
                self.on_save()
            self.destroy()
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)


class SupplierDialog(tk.Toplevel):
    """Manage suppliers."""

    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.db = db
        self.title("Supplier Management")
        self.geometry("700x480")
        self.configure(bg=COLORS["bg_panel"])
        self.grab_set()
        self._center()
        self._build()

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 700) // 2
        y = (self.winfo_screenheight() - 480) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        hdr = tk.Frame(self, bg=COLORS["accent_purple"], height=48)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="🏢  Supplier Management", bg=COLORS["accent_purple"],
                 fg="white", font=FONTS["subhead"]).pack(side="left", padx=16)

        main = tk.Frame(self, bg=COLORS["bg_panel"])
        main.pack(fill="both", expand=True, padx=16, pady=12)
        main.columnconfigure(0, weight=3)
        main.columnconfigure(1, weight=2)
        main.rowconfigure(0, weight=1)

        # Tree
        tree_frame = tk.Frame(main, bg=COLORS["bg_card"],
                               highlightthickness=1, highlightbackground=COLORS["border"])
        tree_frame.grid(row=0, column=0, sticky="nsew", padx=(0,8))

        cols = ("Name", "Contact", "Email", "Phone")
        self.tree = make_treeview(tree_frame, cols, heights=14)
        for c, w in zip(cols, [160, 110, 170, 110]):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, padx=4, pady=4)
        self._load_tree()

        # Form
        form = tk.Frame(main, bg=COLORS["bg_card"],
                         highlightthickness=1, highlightbackground=COLORS["border"])
        form.grid(row=0, column=1, sticky="nsew")
        form.columnconfigure(0, weight=1)

        tk.Label(form, text="Add New Supplier", bg=COLORS["bg_card"],
                 fg=COLORS["accent"], font=FONTS["subhead"]).grid(
            row=0, column=0, sticky="w", padx=12, pady=(12,4)
        )

        fields = [("Name *", ""), ("Contact", ""), ("Email", ""), ("Phone", ""), ("Address", "")]
        self.sup_vars = []
        for i, (lbl, val) in enumerate(fields):
            tk.Label(form, text=lbl, bg=COLORS["bg_card"],
                     fg=COLORS["text_secondary"], font=FONTS["small"]).grid(
                row=1+i*2, column=0, sticky="w", padx=12, pady=(6,0)
            )
            v = tk.StringVar(value=val)
            tk.Entry(form, textvariable=v, bg=COLORS["bg_input"],
                     fg=COLORS["text_primary"], font=FONTS["body"],
                     insertbackground=COLORS["accent"], relief="flat",
                     bd=0, highlightthickness=1,
                     highlightbackground=COLORS["border"],
                     highlightcolor=COLORS["accent"]).grid(
                row=2+i*2, column=0, sticky="ew", padx=12, pady=(0,2)
            )
            self.sup_vars.append(v)

        btn_f = tk.Frame(form, bg=COLORS["bg_card"])
        btn_f.grid(row=11, column=0, sticky="ew", padx=12, pady=(8,8))
        styled_button(btn_f, "Add Supplier", self._add_sup,
                       color=COLORS["accent_purple"]).pack(fill="x", pady=(0,4))
        styled_button(btn_f, "Delete Selected", self._del_sup,
                       color=COLORS["accent_red"]).pack(fill="x")

    def _load_tree(self):
        self.tree.delete(*self.tree.get_children())
        self._sup_rows = self.db.get_suppliers()
        for s in self._sup_rows:
            self.tree.insert("", "end", iid=str(s["id"]),
                              values=(s["name"], s["contact"] or "", s["email"] or "", s["phone"] or ""))

    def _add_sup(self):
        vals = [v.get().strip() for v in self.sup_vars]
        if not vals[0]:
            messagebox.showerror("Validation", "Supplier name required.", parent=self)
            return
        try:
            self.db.add_supplier(*vals)
            for v in self.sup_vars:
                v.set("")
            self._load_tree()
        except Exception as ex:
            messagebox.showerror("Error", str(ex), parent=self)

    def _del_sup(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a supplier first.", parent=self)
            return
        if messagebox.askyesno("Confirm", "Delete selected supplier?", parent=self):
            self.db.delete_supplier(int(sel[0]))
            self._load_tree()


# ══════════════════════════════════════════════════════════════════
#  CHART PANEL
# ══════════════════════════════════════════════════════════════════

class ChartPanel(tk.Frame):
    """Embedded matplotlib charts."""

    def __init__(self, parent, db: Database):
        super().__init__(parent, bg=COLORS["bg_panel"])
        self.db = db
        self._build()

    def _build(self):
        section_title(self, "Sales Analytics", "📈")
        if not MATPLOTLIB_AVAILABLE:
            tk.Label(self, text="📦  Install matplotlib to enable charts\n  pip install matplotlib",
                     bg=COLORS["bg_panel"], fg=COLORS["text_secondary"],
                     font=FONTS["body"], justify="center").pack(expand=True)
            return

        tab_bar = tk.Frame(self, bg=COLORS["bg_panel"])
        tab_bar.pack(fill="x", padx=8, pady=4)
        self.chart_frame = tk.Frame(self, bg=COLORS["bg_dark"])
        self.chart_frame.pack(fill="both", expand=True, padx=8, pady=4)

        tabs = [
            ("Daily Revenue",  self._chart_daily),
            ("Top Products",   self._chart_top),
            ("Category Split", self._chart_category),
        ]
        for lbl, cmd in tabs:
            styled_button(tab_bar, lbl, cmd,
                           color=COLORS["bg_input"]).pack(side="left", padx=4)

        self._chart_daily()

    def _clear(self):
        for w in self.chart_frame.winfo_children():
            w.destroy()

    def _chart_daily(self):
        if not MATPLOTLIB_AVAILABLE:
            return
        self._clear()
        rows = self.db.get_daily_sales(14)
        days = [r["day"][-5:] for r in rows]  # MM-DD
        rev  = [r["revenue"] for r in rows]

        fig = Figure(figsize=(8, 3.6), facecolor=COLORS["bg_dark"])
        ax  = fig.add_subplot(111, facecolor=COLORS["bg_card"])
        if days:
            bars = ax.bar(days, rev, color=COLORS["accent"], width=0.6,
                           edgecolor="none", zorder=3)
            for bar, val in zip(bars, rev):
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(rev)*0.01,
                        f"{val/1000:.0f}k", ha="center", va="bottom",
                        color=COLORS["accent"], fontsize=7)
        ax.set_title("Daily Revenue (last 14 days)", color=COLORS["text_primary"],
                      fontsize=10, pad=8)
        ax.tick_params(colors=COLORS["text_secondary"], labelsize=7)
        ax.yaxis.label.set_color(COLORS["text_secondary"])
        ax.set_ylabel("PKR")
        for spine in ax.spines.values():
            spine.set_edgecolor(COLORS["border"])
        ax.yaxis.set_tick_params(labelcolor=COLORS["text_secondary"])
        ax.grid(axis="y", color=COLORS["border"], linewidth=0.5, zorder=0)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _chart_top(self):
        if not MATPLOTLIB_AVAILABLE:
            return
        self._clear()
        rows = self.db.get_top_selling(8)
        if not rows:
            tk.Label(self.chart_frame, text="No sales data yet.",
                     bg=COLORS["bg_dark"], fg=COLORS["text_secondary"],
                     font=FONTS["body"]).pack(expand=True)
            return
        names = [r["name"][:18] for r in rows]
        qtys  = [r["total_qty"] for r in rows]
        pal   = [COLORS["accent"], COLORS["accent_green"], COLORS["accent_purple"],
                  COLORS["accent_orange"], COLORS["accent_yellow"],
                  "#60CFFF", "#FF8080", "#80FFB8"]

        fig = Figure(figsize=(8, 3.6), facecolor=COLORS["bg_dark"])
        ax  = fig.add_subplot(111, facecolor=COLORS["bg_card"])
        bars = ax.barh(names[::-1], qtys[::-1], color=pal[:len(names)], edgecolor="none")
        ax.set_title("Top Selling Products (units sold)", color=COLORS["text_primary"],
                      fontsize=10, pad=8)
        ax.tick_params(colors=COLORS["text_secondary"], labelsize=8)
        ax.set_xlabel("Units Sold", color=COLORS["text_secondary"])
        for spine in ax.spines.values():
            spine.set_edgecolor(COLORS["border"])
        ax.grid(axis="x", color=COLORS["border"], linewidth=0.5, zorder=0)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _chart_category(self):
        if not MATPLOTLIB_AVAILABLE:
            return
        self._clear()
        rows = self.db.category_breakdown()
        if not rows:
            return
        labels = [r["category"] for r in rows]
        vals   = [r["total_val"] for r in rows]
        pal    = [COLORS["accent"], COLORS["accent_green"], COLORS["accent_purple"],
                   COLORS["accent_orange"], COLORS["accent_yellow"],
                   "#60CFFF", "#FF8080"]

        fig = Figure(figsize=(8, 3.6), facecolor=COLORS["bg_dark"])
        ax  = fig.add_subplot(111, facecolor=COLORS["bg_dark"])
        wedges, texts, autotexts = ax.pie(
            vals, labels=labels, autopct="%1.0f%%", startangle=140,
            colors=pal[:len(labels)], pctdistance=0.82,
            wedgeprops=dict(width=0.5, edgecolor=COLORS["bg_dark"], linewidth=2)
        )
        for t in texts:
            t.set_color(COLORS["text_secondary"])
            t.set_fontsize(9)
        for at in autotexts:
            at.set_color(COLORS["bg_dark"])
            at.set_fontsize(8)
            at.set_fontweight("bold")
        ax.set_title("Inventory Value by Category", color=COLORS["text_primary"],
                      fontsize=10, pad=8)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def refresh(self):
        if MATPLOTLIB_AVAILABLE:
            self._chart_daily()


# ══════════════════════════════════════════════════════════════════
#  PAGE: DASHBOARD
# ══════════════════════════════════════════════════════════════════

class DashboardPage(tk.Frame):

    def __init__(self, parent, db: Database):
        super().__init__(parent, bg=COLORS["bg_panel"])
        self.db = db
        self._build()

    def _build(self):
        # ── stat cards
        section_title(self, "Overview", "🏠")

        cards_frame = tk.Frame(self, bg=COLORS["bg_panel"])
        cards_frame.pack(fill="x", padx=16, pady=(8,4))
        for i in range(4):
            cards_frame.columnconfigure(i, weight=1)

        self.lbl_products = stat_card(cards_frame, "Total Products",
            str(self.db.total_products()), "📦", COLORS["accent"], 0)
        self.lbl_value = stat_card(cards_frame, "Inventory Value",
            f"PKR {self.db.inventory_value():,.0f}", "💰", COLORS["accent_green"], 1)
        self.lbl_today = stat_card(cards_frame, "Sales Today",
            f"PKR {self.db.total_sales_today():,.0f}", "🛒", COLORS["accent_orange"], 2)
        self.lbl_month = stat_card(cards_frame, "Sales This Month",
            f"PKR {self.db.total_sales_month():,.0f}", "📅", COLORS["accent_purple"], 3)

        # ── low stock alert banner
        low = self.db.get_low_stock()
        if low:
            banner = tk.Frame(self, bg=COLORS["accent_red"],
                               highlightthickness=0)
            banner.pack(fill="x", padx=16, pady=(4,0))
            count = len(low)
            names = ", ".join(r["name"] for r in low[:3])
            suffix = f" +{count-3} more" if count > 3 else ""
            tk.Label(banner,
                     text=f"⚠  LOW STOCK ALERT  ({count} item{'s' if count>1 else ''}): {names}{suffix}",
                     bg=COLORS["accent_red"], fg="white",
                     font=FONTS["body_b"], anchor="w").pack(fill="x", padx=12, pady=6)

        # ── charts
        if MATPLOTLIB_AVAILABLE:
            self.chart_panel = ChartPanel(self, self.db)
            self.chart_panel.pack(fill="both", expand=True, padx=16, pady=8)

        # ── recent sales
        section_title(self, "Recent Transactions", "🧾")
        tf = tk.Frame(self, bg=COLORS["bg_card"],
                       highlightthickness=1, highlightbackground=COLORS["border"])
        tf.pack(fill="x", padx=16, pady=(0,12))

        cols = ("Date", "Product", "Qty", "Unit Price", "Total")
        tree = make_treeview(tf, cols, heights=6)
        for c, w in zip(cols, [140, 220, 60, 100, 110]):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="w" if c == "Product" else "center")

        for s in self.db.get_sales(7):
            tree.insert("", "end", values=(
                s["sale_date"][:16], s["product_name"],
                s["qty_sold"],
                f"PKR {s['unit_price']:,.2f}",
                f"PKR {s['total']:,.2f}"
            ))

        sb = ttk.Scrollbar(tf, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tree.pack(fill="both", padx=4, pady=4)

    def refresh(self):
        for w in self.winfo_children():
            w.destroy()
        self._build()


# ══════════════════════════════════════════════════════════════════
#  PAGE: INVENTORY
# ══════════════════════════════════════════════════════════════════

class InventoryPage(tk.Frame):

    def __init__(self, parent, db: Database):
        super().__init__(parent, bg=COLORS["bg_panel"])
        self.db = db
        self._build()

    def _build(self):
        section_title(self, "Inventory Management", "📦")

        # ── toolbar
        toolbar = tk.Frame(self, bg=COLORS["bg_panel"])
        toolbar.pack(fill="x", padx=16, pady=(8,4))

        tk.Label(toolbar, text="🔍", bg=COLORS["bg_panel"],
                 fg=COLORS["text_secondary"], font=FONTS["body"]).pack(side="left")
        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self._load_tree())
        search_entry = tk.Entry(toolbar, textvariable=self.var_search, width=28,
                                bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                                insertbackground=COLORS["accent"],
                                relief="flat", font=FONTS["body"],
                                bd=0, highlightthickness=1,
                                highlightbackground=COLORS["border"],
                                highlightcolor=COLORS["accent"])
        search_entry.pack(side="left", padx=4, ipady=4)
        tk.Label(toolbar, text="  Category:", bg=COLORS["bg_panel"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(side="left")
        self.var_cat = tk.StringVar(value="All")
        self.var_cat.trace_add("write", lambda *_: self._load_tree())
        self.cb_cat = ttk.Combobox(toolbar, textvariable=self.var_cat,
                                    values=self.db.get_categories(),
                                    state="readonly", width=14)
        self.cb_cat.pack(side="left", padx=4)

        # Action buttons
        for lbl, cmd, col in [
            ("＋ Add Product", self._add_product, COLORS["accent"]),
            ("✏  Edit",       self._edit_product, COLORS["accent_orange"]),
            ("🛒 Sell",       self._sell_product, COLORS["accent_green"]),
            ("📦 Adjust Stock",self._adjust_stock,COLORS["accent_purple"]),
            ("🗑  Delete",    self._delete_product,COLORS["accent_red"]),
        ]:
            styled_button(toolbar, lbl, cmd, color=col).pack(side="right", padx=3)

        # ── treeview
        tree_wrap = tk.Frame(self, bg=COLORS["bg_card"],
                              highlightthickness=1, highlightbackground=COLORS["border"])
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0,8))

        cols = ("ID", "Name", "Category", "Price", "Stock", "Value", "Barcode", "Supplier")
        self.tree = make_treeview(tree_wrap, cols)
        widths = [90, 200, 110, 90, 70, 100, 130, 140]
        anchors = ["w", "w", "w", "e", "center", "e", "w", "w"]
        for c, w, a in zip(cols, widths, anchors):
            self.tree.heading(c, text=c,
                               command=lambda col=c: self._sort_by(col))
            self.tree.column(c, width=w, anchor=a)

        # row tags
        self.tree.tag_configure("low", foreground=COLORS["accent_red"])
        self.tree.tag_configure("ok",  foreground=COLORS["text_primary"])

        ysb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        xsb = ttk.Scrollbar(tree_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True, padx=4, pady=4)

        # status bar
        self.lbl_status = tk.Label(self, text="", bg=COLORS["bg_panel"],
                                    fg=COLORS["text_secondary"], font=FONTS["small"])
        self.lbl_status.pack(anchor="w", padx=20, pady=(0,4))

        self._load_tree()

    def _load_tree(self):
        q   = self.var_search.get()
        cat = self.var_cat.get()
        rows = self.db.search_products(q, cat)
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            val = r["price"] * r["quantity"]
            tag = "low" if r["quantity"] <= LOW_STOCK_THRESHOLD else "ok"
            self.tree.insert("", "end", iid=r["id"], tags=(tag,), values=(
                r["id"],
                r["name"],
                r["category"],
                f"PKR {r['price']:,.0f}",
                r["quantity"],
                f"PKR {val:,.0f}",
                r["barcode"] or "—",
                r["supplier_name"] or "—",
            ))
        self.lbl_status.config(text=f"  {len(rows)} products  |  🔴 Low stock items in red")

    def _selected_pid(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a product first.")
            return None
        return sel[0]

    def _add_product(self):
        ProductDialog(self, self.db, on_save=self.refresh)

    def _edit_product(self):
        pid = self._selected_pid()
        if not pid:
            return
        row = self.db.get_product(pid)
        if row:
            ProductDialog(self, self.db, product_row=row, on_save=self.refresh)

    def _sell_product(self):
        pid = self._selected_pid()
        if not pid:
            return
        row = self.db.get_product(pid)
        if row:
            SaleDialog(self, self.db, product_row=row, on_save=self.refresh)

    def _adjust_stock(self):
        pid = self._selected_pid()
        if not pid:
            return
        row = self.db.get_product(pid)
        if row:
            StockAdjustDialog(self, self.db, product_row=row, on_save=self.refresh)

    def _delete_product(self):
        pid = self._selected_pid()
        if not pid:
            return
        row = self.db.get_product(pid)
        if row and messagebox.askyesno(
            "Confirm Delete",
            f"Permanently delete '{row['name']}'?\nThis cannot be undone."
        ):
            self.db.delete_product(pid)
            self.refresh()

    def _sort_by(self, col):
        rows = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        try:
            rows.sort(key=lambda t: float(t[0].replace("PKR","").replace(",","").strip()))
        except ValueError:
            rows.sort(key=lambda t: t[0].lower())
        for i, (_, k) in enumerate(rows):
            self.tree.move(k, "", i)

    def refresh(self):
        self.cb_cat.config(values=self.db.get_categories())
        self._load_tree()


# ══════════════════════════════════════════════════════════════════
#  PAGE: REPORTS
# ══════════════════════════════════════════════════════════════════

class ReportsPage(tk.Frame):

    def __init__(self, parent, db: Database):
        super().__init__(parent, bg=COLORS["bg_panel"])
        self.db = db
        self._build()

    def _build(self):
        section_title(self, "Reports & Analytics", "📊")

        nb = ttk.Notebook(self)
        style = ttk.Style()
        style.configure("TNotebook", background=COLORS["bg_panel"], borderwidth=0)
        style.configure("TNotebook.Tab",
                         background=COLORS["bg_input"], foreground=COLORS["text_secondary"],
                         font=FONTS["body_b"], padding=(12, 6))
        style.map("TNotebook.Tab",
                   background=[("selected", COLORS["accent"])],
                   foreground=[("selected", "white")])
        nb.pack(fill="both", expand=True, padx=16, pady=8)

        nb.add(self._build_inventory_report(), text="  Inventory Value  ")
        nb.add(self._build_top_sellers(),      text="  Best Sellers     ")
        nb.add(self._build_low_stock_report(), text="  Low Stock Alert  ")
        nb.add(self._build_sales_summary(),    text="  Sales Summary    ")
        nb.add(self._build_category_report(),  text="  Category Report  ")
        nb.add(self._build_stock_log(),        text="  Stock Log        ")

    def _styled_tree_frame(self, parent, cols, widths, anchors=None):
        f = tk.Frame(parent, bg=COLORS["bg_card"],
                      highlightthickness=1, highlightbackground=COLORS["border"])
        f.pack(fill="both", expand=True, padx=8, pady=8)
        tree = make_treeview(f, cols)
        if anchors is None:
            anchors = ["w"] * len(cols)
        for c, w, a in zip(cols, widths, anchors):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor=a)
        ysb = ttk.Scrollbar(f, orient="vertical", command=tree.yview)
        xsb = ttk.Scrollbar(f, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        tree.pack(fill="both", expand=True, padx=4, pady=4)
        return f, tree

    def _build_inventory_report(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])
        cols = ("Product ID", "Name", "Category", "Price", "Qty", "Total Value")
        wids = [90, 200, 110, 90, 70, 110]
        ancs = ["w","w","w","e","center","e"]
        _, tree = self._styled_tree_frame(page, cols, wids, ancs)
        total = 0.0
        for r in self.db.search_products():
            val = r["price"] * r["quantity"]
            total += val
            tree.insert("", "end", values=(
                r["id"], r["name"], r["category"],
                f"PKR {r['price']:,.2f}", r["quantity"],
                f"PKR {val:,.2f}"
            ))
        footer = tk.Frame(page, bg=COLORS["bg_card"],
                           highlightthickness=1, highlightbackground=COLORS["border"])
        footer.pack(fill="x", padx=8, pady=(0,8))
        tk.Label(footer,
                  text=f"  Total Inventory Value:   PKR {total:,.2f}",
                  bg=COLORS["bg_card"], fg=COLORS["accent_green"],
                  font=FONTS["heading"], anchor="e").pack(anchor="e", padx=20, pady=8)
        return page

    def _build_top_sellers(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])
        cols = ("Rank", "Product", "Units Sold", "Revenue")
        wids = [50, 240, 100, 130]
        ancs = ["center","w","center","e"]
        _, tree = self._styled_tree_frame(page, cols, wids, ancs)
        tree.tag_configure("gold",   foreground=COLORS["accent_yellow"])
        tree.tag_configure("silver", foreground=COLORS["text_secondary"])
        tree.tag_configure("bronze", foreground=COLORS["accent_orange"])
        medals = {1:"gold", 2:"silver", 3:"bronze"}
        for i, r in enumerate(self.db.get_top_selling(20), 1):
            tag = medals.get(i, "ok")
            tree.insert("", "end", tags=(tag,), values=(
                f"#{i}", r["name"],
                r["total_qty"],
                f"PKR {r['total_revenue']:,.2f}"
            ))
        return page

    def _build_low_stock_report(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])
        threshold = LOW_STOCK_THRESHOLD

        # threshold control
        ctrl = tk.Frame(page, bg=COLORS["bg_panel"])
        ctrl.pack(fill="x", padx=8, pady=(8,0))
        tk.Label(ctrl, text="Alert Threshold:", bg=COLORS["bg_panel"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(side="left")
        self.var_threshold = tk.IntVar(value=threshold)
        tk.Spinbox(ctrl, from_=1, to=100, textvariable=self.var_threshold,
                    width=6, bg=COLORS["bg_input"], fg=COLORS["text_primary"],
                    font=FONTS["body"], buttonbackground=COLORS["bg_input"],
                    relief="flat").pack(side="left", padx=4)
        def reload():
            tree.delete(*tree.get_children())
            lows = self.db.get_low_stock(self.var_threshold.get())
            for r in lows:
                tree.insert("", "end", values=(
                    r["id"], r["name"], r["category"],
                    r["quantity"],
                    r["supplier_name"] or "—"
                ))
        styled_button(ctrl, "Refresh", reload,
                       color=COLORS["accent"]).pack(side="left")

        cols = ("ID", "Name", "Category", "Stock", "Supplier")
        wids = [90, 200, 110, 70, 150]
        f, tree = self._styled_tree_frame(page, cols, wids)
        reload()
        return page

    def _build_sales_summary(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])

        ctrl = tk.Frame(page, bg=COLORS["bg_panel"])
        ctrl.pack(fill="x", padx=8, pady=(8,0))
        tk.Label(ctrl, text="Show last:", bg=COLORS["bg_panel"],
                 fg=COLORS["text_secondary"], font=FONTS["small"]).pack(side="left")
        self.var_days = tk.IntVar(value=30)
        for d in [7, 14, 30, 90]:
            tk.Radiobutton(ctrl, text=f"{d}d", variable=self.var_days, value=d,
                            bg=COLORS["bg_panel"], fg=COLORS["text_primary"],
                            selectcolor=COLORS["bg_input"],
                            activebackground=COLORS["bg_panel"],
                            font=FONTS["small"]).pack(side="left", padx=4)

        cols = ("Date", "Product", "Qty", "Unit Price", "Total", "Notes")
        wids = [140, 200, 60, 100, 110, 180]
        f, tree = self._styled_tree_frame(page, cols, wids)

        self.lbl_sales_total = tk.Label(page, text="", bg=COLORS["bg_card"],
                                         fg=COLORS["accent_green"], font=FONTS["subhead"])
        self.lbl_sales_total.pack(anchor="e", padx=20, pady=4)

        def reload(*_):
            tree.delete(*tree.get_children())
            total = 0.0
            for s in self.db.get_sales(self.var_days.get()):
                total += s["total"]
                tree.insert("", "end", values=(
                    s["sale_date"][:16], s["product_name"],
                    s["qty_sold"],
                    f"PKR {s['unit_price']:,.2f}",
                    f"PKR {s['total']:,.2f}",
                    s["notes"] or ""
                ))
            self.lbl_sales_total.config(
                text=f"  Total Revenue:  PKR {total:,.2f}  "
            )

        self.var_days.trace_add("write", reload)
        reload()
        return page

    def _build_category_report(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])
        cols = ("Category", "Products", "Total Qty", "Total Value")
        wids = [130, 90, 90, 130]
        ancs = ["w","center","center","e"]
        _, tree = self._styled_tree_frame(page, cols, wids, ancs)
        for r in self.db.category_breakdown():
            tree.insert("", "end", values=(
                r["category"], r["cnt"], r["total_qty"],
                f"PKR {r['total_val']:,.2f}"
            ))
        return page

    def _build_stock_log(self):
        page = tk.Frame(self, bg=COLORS["bg_panel"])
        cols = ("Date", "Product", "Type", "Change", "Before", "After", "Notes")
        wids = [140, 190, 80, 70, 70, 70, 180]
        f, tree = self._styled_tree_frame(page, cols, wids)
        tree.tag_configure("ADD",    foreground=COLORS["accent_green"])
        tree.tag_configure("REMOVE", foreground=COLORS["accent_red"])
        tree.tag_configure("ADJUST", foreground=COLORS["accent_yellow"])
        for r in self.db.stock_log_history(limit=200):
            tree.insert("", "end", tags=(r["change_type"],), values=(
                r["log_date"][:16], r["product_name"],
                r["change_type"],
                r["qty_change"],
                r["qty_before"], r["qty_after"],
                r["notes"] or ""
            ))
        return page

    def refresh(self):
        for w in self.winfo_children():
            w.destroy()
        self._build()


# ══════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ══════════════════════════════════════════════════════════════════

class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("StockPro — Inventory Management System")
        self.geometry("1280x800")
        self.minsize(1024, 680)
        self.configure(bg=COLORS["bg_dark"])

        # icon
        try:
            self.iconbitmap(default="")
        except Exception:
            pass

        self.db = Database()
        self._build_layout()
        self._navigate("dashboard")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── layout ────────────────────────────────────────────────────

    def _build_layout(self):
        # Top bar
        topbar = tk.Frame(self, bg=COLORS["bg_dark"], height=56)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)

        tk.Label(topbar, text="  📦 StockPro", bg=COLORS["bg_dark"],
                 fg=COLORS["accent"], font=FONTS["title"]).pack(side="left", padx=12)
        tk.Label(topbar, text="Inventory Management System",
                 bg=COLORS["bg_dark"], fg=COLORS["text_muted"],
                 font=FONTS["body"]).pack(side="left", padx=4)

        # Clock
        self.lbl_clock = tk.Label(topbar, text="", bg=COLORS["bg_dark"],
                                   fg=COLORS["text_secondary"], font=FONTS["mono"])
        self.lbl_clock.pack(side="right", padx=16)
        self._tick()

        # Low-stock indicator
        low_count = len(self.db.get_low_stock())
        if low_count:
            tk.Label(topbar, text=f"  ⚠ {low_count} low stock",
                     bg=COLORS["accent_red"], fg="white",
                     font=FONTS["small"]).pack(side="right", ipadx=8, ipady=4)

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        # Sidebar + content
        body = tk.Frame(self, bg=COLORS["bg_dark"])
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(body, bg=COLORS["bg_panel"], width=210)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Frame(body, bg=COLORS["border"], width=1).pack(side="left", fill="y")

        self.content = tk.Frame(body, bg=COLORS["bg_panel"])
        self.content.pack(side="left", fill="both", expand=True)

        self._build_sidebar()

    def _build_sidebar(self):
        tk.Frame(self.sidebar, bg=COLORS["bg_panel"], height=16).pack()

        nav_items = [
            ("dashboard",  "🏠", "Dashboard"),
            ("inventory",  "📦", "Inventory"),
            ("reports",    "📊", "Reports"),
            ("suppliers",  "🏢", "Suppliers"),
        ]
        self.nav_buttons = {}
        for key, icon, label in nav_items:
            btn = tk.Button(
                self.sidebar,
                text=f"   {icon}   {label}",
                command=lambda k=key: self._navigate(k),
                bg=COLORS["bg_panel"],
                fg=COLORS["text_secondary"],
                font=FONTS["body_b"],
                bd=0, relief="flat",
                anchor="w", cursor="hand2",
                padx=8, pady=12,
                activebackground=COLORS["hover"],
                activeforeground=COLORS["text_primary"],
            )
            btn.pack(fill="x", padx=8, pady=2)
            btn.bind("<Enter>", lambda e, b=btn: b.config(
                bg=COLORS["hover"], fg=COLORS["text_primary"]))
            btn.bind("<Leave>", lambda e, b=btn, k=key: b.config(
                bg=COLORS["selected"] if self._current == k else COLORS["bg_panel"],
                fg=COLORS["text_primary"] if self._current == k else COLORS["text_secondary"]
            ))
            self.nav_buttons[key] = btn

        self._current = ""

        # Divider
        tk.Frame(self.sidebar, bg=COLORS["border"], height=1).pack(fill="x", padx=12, pady=8)

        # Quick actions
        tk.Label(self.sidebar, text="  QUICK ACTIONS",
                 bg=COLORS["bg_panel"], fg=COLORS["text_muted"],
                 font=FONTS["small"]).pack(anchor="w", padx=12)

        quick = [
            ("  ➕  Add Product", lambda: ProductDialog(self, self.db, on_save=self._refresh_all),
             COLORS["accent"]),
            ("  🛒  Quick Sale",  self._quick_sale, COLORS["accent_green"]),
            ("  🏢  Suppliers",   lambda: SupplierDialog(self, self.db), COLORS["accent_purple"]),
        ]
        for lbl, cmd, col in quick:
            tk.Button(
                self.sidebar, text=lbl, command=cmd,
                bg=COLORS["bg_input"], fg=col,
                font=FONTS["small"], bd=0, relief="flat",
                anchor="w", cursor="hand2", padx=8, pady=8,
                activebackground=COLORS["hover"],
                activeforeground=col
            ).pack(fill="x", padx=8, pady=2)

        # Footer
        tk.Label(self.sidebar, text=f"\n  v1.0  •  SQLite", bg=COLORS["bg_panel"],
                 fg=COLORS["text_muted"], font=FONTS["small"]).pack(
            side="bottom", anchor="w", padx=8, pady=8
        )

    # ── navigation ────────────────────────────────────────────────

    def _navigate(self, key: str):
        # Update sidebar highlight
        if hasattr(self, "_current"):
            if self._current in self.nav_buttons:
                self.nav_buttons[self._current].config(
                    bg=COLORS["bg_panel"], fg=COLORS["text_secondary"]
                )
        self._current = key
        self.nav_buttons[key].config(
            bg=COLORS["selected"], fg=COLORS["text_primary"]
        )

        # Clear content
        for w in self.content.winfo_children():
            w.destroy()

        if key == "dashboard":
            self._page_dashboard = DashboardPage(self.content, self.db)
            self._page_dashboard.pack(fill="both", expand=True)
        elif key == "inventory":
            self._page_inventory = InventoryPage(self.content, self.db)
            self._page_inventory.pack(fill="both", expand=True)
        elif key == "reports":
            self._page_reports = ReportsPage(self.content, self.db)
            self._page_reports.pack(fill="both", expand=True)
        elif key == "suppliers":
            SupplierDialog(self, self.db)

    def _refresh_all(self):
        self._navigate(self._current)

    def _quick_sale(self):
        """Quick sale: search product then open sale dialog."""
        q = simpledialog.askstring("Quick Sale", "Enter product name or ID:",
                                    parent=self)
        if not q:
            return
        rows = self.db.search_products(q)
        if not rows:
            messagebox.showinfo("Not Found", f"No product matching '{q}'")
            return
        row = rows[0]
        SaleDialog(self, self.db, product_row=row, on_save=self._refresh_all)

    # ── clock ─────────────────────────────────────────────────────

    def _tick(self):
        now = datetime.datetime.now().strftime("%a %d %b %Y  |  %H:%M:%S")
        self.lbl_clock.config(text=now)
        self.after(1000, self._tick)

    # ── close ─────────────────────────────────────────────────────

    def _on_close(self):
        try:
            self.db.conn.close()
        except Exception:
            pass
        self.destroy()


# ══════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = App()
    app.mainloop()
