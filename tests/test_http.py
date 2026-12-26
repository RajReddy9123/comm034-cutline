import io
from itertools import combinations
from unittest import TestCase
from ledger import Memory
from server import site, SELECT, LIMIT


class HttpDesk(TestCase):
    def setUp(self):
        self.http=site(Memory()).test_client()

    def send(self,checks,data=b"Riders race.",name="news.txt"):
        return self.http.post("/api/proof",data={"caption":(io.BytesIO(data),name),
                                                "check":list(checks)})

    def test_every_subset(self):
        for count in (1,2,3):
            for fields in combinations(SELECT,count):
                self.assertEqual(set(self.send(fields).json["results"]),set(fields))

    def test_boundaries(self):
        self.assertEqual(self.send([]).status_code,400)
        self.assertEqual(self.send(["invalid"]).status_code,400)
        self.assertEqual(self.send(SELECT,b"a"*(LIMIT+1)).status_code,413)
        self.assertEqual(self.send(SELECT,b"\xff").status_code,422)
        self.assertEqual(self.send(SELECT,name="news.csv").status_code,400)
        self.assertEqual(self.send(SELECT,name="../../press.txt").json["name"],"press.txt")

    def test_issue(self):
        self.send(SELECT)
        self.assertEqual(self.http.post("/api/edition",data="issue").status_code,400)
        for expected in (1,0):
            self.assertEqual(self.http.post("/api/edition",json={"issue":True}).json['added'],expected)
        self.assertEqual(self.http.get("/api/edition").json["totals"]["drafts"],1)

    def test_bindings_and_storage(self):
        from function_app import app
        from azure_store import Newsroom
        self.assertEqual({f.get_function_name() for f in app.get_functions()},
                         {"desk_http","issue_timer"})
        Newsroom("examplepress","test")
