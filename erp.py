# Cyberstorm007 | github.com/Cyberstorm007
"""Single-operator inventory, customer, invoice and attendance register."""
import argparse
import json
import sqlite3
from datetime import datetime, timezone


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS event_keys(
      request_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS customers(
      id TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS notes(
      customer TEXT REFERENCES customers, created TEXT, note TEXT);
    CREATE TABLE IF NOT EXISTS items(
      sku TEXT PRIMARY KEY, qty INTEGER CHECK(qty>=0 AND typeof(qty)='integer'));
    CREATE TABLE IF NOT EXISTS invoices(
      ref TEXT PRIMARY KEY, customer TEXT REFERENCES customers, issued TEXT,
      total INTEGER NOT NULL, paid INTEGER DEFAULT 0, CHECK(paid BETWEEN 0 AND total));
    CREATE TABLE IF NOT EXISTS lines(
      ref TEXT REFERENCES invoices, sku TEXT REFERENCES items, qty INTEGER,
      unit_paise INTEGER, PRIMARY KEY(ref,sku));
    CREATE TABLE IF NOT EXISTS shifts(
      worker TEXT, start TEXT, end TEXT, work TEXT, PRIMARY KEY(worker,start));
    CREATE UNIQUE INDEX IF NOT EXISTS active ON shifts(worker) WHERE end IS NULL;
    """)
    return db


def label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected nonempty text")
    return value.strip()


def amount(value):
    if type(value) is not int or not 0 < value <= 10**12:
        raise ValueError("use a positive integer up to one trillion")
    return value


def timestamp(raw):
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        raise ValueError("include timezone")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def apply(db, event):
    op = event["op"]
    def field(key):
        return label(event[key])
    with db:
        db.execute("BEGIN IMMEDIATE")
        if "request_id" in event:
            key = label(event["request_id"])
            payload = json.dumps(event, sort_keys=True, allow_nan=False)
            existing = db.execute("SELECT payload FROM event_keys WHERE request_id=?", (key,)).fetchone()
            if existing:
                if existing[0] != payload:
                    raise ValueError("request ID already used for different data")
                return False
            db.execute("INSERT INTO event_keys VALUES(?,?)", (key, payload))
        if op == "customer":
            db.execute("INSERT INTO customers VALUES(?,?)", (field("id"), field("name")))
        elif op == "note":
            db.execute("INSERT INTO notes VALUES(?,?,?)",
                       (field("customer"), timestamp(field("time")), field("note")))
        elif op == "receive":
            db.execute("""INSERT INTO items VALUES(?,?) ON CONFLICT(sku)
                          DO UPDATE SET qty=qty+excluded.qty""", (field("sku"), amount(event["qty"])))
        elif op == "invoice":
            ref = field("ref")
            lines = event["lines"]
            if not isinstance(lines, list) or not lines:
                raise ValueError("provide invoice lines")
            total = sum(amount(line["qty"]) * amount(line["unit_paise"]) for line in lines)
            db.execute("INSERT INTO invoices(ref,customer,issued,total) VALUES(?,?,?,?)",
                       (ref, field("customer"), timestamp(field("time")), amount(total)))
            for line in lines:
                sku, qty = label(line["sku"]), line["qty"]
                if not db.execute("UPDATE items SET qty=qty-? WHERE sku=? AND qty>=?",
                                  (qty, sku, qty)).rowcount:
                    raise ValueError("insufficient stock")
                db.execute("INSERT INTO lines VALUES(?,?,?,?)", (ref, sku, qty, line["unit_paise"]))
        elif op == "payment":
            paid = amount(event["paise"])
            if not db.execute("UPDATE invoices SET paid=paid+? WHERE ref=? AND total-paid>=?",
                              (paid, field("ref"), paid)).rowcount:
                raise ValueError("unknown invoice or excessive payment")
        elif op in ("in", "out"):
            worker, t = field("worker"), timestamp(field("time"))
            if op == "in":
                if db.execute("SELECT 1 FROM shifts WHERE worker=? AND (end IS NULL OR end>?)",
                              (worker, t)).fetchone():
                    raise ValueError("enter shifts chronologically without overlaps")
                db.execute("INSERT INTO shifts(worker,start) VALUES(?,?)", (worker, t))
            elif not db.execute("UPDATE shifts SET end=?,work=? WHERE worker=? AND end IS NULL AND start<?",
                                (t, field("work"), worker, t)).rowcount:
                raise ValueError("no earlier open shift")
        else:
            raise ValueError("unknown operation")


def report(db):
    result = {}
    for table in ("customers", "notes", "items", "invoices", "lines", "shifts"):
        result[table] = [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY rowid")]
    result["due_paise"] = sum(i["total"] - i["paid"] for i in result["invoices"])
    return result


def invoice(db, ref):
    row = db.execute("""SELECT invoices.*,customers.name FROM invoices JOIN customers
                        ON customer=customers.id WHERE ref=?""", (ref,)).fetchone()
    if row is None:
        raise ValueError("unknown invoice")
    lines = [dict(r) for r in db.execute("SELECT * FROM lines WHERE ref=?", (ref,))]
    return dict(row, lines=lines, due_paise=row["total"]-row["paid"], currency="INR")


if __name__ == "__main__":
    import sys
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", default="office.db")
    sub = cli.add_subparsers(dest="cmd", required=True)
    for name in ("demo", "record", "report"):
        sub.add_parser(name)
    sub.add_parser("invoice").add_argument("ref")
    args = cli.parse_args()
    try:
        db = connect(":memory:" if args.cmd == "demo" else args.db)
        if args.cmd == "demo":
            with open("example.json") as f:
                for item in json.load(f):
                    apply(db, item)
        if args.cmd == "record":
            saved = apply(db, json.load(sys.stdin))
            output = {"recorded": saved is not False}
        elif args.cmd == "invoice":
            output = invoice(db, args.ref)
        else:
            output = report(db)
        print(json.dumps(output, indent=2))
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        cli.error(str(exc))
