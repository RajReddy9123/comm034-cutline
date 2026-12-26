from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch
from ledger import Memory, analyse
from press import publish, read


class PressRules(TestCase):
    def setUp(self):
        self.desk=Memory()
        analyse(self.desk,"one.txt",b"Wet. Wet roads today.")

    def test_warehouse_separation(self):
        self.assertEqual(read(self.desk)["totals"]["drafts"],0)
        self.assertEqual(publish(self.desk,"Manual"),1)
        analyse(self.desk,"copy.txt",b"Wet. Wet roads today.")
        analyse(self.desk,"two.txt",b"Wet hairpin.")
        self.assertEqual(publish(self.desk,"Timer"),1)
        self.assertEqual(publish(self.desk,"Timer"),0)
        with patch.object(self.desk,"ready",side_effect=AssertionError()):
            result=read(self.desk)
        self.assertEqual(result["totals"]["mean"],2.0)
        self.assertEqual(result["terms"][0]["hits"],3)
        self.assertEqual(result["terms"][0]["drafts"],2)
        self.assertEqual(result["runs"][0]["added"],0)

    def test_parallel_publishers(self):
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda k:publish(self.desk,k),["Manual","Timer"]))
        self.assertEqual(sorted(results),[0,1])
        self.assertEqual(len(read(self.desk)["runs"]),2)

    def test_conflicts_do_not_overwrite(self):
        publish(self.desk,"Manual")
        before=read(self.desk)
        with patch.object(self.desk,"put",return_value=False):
            with self.assertRaises(TimeoutError):
                publish(self.desk,"Timer")
        self.assertEqual(before,read(self.desk))

    def test_no_top_k_bias(self):
        for x in ("h","k","l","p"):
            raw=(" ".join(f"{x}{j} {x}{j}" for j in range(53))+" zigzag.").encode()
            analyse(self.desk,"race.txt",raw)
        publish(self.desk,"Manual")
        leader=next(r for r in read(self.desk)["terms"] if r["kind"]=="words")
        self.assertEqual((leader["token"],leader["hits"]),("zigzag",4))
    def test_portable_sql(self):
        with patch("press.analytical",side_effect=ImportError()):
            self.assertEqual(read(self.desk)["fallback"], "ImportError")
            self.assertEqual(publish(self.desk,"Manual"),1)
        self.assertEqual(read(self.desk)["engine"],"SQLite")
        self.assertEqual(read(self.desk)["totals"]["mean"],2)
        self.assertEqual(publish(self.desk,"Timer"),0)

    def test_no_replacement_on_failed_open(self):
        self.desk.put("warehouse",None,b"bad data")
        with self.assertRaises(Exception):
            publish(self.desk,"Timer")
        self.assertEqual(self.desk.fetch("warehouse")[1],b"bad data")
