"""Tests of the commands make, collect and report. All texts are constructed.

Run them in the main folder with: python -m unittest
"""
import contextlib
import csv
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from offline_annotator import agreement, files, labels, page
from offline_annotator.cli import main

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(os.path.dirname(HERE), "examples")

PROJECT = """
title = "Test"
passages = ["NAME", "PLACE"]

[[questions]]
code = "harmful"
choices = [1, 0]

[[questions]]
code = "emotion"
multiple = true
optional = true
choices = ["joy", "anger", "fear"]
"""


class Folder(unittest.TestCase):
    """A test with a temporary folder."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def path(self, name):
        return os.path.join(self.folder, name)

    def file(self, name, content, encoding="utf-8"):
        with open(self.path(name), "w", encoding=encoding, newline="") as f:
            f.write(content)
        return self.path(name)

    def contents(self):
        return {x.name: x.read_bytes() for x in Path(self.folder).iterdir()}

    def project(self, content=PROJECT):
        return files.read_project(self.file("project.toml", content))

    def problem(self, words, function, *args):
        with self.assertRaises(files.Problem) as c:
            function(*args)
        self.assertIn(words, str(c.exception))

    def run_program(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()


def data_of(html):
    """The data in an HTML file."""
    return json.loads(re.search(
        r'<script id="data" type="application/json">(.*?)</script>',
        html, re.S)[1])


def result(texts, who, change=None, name="page", skip=(), seconds=60):
    """A result as the page saves it. `change` has the new spans and answers
    of single texts."""
    out = {"format": files.FORMAT, "version": 1, "tool": "test",
           "name": name, "key": files.key_of(texts), "annotator": who,
           "saved": "2026-12-31T00:00:00.000Z", "seconds": seconds,
           "passages": ["NAME", "PLACE"], "questions": [
               {"code": "harmful", "multiple": False, "choices": ["1", "0"]},
               {"code": "emotion", "multiple": True,
                "choices": ["joy", "anger", "fear"]}], "texts": []}
    for t in texts:
        spans, answers = (change or {}).get(t["id"],
                                            (t["spans"], t["answers"]))
        out["texts"].append({
            "id": t["id"], "length": len(t["text"]),
            "checked": t["id"] not in skip,
            "first": {"spans": t["spans"], "answers": t["answers"]},
            "spans": spans, "answers": answers})
    return out


class Project(Folder):

    def test_defaults(self):
        p = self.project()
        self.assertEqual(p["texts_per_page"], 25)
        self.assertEqual(p["language"], "en")
        self.assertEqual(p["passages"][1], {
            "code": "PLACE", "name": "PLACE", "note": "",
            "color": files.COLORS[1]})
        self.assertEqual([c["code"] for c in p["questions"][0]["choices"]],
                         ["1", "0"])
        self.assertEqual(p["questions"][0]["text"], "harmful")

    def test_mistakes(self):
        for content, words in (
                ("title = 'x'\npassage = ['A']", "Did you mean 'passages'?"),
                ("title = 'x'\ncolour = 1", "unknown setting 'colour'"),
                ("title = 'x'", "needs 'passages' or 'questions'"),
                ("passages = ['A']", "'title' is missing"),
                ("title = 1\npassages = ['A']", "text in quotation marks"),
                ("title = 'x'\npassages = ['A', 'A']", "'A' occurs twice"),
                ("title = 'x'\npassages = ['A;B']", "must not contain ;"),
                ("title = 'x'\npassages = [' A']", "a space at its start"),
                ("title = 'x'\npassages = [true]", "a table with settings"),
                ("title = 'x'\npassages = 'A'", "must be a list"),
                ("title = 'x'\npassages = ['A']\nlanguage = 'fr'",
                 "'language' must be"),
                ("title = 'x'\npassages = ['A']\ntexts_per_page = 0",
                 "must be 1 or more"),
                ("title = 'x'\n[[passages]]\nname = 'A'",
                 "the code is missing"),
                ("title = 'x'\n[[passages]]\ncode = 'A'\ncolor = 'red'",
                 "looks like"),
                ("title = 'x'\n[[questions]]\ncode = 'q'",
                 "'choices' is missing"),
                ("title = 'x'\n[[questions]]\ncode = 'q'\nchoices = [1, 1]",
                 "'1' occurs twice"),
                ("title = 'x'\n[[questions]]\ncode = 'text'\nchoices = [1]",
                 "'text' occurs twice"),
                ("title = 'x'\n[[questions]]\ncode = 'decision'\n"
                 "choices = [1]", "'decision' occurs twice"),
                ("title = 'x", "not a correct TOML file")):
            with self.subTest(content):
                self.problem(words, self.project, content)

    def test_names_of_columns(self):
        p = self.project("title = 'x'\npassages = ['A']\n"
                         "[data]\ntext = 'tweet'\nid = 'number'")
        self.assertEqual(p["data"], {"id": "number", "text": "tweet",
                                     "spans": "spans"})
        path = self.file("a.csv", "number,tweet\n7,Hello\n")
        t, = files.read_texts(path, p)
        self.assertEqual((t["id"], t["text"]), ("7", "Hello"))


class Texts(Folder):

    def read(self, name, content, encoding="utf-8"):
        return files.read_texts(self.file(name, content, encoding),
                                self.project())

    def test_lines(self):
        # U+2028 and U+0085 are not the end of a line
        t = self.read("a.txt", "Hello\r\n\r\nこんにちは\u2028 a\x85b\nlast")
        self.assertEqual([(x["id"], x["text"]) for x in t], [
            ("1", "Hello"), ("3", "こんにちは\u2028 a\x85b"), ("4", "last")])

    def test_tables(self):
        rows = [["id", "text", "harmful", "emotion", "spans", "more"],
                ["a", 'He said "no",\nand left', "1", "fear;joy",
                 '[[0, 2, "NAME"]]', "x"],
                ["b", "猫が好き; really", "", "", "", ""]]
        for name, sign, encoding in (("a.csv", ",", "utf-8"),
                                     ("a.csv", ";", "utf-8-sig"),
                                     ("a.csv", "\t", "utf-8"),
                                     ("a.tsv", "\t", "utf-8-sig")):
            with self.subTest(name=name, sign=sign):
                f = io.StringIO()
                csv.writer(f, delimiter=sign).writerows(rows)
                a, b = self.read(name, f.getvalue(), encoding)
                self.assertEqual(a["text"], 'He said "no",\nand left')
                self.assertEqual(a["answers"], {"harmful": "1",
                                                "emotion": ["joy", "fear"]})
                self.assertEqual(a["spans"], [[0, 2, "NAME"]])
                self.assertEqual(a["row"]["more"], "x")
                self.assertEqual(b["text"], "猫が好き; really")
                self.assertEqual((b["answers"], b["spans"]), ({}, []))

    def test_quotation_marks_in_a_table_with_tabs(self):
        t = self.read("a.tsv", 'id\ttext\r\n1\t"Hello" she said\r\n'
                               '2\t"Hello\r\n3\tShe said "hi"\r\n')
        self.assertEqual([x["text"] for x in t], [
            '"Hello" she said', '"Hello', 'She said "hi"'])

    def test_json(self):
        a, b, c = self.read("a.jsonl", "\n".join(map(json.dumps, (
            {"text": "Ann in Oslo", "harmful": 0, "emotion": ["fear", "joy"],
             "spans": [{"start": 7, "end": 11, "label": "PLACE"},
                       [0, 3, "NAME"]]},
            {"text": "x", "id": 5, "spans": None, "harmful": None},
            {"text": "y", "id": "k", "emotion": []}))))
        self.assertEqual(a["id"], "1")
        self.assertEqual(a["spans"], [[0, 3, "NAME"], [7, 11, "PLACE"]])
        self.assertEqual(a["answers"], {"harmful": "0",
                                        "emotion": ["joy", "fear"]})
        self.assertEqual((b["id"], b["answers"]), ("5", {}))
        self.assertEqual((c["id"], c["answers"]), ("k", {}))

    def test_mistakes(self):
        for name, content, words in (
                ("a.doc", "x", "must end in .txt, .csv, .tsv or .jsonl"),
                ("a.txt", "\n \n", "contains no texts"),
                ("a.csv", "a,b\n1,2\n", "the column 'text'"),
                ("a.csv", "", "the column 'text'"),
                ("a.csv", "text,text\na,b\n", "'text' occurs twice"),
                ("a.csv", "text\na,b\n", "row 2: more cells"),
                ("a.csv", 'text\na\n"b" c\n', "marks near line 3 are not"),
                ("a.csv", 'text\n"a\nb\n', "are not correct"),
                ("a.csv", "id,text\n1,a\n1,b\n", "is also in row 2"),
                ("a.csv", "id,text\n,a\n", "the id ('id') is missing"),
                ("a.csv", "id,text\n1,\n", "row 2: the text ('text')"),
                ("a.csv", "text,harmful\na,2\n",
                 "'2' is not an answer to the question 'harmful'"),
                ("a.jsonl", "{", "line 1"),
                ("a.jsonl", "[1]", "an object in braces"),
                ("a.jsonl", '{"text": 1}', "the text ('text') is missing"),
                ("a.jsonl", '{"text": "\\ud83d"}', "one half of a character"),
                ("a.jsonl", '{"text": "abc", "spans": [[0, 4, "NAME"]]}',
                 "which has 3 characters"),
                ("a.jsonl", '{"text": "abc", "spans": [[1, 1, "NAME"]]}',
                 "is not inside"),
                ("a.jsonl", '{"text": "abc", "spans": [[0, 1, "X"]]}',
                 "the label 'X' is not in 'passages'"),
                ("a.jsonl", '{"text": "abc", "spans": [["abc", "NAME"]]}',
                 "not in the form [start, end, label]"),
                ("a.jsonl", '{"text": "abc", "spans": [[0, 2, "NAME"], '
                 '[1, 3, "NAME"]]}', "overlap"),
                ("a.jsonl", '{"text": "abc", "harmful": ["1", "0"]}',
                 "more than one answer")):
            with self.subTest(content):
                self.problem(words, self.read, name, content)
        self.problem("is not in UTF-8", self.read, "a.csv", "text\n猫\n",
                     "shift_jis")

    def test_many_mistakes_are_shown_together(self):
        with self.assertRaises(files.Problem) as c:
            self.read("a.csv", "text,harmful\n" + "a,9\n" * 12)
        self.assertEqual(str(c.exception).count("is not an answer"), 10)
        self.assertIn("and 2 more rows", str(c.exception))


class Page(Folder):

    def make(self, content, project=PROJECT, name="a.jsonl"):
        p = self.project(project)
        return page.make(p, files.read_texts(self.file(name, content), p),
                         "a")

    def test_data(self):
        # signs of HTML, and a text that looks like a part of the template
        texts = ["</script><script>alert(1)</script>", "<!-- %%DATA%% &amp;",
                 "\\u003c \\ \" '", "\u2028\u0000😀e\u0301"]
        html = self.make("\n".join(json.dumps({"text": t}) for t in texts))
        self.assertEqual([x["text"] for x in data_of(html)["texts"]], texts)
        self.assertEqual(html.count("<script"), 2)

    def test_title(self):
        html = self.make('{"text": "x"}',
                         "title = 'a < b & c'\npassages = ['A']")
        self.assertIn("<title>a &lt; b &amp; c</title>", html)
        self.assertEqual(data_of(html)["title"], "a < b & c")

    def test_no_address_in_the_page(self):
        """The page does not contain an address or a function that loads or
        sends something."""
        html = self.make('{"text": "x"}')
        # the comment with the address of the program is only a text
        html = re.sub("<!-- Made with .*?-->", "", html, count=1, flags=re.S)
        for word in ("http:", "https:", "//www", "fetch(", "XMLHttpRequest",
                     "WebSocket", "sendBeacon", "import(", "EventSource",
                     "@import", "url("):
            self.assertNotIn(word, html)
        rule = re.search('Content-Security-Policy" content="(.*?)"', html)[1]
        self.assertTrue(rule.startswith("default-src 'none'; "))
        self.assertNotIn("unsafe", rule)

    def test_words(self):
        """All languages of the page have the same words with the same
        values."""
        html = self.make('{"text": "x"}')
        words = {}
        for code, block in re.findall(r"\n(\w\w): \{\n(.*?)\n\}", html, re.S):
            words[code] = {name: sorted(re.findall(r"\{\w+\}", text))
                           for name, text in re.findall(
                               r'\b([a-z_]+): "([^"]*)"', block)}
        self.assertGreater(len(words["en"]), 30)
        self.assertEqual(sorted(words), sorted(files.LANGUAGES))
        for code in files.LANGUAGES:
            self.assertEqual(words[code], words["en"])
            self.assertIn('data-lang="%s"' % code, html)
        used = set(re.findall(r'data-t="(\w+)"', html))
        used |= set(re.findall(r'\b(?:t|note)\("(\w+)"', html))
        self.assertLessEqual(used, set(words["en"]))

    def test_tint(self):
        self.assertEqual(page.tint("#000000", 0.2), "#cccccc")
        self.assertEqual(page.tint("#ffffff"), "#ffffff")


class Collect(Folder):

    def setUp(self):
        super().setUp()
        self.p = self.project()
        self.data = self.file("a.jsonl", "\n".join(map(json.dumps, (
            {"id": 1, "text": "Ann met Bob in Oslo", "year": 2009,
             "spans": [[0, 3, "NAME"]]},
            {"id": 2, "text": "It rains"},
            {"id": 3, "text": "Go away, Carl"}))))
        self.texts = files.read_texts(self.data, self.p)

    def collect(self, *results):
        return labels.collect(self.texts, self.read(*results), self.p)

    def read(self, *results):
        return files.read_results([
            self.file("r%d.json" % n, json.dumps(r))
            for n, r in enumerate(results)])

    def test_one_annotator(self):
        r = result(self.texts, "A", {"2": ([], {"harmful": "0"})}, skip="3")
        rows = self.collect(r)
        self.assertEqual(rows, [
            {"id": 1, "text": "Ann met Bob in Oslo", "year": 2009,
             "spans": [[0, 3, "NAME"]], "harmful": None, "emotion": None,
             "annotators": ["A"], "decision": "all", "by_annotator": {"A": {
                 "spans": [[0, 3, "NAME"]], "harmful": None,
                 "emotion": None}}},
            {"id": 2, "text": "It rains", "spans": [], "harmful": "0",
             "emotion": None, "annotators": ["A"], "decision": "all",
             "by_annotator": {"A": {"spans": [], "harmful": "0",
                                    "emotion": None}}}])

    def test_majority(self):
        ann, bob = [0, 3, "NAME"], [8, 11, "NAME"]
        rows = self.collect(
            result(self.texts, "A", {
                "1": ([ann, bob], {"harmful": "0"}),
                "2": ([], {"harmful": "0", "emotion": ["joy", "fear"]}),
                "3": ([[9, 13, "NAME"]], {"harmful": "1"})}),
            result(self.texts, "B", {
                "1": ([ann, bob, [15, 19, "PLACE"]], {"harmful": "0"}),
                "2": ([], {"harmful": "0", "emotion": ["fear"]}),
                "3": ([[8, 13, "NAME"]], {"harmful": "1"})}),
            result(self.texts, "C", {
                "1": ([ann, [8, 11, "PLACE"]], {"harmful": "1"}),
                "2": ([], {"harmful": "0"}),
                "3": ([[9, 13, "PLACE"]], {"harmful": "1"})}))
        one, two, three = rows
        # Oslo has the mark of one annotator of three
        self.assertEqual(one["spans"], [ann, bob])
        self.assertEqual((one["harmful"], one["decision"]), ("0", "majority"))
        self.assertEqual((two["emotion"], two["decision"]),
                         (["fear"], "majority"))
        # all of them mark something here, but not the same
        self.assertEqual((three["spans"], three["harmful"],
                          three["decision"]), ([], "1", "open"))

    def test_two_annotators(self):
        rows = self.collect(
            result(self.texts, "A", {"2": ([], {"harmful": "0"}),
                                     "3": ([], {"harmful": "1"})}),
            result(self.texts, "B", {"2": ([], {"harmful": "1"}),
                                     "3": ([], {"harmful": "1"})}))
        self.assertEqual([x["decision"] for x in rows],
                         ["all", "open", "all"])
        self.assertIsNone(rows[1]["harmful"])

    def test_third_annotator_for_the_open_texts(self):
        a, b = {"2": ([], {"harmful": "0"})}, {"2": ([], {"harmful": "1"})}
        both = (result(self.texts, "A", a), result(self.texts, "B", b))
        rows = [x for x in self.collect(*both) if x["decision"] == "open"]
        self.assertEqual([x["id"] for x in rows], [2])
        files.write_rows(self.path("open.jsonl"), rows)
        part = files.read_texts(self.path("open.jsonl"), self.p)
        third = result(part, "C", {"2": ([], {"harmful": "1"})})
        rows = self.collect(*both, third)
        self.assertEqual(rows[1]["harmful"], "1")
        self.assertEqual(rows[1]["decision"], "majority")
        self.assertEqual(rows[1]["annotators"], ["A", "B", "C"])

    def test_split_pages(self):
        a = result(self.texts[:2], "A", name="a-1")
        b = result(self.texts[2:], "A", name="a-2")
        self.assertEqual([x["id"] for x in self.collect(a, b)], [1, 2, 3])

    def test_wrong_results(self):
        r = result(self.texts, "A")
        # wide letters of a Japanese keyboard and small letters
        self.problem("two results of the annotator A for the same texts",
                     self.collect, r, result(self.texts, " ａ "))
        self.problem("contains the text '1' as well", self.collect, r,
                     result(self.texts[:1], "A"))
        self.texts[0]["text"] = "Ann met Rob in Oslo"
        self.problem("belongs to other texts", self.collect, r)
        self.problem("belongs to other texts", labels.collect,
                     self.texts[1:], self.read(r), self.p)
        for content in ("{}", "[]", "1", "x", '{"format": "other"}'):
            self.problem("is not a result", files.read_result,
                         self.file("x.json", content))
        r["version"] = 2
        self.problem("newer version", self.collect, r)

    def test_table(self):
        rows = self.collect(
            result(self.texts, "A", {"2": ([], {
                "harmful": "0", "emotion": ["joy", "fear"]})}),
            result(self.texts, "B", {"2": ([], {"harmful": "0"})}))
        path = self.path("out.csv")
        files.write_rows(path, rows)
        with open(path, "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbfid,text,year,"))
        with open(path, encoding="utf-8-sig", newline="") as f:
            one, two, three = csv.DictReader(f)
        self.assertEqual(json.loads(one["spans"]), [[0, 3, "NAME"]])
        self.assertEqual(json.loads(one["spans_B"]), [[0, 3, "NAME"]])
        self.assertEqual((two["harmful"], two["emotion_A"], two["emotion_B"],
                          two["annotators"], two["decision"]),
                         ("0", "joy;fear", "", "A;B", "open"))
        self.assertEqual((one["year"], two["year"]), ("2009", ""))
        # the table can be the data file of the next page
        again = files.read_texts(path, self.p)
        self.assertEqual(again[1]["answers"], {"harmful": "0"})
        self.assertEqual(again[0]["spans"], [[0, 3, "NAME"]])


class Agreement(Folder):

    def test_published_values(self):
        """Fleiss' kappa of the example in Fleiss (1971) style data, and
        Krippendorff's alpha of the example in Krippendorff (2011)."""
        counts = ("0 0 0 0 14", "0 2 6 4 2", "0 0 3 5 6", "0 3 9 2 0",
                  "2 2 8 1 1", "7 7 0 0 0", "3 2 6 3 0", "2 5 3 2 2",
                  "6 5 2 1 0", "0 2 2 3 7")
        units = [[c for c, k in enumerate(row.split()) for _ in range(int(k))]
                 for row in counts]
        self.assertAlmostEqual(agreement.fleiss(units), 0.210, 3)
        rows = ("12332141 2...", "12332241 25.3", ".3332342 251.",
                "12332441 251.")
        rows = [r.replace(" ", "") for r in rows]
        units = [[r[i] for r in rows if r[i] != "."] for i in range(12)]
        self.assertAlmostEqual(agreement.alpha(units), 0.743, 3)
        self.assertAlmostEqual(agreement.kappa(
            {("y", "y"): 20, ("y", "n"): 5, ("n", "y"): 10, ("n", "n"): 15}),
            0.4)

    def test_no_value(self):
        self.assertIsNone(agreement.kappa({}))
        self.assertIsNone(agreement.kappa({("a", "a"): 5}))
        self.assertIsNone(agreement.fleiss([]))
        self.assertIsNone(agreement.fleiss([["a", "a"]]))
        self.assertIsNone(agreement.alpha([["a"], ["b"]]))

    def test_passages(self):
        r = agreement.compare_passages([
            ([[0, 2, "A"], [4, 6, "A"]], [[0, 2, "A"], [4, 6, "B"]], 10),
            ([[1, 3, "A"]], [], 5), ([], [[0, 2, "A"]], 5)])
        self.assertEqual((r["both"], r["only_first"], r["only_second"]),
                         (1, 2, 2))
        self.assertAlmostEqual(r["f1"], 2 / 6)
        self.assertAlmostEqual(r["f1_without_label"], 4 / 6)
        self.assertEqual(agreement.characters([[0, 2, "A"]], [[1, 4, "B"]],
                                              5),
                         {("A", None): 1, ("A", "B"): 1, (None, "B"): 2,
                          (None, None): 1})

    def test_report(self):
        p = self.project()
        texts = files.read_texts(self.file("a.jsonl", "\n".join(map(
            json.dumps, ({"text": "Ann is here", "spans": [[0, 3, "NAME"]]},
                         {"text": "It rains"}, {"text": "No"})))), p)
        a = result(texts, "A", {"1": ([], {"harmful": "0"}),
                                "2": ([], {"harmful": "0"}),
                                "3": ([], {"harmful": "1"})}, skip="3")
        b = result(texts, "B", {"1": ([[0, 3, "NAME"]], {"harmful": "1"}),
                                "2": ([], {"harmful": "0"}),
                                "3": ([], {"harmful": "1"})}, seconds=150)
        r = agreement.report([a, b])
        self.assertEqual(r["annotators"]["A"], {
            "texts": 3, "checked": 2, "changed": 2, "minutes": 1,
            "changed_on_pages_not_checked": 1, "labels": {}})
        self.assertEqual(r["annotators"]["B"]["labels"], {"NAME": 1})
        pair, = r["pairs"]
        self.assertEqual((pair["pair"], pair["texts"]), (["A", "B"], 2))
        self.assertEqual(pair["passages"]["only_second"], 1)
        self.assertEqual(pair["questions"]["harmful"]["same"], 0.5)
        self.assertEqual(pair["questions"]["emotion: joy"]["same"], 1)
        self.assertEqual([x["pair"] for x in r["first_labels"]],
                         [["first labels", "A"], ["first labels", "B"]])
        self.assertEqual(r["first_labels"][1]["passages"]["f1"], 1)
        self.assertEqual(r["all"]["harmful"]["texts_of_all"], 2)
        text = agreement.show(r)
        self.assertIn("A changed 1 texts on pages that are not", text)
        self.assertIn("Krippendorff's alpha", text)
        b["texts"][0]["length"] += 1
        self.problem("different texts", agreement.report, [a, b])


class Program(Folder):

    def test_examples(self):
        for folder, data, first in (("names-ja", "sentences.jsonl", 12),
                                    ("harmful-en", "messages.csv", 0)):
            data = os.path.join(EXAMPLES, folder, data)
            project = os.path.join(EXAMPLES, folder, "project.toml")
            code, out, err = self.run_program(
                "make", data, "--project", project, "--out",
                self.path("x.html"))
            self.assertEqual((code, err), (0, ""))
            self.assertIn("%d with first labels" % first, out)

    def test_options(self):
        data = self.file("a.csv", "text,harmful\n" + "".join(
            "text %d,1\n" % n for n in range(1, 8)))
        self.project()
        make = ("make", data, "--project", self.path("project.toml"),
                "--out", self.path("p.html"))

        def ids(name="p.html"):
            with open(self.path(name), encoding="utf-8") as f:
                return [x["id"] for x in data_of(f.read())["texts"]]
        self.assertEqual(self.run_program(*make)[0], 0)
        self.assertEqual(ids(), list("1234567"))
        self.run_program(*make, "--limit", "3")
        self.assertEqual(ids(), list("123"))
        self.run_program(*make, "--shuffle")
        order = ids()
        self.assertEqual(sorted(order), list("1234567"))
        self.assertNotEqual(order, list("1234567"))
        self.run_program(*make, "--shuffle", "--limit", "2")
        self.assertEqual(ids(), order[:2])
        self.run_program(*make, "--shuffle", "other")
        self.assertNotEqual(ids(), order)
        self.run_program(*make, "--split", "3")
        self.assertEqual([ids("p-%d.html" % n) for n in (1, 2, 3)],
                         [list("123"), list("456"), ["7"]])
        self.run_program(*make, "--blank")
        with open(self.path("p.html"), encoding="utf-8") as f:
            self.assertEqual({str(x["answers"])
                              for x in data_of(f.read())["texts"]}, {"{}"})

    def test_all_commands(self):
        data = self.file("a.csv", "text\nAnn\nBob\n")
        p = self.project()
        texts = files.read_texts(data, p)
        for who, answer in ("A", "1"), ("B", "0"):
            self.file(who + ".json", json.dumps(result(texts, who, {
                "1": ([], {"harmful": "1"}),
                "2": ([], {"harmful": answer})})))
        code, out, err = self.run_program(
            "collect", data, self.path("A.json"), self.path("B.json"),
            "--project", self.path("project.toml"),
            "--out", self.path("out.jsonl"), "--open", self.path("open.csv"))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("2 of 2 texts checked", out)
        self.assertIn("majority: 0, open: 1", out)
        with open(self.path("open.csv"), encoding="utf-8-sig") as f:
            self.assertEqual([x["text"] for x in csv.DictReader(f)], ["Bob"])
        code, out, err = self.run_program(
            "report", self.path("[AB]*.json"),
            "--json", self.path("report.json"))
        self.assertEqual((code, err), (0, ""))
        with open(self.path("report.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["pairs"][0]["texts"], 2)

    def test_mistakes(self):
        code, out, err = self.run_program(
            "make", self.path("none.csv"), "--project",
            self.path("none.toml"), "--out", self.path("x.html"))
        self.assertEqual((code, out), (1, ""))
        self.assertIn("none.toml", err)
        self.project()
        data = self.file("a.txt", "x\n")
        code, out, err = self.run_program(
            "make", data, "--project", self.path("project.toml"),
            "--out", self.path("x.txt"))
        self.assertEqual(code, 1)
        self.assertIn("must end in .html", err)

    def test_no_file_is_lost(self):
        """A command does not write over a file that it has read."""
        data = self.file("a.jsonl", '{"text": "Ann"}\n')
        texts = files.read_texts(data, self.project())
        r = self.file("A.json", json.dumps(result(texts, "A", {
            "1": ([], {"harmful": "1"})})))
        other = os.path.join(self.folder, ".", "a.jsonl")
        collect = ("collect", data, r, "--project",
                   self.path("project.toml"), "--out")
        for args in ((*collect, other), (*collect, r),
                     (*collect, self.path("x.csv"), "--open",
                      self.path("x.csv")),
                     ("report", r, "--json", r)):
            before = self.contents()
            code, out, err = self.run_program(*args)
            self.assertEqual(code, 1)
            self.assertIn("used twice", err)
            self.assertEqual(self.contents(), before)


if __name__ == "__main__":
    unittest.main()
