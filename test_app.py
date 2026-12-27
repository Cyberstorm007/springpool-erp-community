# Cyberstorm007 | github.com/Cyberstorm007
import json
import unittest
import sqlite3
import erp


class Office(unittest.TestCase):
    def setUp(self):
        self.db = erp.connect(":memory:")
        with open("example.json") as f:
            self.events = json.load(f)
        for e in self.events[:3]:
            erp.apply(self.db, e)

    def test_balance(self):
        for e in self.events[3:]:
            erp.apply(self.db, e)
        self.assertEqual(erp.invoice(self.db, "INV-1")["due_paise"], 27500)
        self.assertEqual(erp.report(self.db)["items"][0]["qty"], 7)

    def test_atomic(self):
        self.events[3]["lines"].append({"sku":"missing", "qty":1, "unit_paise":1})
        with self.assertRaises(ValueError):
            erp.apply(self.db, self.events[3])
        self.assertEqual(erp.report(self.db)["items"][0]["qty"], 10)
        self.assertFalse(erp.report(self.db)["invoices"])

    def test_duplicate(self):
        erp.apply(self.db, self.events[3])
        with self.assertRaises(sqlite3.IntegrityError):
            erp.apply(self.db, self.events[3])
        self.assertEqual(erp.report(self.db)["items"][0]["qty"], 7)

    def test_payment(self):
        erp.apply(self.db, self.events[3])
        with self.assertRaises(ValueError):
            erp.apply(self.db, dict(self.events[4], paise=37501))

    def test_invalid_quantities(self):
        for qty in (True, -1, 0, 1.3):
            with self.assertRaises(ValueError):
                erp.apply(self.db, dict(self.events[2], qty=qty))

    def test_shifts(self):
        with self.assertRaises(ValueError):
            erp.apply(self.db, self.events[6])
        erp.apply(self.db, self.events[5])
        with self.assertRaises(ValueError):
            erp.apply(self.db, self.events[5])

    def test_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            erp.apply(self.db, dict(self.events[3], customer="unknown"))


class AdditionalCoverage(unittest.TestCase):
    def test_repeat(self):
        db = erp.connect(":memory:")
        e = dict(op="receive", request_id="a", sku="box", qty=2)
        erp.apply(db, e)
        self.assertFalse(erp.apply(db, e))
        self.assertEqual(erp.report(db)["items"][0]["qty"], 2)
        with self.assertRaises(ValueError):
            erp.apply(db, dict(e, qty=4))

    def test_failed_retry(self):
        db = erp.connect(":memory:")
        e = dict(op="receive", request_id="b", sku="box", qty=0)
        with self.assertRaises(ValueError):
            erp.apply(db, e)
        erp.apply(db, dict(e, qty=4))
        self.assertEqual(erp.report(db)["items"][0]["qty"], 4)
