#!/usr/bin/env python3


import sqlite3
from datetime import date, datetime
from pathlib import Path
import csv
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

DB_FILE = Path("expenses.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,        -- ISO date YYYY-MM-DD
    amount REAL NOT NULL,      -- positive for income, negative for expense
    type TEXT NOT NULL,        -- 'income' or 'expense'
    category TEXT,
    tags TEXT,
    notes TEXT,
    created_at TEXT NOT NULL
);
"""

def get_conn():
    conn = sqlite3.connect(str(DB_FILE))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)

def add_transaction(tx_date: str, amount: float, tx_type: str,
                    category: str = None, tags: str = None, notes: str = None):
    created = datetime.utcnow().isoformat()
    # ensure sign semantics: income positive, expense negative
    if tx_type == "expense" and amount > 0:
        amount = -abs(amount)
    if tx_type == "income" and amount < 0:
        amount = abs(amount)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category, tags, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (tx_date, amount, tx_type, category, tags, notes, created)
        )

def update_transaction(tx_id: int, tx_date: str, amount: float, tx_type: str,
                       category: str, tags: str, notes: str):
    if tx_type == "expense" and amount > 0:
        amount = -abs(amount)
    if tx_type == "income" and amount < 0:
        amount = abs(amount)
    with get_conn() as conn:
        conn.execute(
            "UPDATE transactions SET date=?, amount=?, type=?, category=?, tags=?, notes=? WHERE id=?",
            (tx_date, amount, tx_type, category, tags, notes, tx_id)
        )

def delete_transaction(tx_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM transactions WHERE id=?", (tx_id,))

def query_transactions(limit=500, start_date=None, end_date=None, category=None):
    q = "SELECT * FROM transactions WHERE 1=1"
    params = []
    if start_date:
        q += " AND date >= ?"
        params.append(start_date)
    if end_date:
        q += " AND date <= ?"
        params.append(end_date)
    if category:
        q += " AND category = ?"
        params.append(category)
    q += " ORDER BY date DESC, id DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        cur = conn.execute(q, params)
        return cur.fetchall()

def summary_by_month(year: int, month: int):
    start = date(year, month, 1).isoformat()
    if month == 12:
        end = date(year + 1, 1, 1).isoformat()
    else:
        end = date(year, month + 1, 1).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            "SELECT SUM(CASE WHEN type='income' THEN amount ELSE 0 END) as income, "
            "SUM(CASE WHEN type='expense' THEN -amount ELSE 0 END) as expense "
            "FROM transactions WHERE date >= ? AND date < ?",
            (start, end)
        )
        row = cur.fetchone()
        income = row["income"] or 0.0
        expense = row["expense"] or 0.0
        net = income - expense
        return {"income": income, "expense": expense, "net": net}

def export_csv(path: Path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "date", "amount", "type", "category", "tags", "notes", "created_at"])
        for r in rows:
            writer.writerow([r["id"], r["date"], r["amount"], r["type"], r["category"], r["tags"], r["notes"], r["created_at"]])
    return str(path)



class ExpenseApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Expenses & Savings Tracker")
        self.geometry("920x560")
        self.create_widgets()
        init_db()
        self.refresh_list()

    def create_widgets(self):
        # Top frame - form
        frm = ttk.Frame(self, padding=8)
        frm.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(frm, text="Date (YYYY-MM-DD)").grid(row=0, column=0)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(frm, textvariable=self.date_var, width=12).grid(row=1, column=0, padx=4)

        ttk.Label(frm, text="Amount").grid(row=0, column=1)
        self.amount_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.amount_var, width=12).grid(row=1, column=1, padx=4)

        ttk.Label(frm, text="Type").grid(row=0, column=2)
        self.type_var = tk.StringVar(value="expense")
        ttk.Combobox(frm, values=["expense", "income"], textvariable=self.type_var, width=9, state="readonly").grid(row=1, column=2, padx=4)

        ttk.Label(frm, text="Category").grid(row=0, column=3)
        self.cat_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.cat_var, width=15).grid(row=1, column=3, padx=4)

        ttk.Label(frm, text="Tags (comma)").grid(row=0, column=4)
        self.tags_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.tags_var, width=20).grid(row=1, column=4, padx=4)

        ttk.Label(frm, text="Notes").grid(row=0, column=5)
        self.notes_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.notes_var, width=25).grid(row=1, column=5, padx=4)

        ttk.Button(frm, text="Add", command=self.on_add).grid(row=1, column=6, padx=6)
        ttk.Button(frm, text="Update Selected", command=self.on_update).grid(row=1, column=7, padx=6)
        ttk.Button(frm, text="Delete Selected", command=self.on_delete).grid(row=1, column=8, padx=6)

        mid = ttk.Frame(self, padding=6)
        mid.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(mid, text="From").pack(side=tk.LEFT)
        self.filter_from = tk.StringVar()
        ttk.Entry(mid, textvariable=self.filter_from, width=12).pack(side=tk.LEFT, padx=4)

        ttk.Label(mid, text="To").pack(side=tk.LEFT)
        self.filter_to = tk.StringVar()
        ttk.Entry(mid, textvariable=self.filter_to, width=12).pack(side=tk.LEFT, padx=4)

        ttk.Label(mid, text="Category").pack(side=tk.LEFT)
        self.filter_cat = tk.StringVar()
        ttk.Entry(mid, textvariable=self.filter_cat, width=15).pack(side=tk.LEFT, padx=4)

        ttk.Button(mid, text="Apply Filters", command=self.on_filter).pack(side=tk.LEFT, padx=6)
        ttk.Button(mid, text="Clear Filters", command=self.on_clear_filters).pack(side=tk.LEFT, padx=4)
        ttk.Button(mid, text="Export CSV", command=self.on_export).pack(side=tk.LEFT, padx=6)
        ttk.Button(mid, text="Monthly Summary", command=self.on_monthly_summary).pack(side=tk.LEFT, padx=6)
        ttk.Button(mid, text="Show Chart", command=self.on_show_chart).pack(side=tk.LEFT, padx=6)


        bottom = ttk.Frame(self, padding=6)
        bottom.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        cols = ("id", "date", "amount", "type", "category", "tags", "notes")
        self.tree = ttk.Treeview(bottom, columns=cols, show="headings")
        for c in cols:
            self.tree.heading(c, text=c.capitalize())
            if c == "notes":
                self.tree.column(c, width=260)
            elif c == "category":
                self.tree.column(c, width=100)
            else:
                self.tree.column(c, width=80)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        vsb = ttk.Scrollbar(bottom, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

    def on_add(self):
        try:
            tx_date = self.date_var.get().strip() or date.today().isoformat()
      
            datetime.strptime(tx_date, "%Y-%m-%d")
            amt = float(self.amount_var.get().strip())
            kind = self.type_var.get()
            cat = self.cat_var.get().strip() or None
            tags = self.tags_var.get().strip() or None
            notes = self.notes_var.get().strip() or None
            add_transaction(tx_date, amt, kind, cat, tags, notes)
            messagebox.showinfo("Saved", "Transaction saved.")
            self.clear_form()
            self.refresh_list()
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid input: {e}")

    def on_update(self):
        sel = self.get_selected_id()
        if not sel:
            messagebox.showwarning("No selection", "Select a transaction to update.")
            return
        try:
            tx_date = self.date_var.get().strip() or date.today().isoformat()
            datetime.strptime(tx_date, "%Y-%m-%d")
            amt = float(self.amount_var.get().strip())
            kind = self.type_var.get()
            cat = self.cat_var.get().strip() or None
            tags = self.tags_var.get().strip() or None
            notes = self.notes_var.get().strip() or None
            update_transaction(sel, tx_date, amt, kind, cat, tags, notes)
            messagebox.showinfo("Updated", "Transaction updated.")
            self.clear_form()
            self.refresh_list()
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid input: {e}")

    def on_delete(self):
        sel = self.get_selected_id()
        if not sel:
            messagebox.showwarning("No selection", "Select a transaction to delete.")
            return
        if messagebox.askyesno("Confirm", "Delete selected transaction?"):
            delete_transaction(sel)
            self.refresh_list()

    def on_filter(self):
        self.refresh_list()

    def on_clear_filters(self):
        self.filter_from.set("")
        self.filter_to.set("")
        self.filter_cat.set("")
        self.refresh_list()

    def on_export(self):
        rows = self.get_current_rows()
        if not rows:
            messagebox.showinfo("No data", "No transactions to export.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files","*.csv")], title="Export CSV")
        if p:
            export_csv(Path(p), rows)
            messagebox.showinfo("Exported", f"Exported {len(rows)} rows to {p}")

    def on_monthly_summary(self):
        # ask year & month
        y = simpledialog.askinteger("Year", "Enter year (e.g., 2025):", minvalue=1900, maxvalue=3000)
        if y is None:
            return
        m = simpledialog.askinteger("Month", "Enter month (1-12):", minvalue=1, maxvalue=12)
        if m is None:
            return
        s = summary_by_month(y, m)
        messagebox.showinfo("Monthly Summary", f"Income: {s['income']:.2f}\nExpense: {s['expense']:.2f}\nNet: {s['net']:.2f}")

    def on_show_chart(self):
        # optional: plot monthly income vs expense for last 12 months
        try:
            import matplotlib.pyplot as plt
        except Exception:
            messagebox.showwarning("Matplotlib missing", "Install matplotlib (`pip install matplotlib`) to see charts.")
            return

        # compute last 12 months
        today = date.today()
        months = []
        incs = []
        exps = []
        y = today.year
        m = today.month
        for i in range(12):
            yy = y - ((12 - m + i) // 12)
            mm = ((m - 1 + i) % 12) + 1
            months.append(f"{yy}-{mm:02d}")
            s = summary_by_month(yy, mm)
            incs.append(s["income"])
            exps.append(s["expense"])
        plt.figure(figsize=(10,4))
        ind = range(len(months))
        plt.bar(ind, incs, label="Income")
        plt.bar(ind, exps, bottom=incs, label="Expense")
        plt.xticks(ind, months, rotation=45)
        plt.legend()
        plt.tight_layout()
        plt.show()

    def get_current_rows(self):
        start = self.filter_from.get().strip() or None
        end = self.filter_to.get().strip() or None
        category = self.filter_cat.get().strip() or None
        rows = query_transactions(limit=10000, start_date=start, end_date=end, category=category)
        return rows

    def refresh_list(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        rows = self.get_current_rows()
        for r in rows:
            self.tree.insert("", "end", values=(r["id"], r["date"], f"{r['amount']:.2f}", r["type"], r["category"] or "", r["tags"] or "", r["notes"] or ""))

    def on_select(self, _):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
       
        self.date_var.set(vals[1])
     
        amt = float(vals[2])
     
        self.amount_var.set(str(abs(amt)))
        self.type_var.set(vals[3])
        self.cat_var.set(vals[4])
        self.tags_var.set(vals[5])
        self.notes_var.set(vals[6])

    def get_selected_id(self):
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return int(vals[0])

    def clear_form(self):
        self.date_var.set(date.today().isoformat())
        self.amount_var.set("")
        self.type_var.set("expense")
        self.cat_var.set("")
        self.tags_var.set("")
        self.notes_var.set("")

if __name__ == "__main__":
    init_db()
    app = ExpenseApp()
    app.mainloop()
