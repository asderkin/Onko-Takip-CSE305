import base64
import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from app import App, ThreadingHTTPServer, ROOT, initialize, database, explain, windows_ocr_configuration, recognize

class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), App)
        self.server.db_path = ROOT / tmp.name / "test.sqlite3"
        initialize(self.server.db_path)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        for name in ("A","B"):
            self.call("",dict(name=name,age=31))
        self.image = (ROOT/"samples/sample-report.png").read_bytes()
        self.text = "Lezyon yok. Ölçüm 12,5 mm\nGöğüs ???\nXYZ"

    def call(self, path, data=None, method=None):
        req = Request(f"http://127.0.0.1:{self.server.server_port}/api/patients"+path,
                      json.dumps(data).encode() if data else None,
                      {"Content-Type":"application/json"},method=method)
        with urlopen(req,timeout=5) as res:
            return res.read() if path.endswith("/image") else json.load(res)

    def save(self, day):
        return self.call("/1/documents",dict(filename="demo.png",clinical_date=day,
            image=base64.b64encode(self.image).decode(),text=self.text))["id"]

    def test_US04_source(self):
        self.save("2026-12-20")
        doc = self.call("/1/documents/1")
        self.assertEqual(doc["raw_content"],self.text)
        lines = doc["explanation"]
        self.assertEqual(lines[0]["source"],"Lezyon yok. Ölçüm 12,5 mm")
        self.assertIn("Milimetre",str(lines[0]["notes"]))
        self.assertTrue(explain("Göğüs")[0]["review"])
        self.assertFalse(lines[0]["review"])
        self.assertTrue(lines[1]["review"] and lines[2]["review"])
        self.assertEqual(self.call("/1/documents/1/image"),self.image)

    def test_US05_order_and_links(self):
        for day in ("","2026-12-12","2026-11-10","2026-11-10"):
            self.save(day)
        initialize(self.server.db_path)
        rows = self.call("/1/documents")
        self.assertEqual([r["id"] for r in rows],[3,4,2,1])
        for row in rows:
            doc = self.call("/1/documents/"+str(row["id"]))
            self.assertEqual((doc["id"],doc["clinical_date"]),(row["id"],row["clinical_date"]))

    def test_US05_invalid(self):
        with self.assertRaises(HTTPError) as e:
            self.save("2026-02-30")
        e.exception.close()
        self.assertEqual(e.exception.code,400)
        self.assertEqual(self.call("/1/documents"),[])

    def test_ownership(self):
        self.save("2026-12-12")
        self.assertEqual(self.call("/2/documents"),[])
        for path in ("/2/documents/1","/2/documents/1/image"):
            with self.assertRaises(HTTPError) as e:
                self.call(path)
            e.exception.close()
            self.assertEqual(e.exception.code,404)

    def test_legacy_migration(self):
        self.save("")
        with database(self.server.db_path) as db:
            db.execute("ALTER TABLE medical_document DROP COLUMN clinical_date")
        initialize(self.server.db_path)
        doc = self.call("/1/documents/1")
        self.assertIsNone(doc["clinical_date"])
        self.assertEqual(doc["raw_content"],self.text)

    def test_profile(self):
        self.call("/1",dict(name="Demo",age=42),"PUT")
        self.assertEqual(self.call("")[0]["age"],42)

    def test_windows_ocr(self):
        cmd,lang = windows_ocr_configuration()
        if not cmd:
            self.skipTest("Windows OCR unavailable")
        for name in ("sample-report", "2026-11-10", "2026-12-12"):
            result = recognize((ROOT/"samples"/(name+".png")).read_bytes(),None,lang,cmd)
            self.assertTrue(result)
            print(lang, result)

if __name__ == "__main__":
    unittest.main(verbosity=2)


