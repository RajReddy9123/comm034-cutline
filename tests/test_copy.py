from unittest import TestCase
from statistics import pstdev, median
from collections import Counter
from random import Random
from copydesk import (scan, length_stats, COMMON, frequent_words,
                      sentence_starts, sentence_lengths)


class CopyRules(TestCase):
    def test_equal_counts_unequal_space(self):
        from pathlib import Path
        a, b = [scan(Path(path).read_bytes()) for path in
                ("examples/01-Bend.txt", "examples/02-Bridge.txt")]
        self.assertEqual([a["count"], b["count"]], [13, 13])
        self.assertEqual([a["lines"],b["lines"]], [2,4])
        self.assertEqual(a["lengths"],b["lengths"])

    def test_wrappers(self):
        file = "examples/01-Bend.txt"
        self.assertEqual(len(COMMON),127)
        self.assertEqual(frequent_words(file)[0], ("fans",2))
        self.assertNotIn("the",dict(frequent_words(file)))
        self.assertEqual(sentence_starts(file), [("fans",2),("the",1)])
        self.assertEqual(sentence_lengths(file)["bins"],[(3,1),(4,1),(6,1)])

    def test_quantiles(self):
        rng=Random(34)
        for n in range(1,130):
            lengths=rng.choices(range(1,25),k=n)
            q=length_stats(Counter(lengths))
            self.assertEqual(q['median'],median(lengths))
            self.assertAlmostEqual(q['sd'],pstdev(lengths))

    def test_print_conventions(self):
        x=scan("\ufeffDr. Reyes’s red-blue bike... 1.5 km?! Élan".encode())
        self.assertEqual(x["phrases"],3)
        self.assertEqual(x["count"],7)
        self.assertIn("reyes's",x["words"])

    def test_unreadable(self):
        for raw in (b'',b'...\n',b'\x00x',b'\xff',b'z'*97):
            with self.assertRaises(ValueError):
                scan(raw)

    def test_rank_cutoffs(self):
        from copydesk import top
        data = scan(" ".join(f"z{i:02}!" for i in range(70,-1,-1)).encode())
        for key,n in [("words",50),("starts",30)]:
            order=top(data[key],n)
            self.assertEqual(len(order),n)
            self.assertEqual(order[-1][0],f"z{n-1:02}")
