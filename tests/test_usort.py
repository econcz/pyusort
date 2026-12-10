import unittest

import numpy as np
import pandas as pd

from usort import usort, usort_index, UsortError, HAS_ICU

NAN = np.nan


def col(df, name):
    return [None if pd.isna(v) else v for v in df[name].tolist()]


class TestNumbers(unittest.TestCase):
    def setUp(self):
        self.d = pd.DataFrame({"x": [-5, -10, 3, -0.5, NAN, 100, 1e20,
                                     -100.25, 2, 9e19],
                               "id": range(10)})

    def test_ascending(self):
        self.assertEqual(col(usort(self.d, "x"), "x"),
                         [-100.25, -10, -5, -0.5, 2, 3, 100, 9e19, 1e20,
                          None])

    def test_descending_missing_first(self):
        self.assertEqual(col(usort(self.d, "-x"), "x")[:3],
                         [None, 1e20, 9e19])

    def test_mfirst(self):
        self.assertEqual(col(usort(self.d, "x", mfirst=True), "x")[0], None)
        self.assertEqual(col(usort(self.d, "-x", mfirst=True), "x")[-1],
                         None)

    def test_stable(self):
        d = pd.DataFrame({"g": [i % 3 for i in range(300)],
                          "id": range(300)})
        s = usort(d, "g")
        for g in range(3):
            ids = s.loc[s.g == g, "id"].tolist()
            self.assertEqual(ids, sorted(ids))
        s = usort(d, "-g")
        self.assertEqual(s.g.tolist()[0], 2)
        ids = s.loc[s.g == 2, "id"].tolist()
        self.assertEqual(ids, sorted(ids))

    def test_several_keys(self):
        d = pd.DataFrame({"a": [1, 1, 2, 2], "b": [1, 2, 1, 2]})
        self.assertEqual(usort(d, "-a b").index.tolist(), [2, 3, 0, 1])
        self.assertEqual(usort(d, ["a", "-b"]).index.tolist(), [1, 0, 3, 2])


class TestStrings(unittest.TestCase):
    words = ["Zebra", "čaj", "Hrad", "Ångström", "Chata", "Cesta", ""]

    def test_root(self):
        d = pd.DataFrame({"s": self.words})
        self.assertEqual(usort(d, "s").s.tolist(),
                         ["Ångström", "čaj", "Cesta", "Chata", "Hrad",
                          "Zebra", ""])
        self.assertEqual(usort(d, "-s").s.tolist()[:2], ["", "Zebra"])

    @unittest.skipUnless(HAS_ICU, "PyICU not installed")
    def test_locale(self):
        d = pd.DataFrame({"s": self.words[:-1]})
        self.assertEqual(usort(d, "s", locale="cs_CZ").s.tolist(),
                         ["Ångström", "Cesta", "čaj", "Hrad", "Chata",
                          "Zebra"])

    def test_collate(self):
        d = pd.DataFrame({"s": ["b", "a", "C"]})
        self.assertEqual(usort(d, "s", collate=str).s.tolist(),
                         ["C", "a", "b"])


class TestWords(unittest.TestCase):
    make = ["VW Rabbit", "Audi 5000", "AMC Pacer", "VW Dasher",
            "Lincoln Mark", "Buick Opel", "Mercury Zephyr", None]

    def setUp(self):
        self.d = pd.DataFrame({"make": self.make})

    def test_first_pos(self):
        s = col(usort(self.d, "make", first="VW, pos"), "make")
        self.assertEqual(s[:2], ["VW Dasher", "VW Rabbit"])
        self.assertEqual(s[-1], None)

    def test_last_order(self):
        s = col(usort(self.d, "make", last=["Audi 5000", "AMC Pacer"]), "make")
        self.assertEqual(s[-3:], ["AMC Pacer", "Audi 5000", None])

    def test_regex_ignorecase(self):
        s = usort(self.d, "make", first="^(merc|linc), regex",
                  ignorecase=True).make.tolist()
        self.assertEqual(s[:2], ["Lincoln Mark", "Mercury Zephyr"])

    def test_descending_words(self):
        s = col(usort(self.d, "-make", first="VW, pos"), "make")
        self.assertEqual(s[0], None)
        self.assertEqual(s[-2:], ["VW Rabbit", "VW Dasher"])

    def test_numbers_and_labels(self):
        d = pd.DataFrame({"x": [1, 2, 3, NAN, 4]})
        self.assertEqual(col(usort(d, "x", first=[3], last=[1]), "x"),
                         [3, 2, 4, 1, None])
        c = pd.DataFrame({"r": pd.Categorical(["two", "one", "three",
                                               None, "one"],
                                              categories=["one", "two",
                                                          "three"])})
        s = usort(c, "r", first="three").r.astype(object).tolist()
        self.assertEqual(s[:3], ["three", "one", "one"])

    def test_bad_regex(self):
        with self.assertRaises(UsortError):
            usort(self.d, "make", first="(, regex")


class TestSubsetBy(unittest.TestCase):
    def test_subset(self):
        d = pd.DataFrame({"x": [5, 4, 3, 2, 1, 0]})
        s = usort(d, "x", subset=d.x.isin([5, 3, 1]))
        self.assertEqual(s.x.tolist(), [1, 4, 3, 2, 5, 0])
        s = usort(d, "x", subset=slice(0, 3))
        self.assertEqual(s.x.tolist(), [3, 4, 5, 2, 1, 0])

    def test_by(self):
        d = pd.DataFrame({"g": [2, 1, 2, 1], "x": [1, 2, 3, 4]})
        s = usort(d, "-x", by="g")
        self.assertEqual(list(zip(s.g, s.x)), [(1, 4), (1, 2), (2, 3),
                                               (2, 1)])
        self.assertEqual(usort(d, "g x", by="g").x.tolist(), [2, 4, 1, 3])


class TestErrors(unittest.TestCase):
    def setUp(self):
        self.d = pd.DataFrame({"x": [2, 1]})

    def test_errors(self):
        for kw in ({"mfirst": True, "mlast": True}, {"strength": 9},
                   {"first_mode": "fuzzy", "first": "a"}):
            with self.assertRaises(UsortError):
                usort(self.d, "x", **kw)
        for keys in ("- x", "nosuch", "+"):
            with self.assertRaises(UsortError):
                usort(self.d, keys)
        self.assertEqual(self.d.x.tolist(), [2, 1])

    def test_wildcards_and_empty(self):
        d = pd.DataFrame({"f1": [2, 1, 1], "f2": [0, 1, 0]})
        self.assertEqual(usort(d, "f*").index.tolist(), [2, 1, 0])
        self.assertEqual(len(usort(d.iloc[:0], "f1")), 0)
        self.assertEqual(usort_index(d.iloc[:1], "f1").tolist(), [0])


if __name__ == "__main__":
    unittest.main()
