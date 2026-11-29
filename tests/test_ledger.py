import copy, pathlib, tempfile, unittest
import ledger

def record(ident, category="experience", previous=None):
    return dict(id=ident,time="2026-11-29T00:00Z",category=category,subject="fixture",
                source="synthetic test",text="test content",supersedes=previous)

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a=pathlib.Path(self.temp.name)/"a.jsonl"
        self.b=pathlib.Path(self.temp.name)/"b.jsonl"

    def test_ancestry_and_revision(self):
        receipt=ledger.append(self.a,record("first","ancestral"))
        ledger.append(self.a,record("second","correction","first"),receipt["head"])
        rows=ledger.read(self.a)
        self.assertEqual([r["id"] for r in ledger.effective(rows)],["second"])
        self.assertEqual(rows[0]["category"],"ancestral")
        self.assertEqual(ledger.verify_receipt(rows,receipt)["count"],2)

    def test_bad_writes_do_not_modify(self):
        ledger.append(self.a,record("first"))
        before=self.a.read_bytes()
        for event, head in [(record("first"),None),(record("bad","correction","nope"),None),
                            (record("second"),ledger.ZERO),(record("alien","untyped"),None)]:
            with self.assertRaises(ValueError):
                ledger.append(self.a,event,head)
            self.assertEqual(self.a.read_bytes(),before)

    def test_digest_and_independent_receipt(self):
        receipt=ledger.append(self.a,record("first"))
        rows=ledger.read(self.a)
        edited=copy.deepcopy(rows)
        edited[0]["text"]="altered"
        with self.assertRaises(ValueError):
            ledger.check(edited)
        ledger.append(self.b,dict(record("first"),text="rewrite with valid local hashes"))
        with self.assertRaises(ValueError):
            ledger.verify_receipt(ledger.read(self.b),receipt)

    def test_divergence_and_recovery(self):
        receipt=ledger.append(self.a,record("first"))
        ledger.atomic_write(self.b,ledger.read(self.a))
        self.assertEqual(ledger.compare(ledger.read(self.a),ledger.read(self.b)),("equal",None))
        ledger.append(self.a,record("local"))
        self.assertEqual(ledger.compare(ledger.read(self.a),ledger.read(self.b)),("left_ahead",2))
        ledger.append(self.b,record("archive"))
        self.assertEqual(ledger.compare(ledger.read(self.a),ledger.read(self.b)),("diverged",2))
        c=self.a.with_name("restored")
        ledger.verify_receipt(ledger.read(self.a),receipt)
        ledger.atomic_write(c,ledger.read(self.a))
        self.assertEqual(c.read_bytes(),self.a.read_bytes())
        c.write_bytes(c.read_bytes()[:-8])
        with self.assertRaises(ValueError):
            ledger.read(c)

if __name__=="__main__":
    unittest.main()

class HeldReceiptTests(unittest.TestCase):
    def test_required_prefix_even_when_remote_advanced(self):
        with tempfile.TemporaryDirectory() as temp:
            a=pathlib.Path(temp)/"approved"
            b=pathlib.Path(temp)/"rewritten"
            first=ledger.append(a,record("original"))
            ledger.append(a,record("appended"))
            self.assertEqual(ledger.verify_receipt(ledger.read(a),first)["count"],2)
            ledger.append(b,record("new-original"))
            ledger.append(b,record("new-appended"))
            ledger.append(b,record("newer-still"))
            with self.assertRaises(ValueError):
                ledger.verify_receipt(ledger.read(b),first)
