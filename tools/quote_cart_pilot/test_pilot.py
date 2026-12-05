import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

from pilot import Inquiries, make_quote, make_server


class QuoteTests(unittest.TestCase):
    def test_package_extras_and_custom_quote(self):
        quote = make_quote(["restaurant", "entry", "care", "ordering"])
        self.assertEqual((quote["one_time"], quote["monthly"]), (102000, 4900))
        self.assertTrue(quote["custom_quote"])
        self.assertIsNone(quote["items"][-1]["one_time"])

    def test_standalone(self):
        self.assertEqual(make_quote(["menu", "entry"])["one_time"], 37000)

    def test_invalid_selection(self):
        for items in ([], ["bogus"], ["menu", "menu"], ["restaurant", "menu"],
                      ["restaurant", "website"], ["entry"], ["care"]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                make_quote(items)

    def test_receipt_and_staff_review_read_saved_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "offline.sqlite"
            with make_server(Inquiries(file), 0) as server:
                worker = threading.Thread(target=server.serve_forever)
                worker.start()
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
                try:
                    inquiry_id = str(uuid4())
                    form = urlencode({"inquiry": inquiry_id, "item": ["restaurant", "ordering"], "one_time": "1"}, doseq=True)
                    connection.request("POST", "/", form)
                    response = connection.getresponse()
                    self.assertEqual(response.status, 303)
                    location = response.getheader("Location")
                    response.read()
                    connection.request("GET", location.replace("/receipt", "/review"))
                    response = connection.getresponse()
                    self.assertEqual(response.status, 200)
                    body = response.read().decode()
                    self.assertIn("Simulated staff review", body)
                    self.assertIn("$900.00", body)
                    self.assertIn("excluded from these totals", body)
                    reopened = Inquiries(file)
                    reopened.save(inquiry_id, ["website"])
                    self.assertEqual(reopened.get(inquiry_id)["one_time"], 90000)
                finally:
                    connection.close()
                    server.shutdown()
                    worker.join()


if __name__ == "__main__":
    unittest.main()
