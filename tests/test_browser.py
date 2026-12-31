"""Tests of the page in a real browser. All texts are constructed.

They need the package selenium and are left out without it:
    pip install selenium
    python -m unittest tests.test_browser
The browser is Chrome. Another one can be chosen with the variable BROWSER:
chrome, edge, firefox, safari or webkitgtk. BROWSER_BINARY and BROWSER_DRIVER
are the paths of a browser and of its driver outside of the usual folders.
"""
import json
import os
import shutil
import socketserver
import tempfile
import threading
import time
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote

from offline_annotator import files, labels, page

try:
    from selenium import webdriver
    from selenium.common.exceptions import (ElementNotInteractableException,
                                            NoAlertPresentException,
                                            WebDriverException)
    from selenium.webdriver import ActionChains
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
except ImportError:
    webdriver = None

BROWSER = os.environ.get("BROWSER", "chrome")

# The borders of the characters from s to e of a text, seen on the screen.
PLACE = """
const [i, s, e] = arguments, r = document.createRange();
const box = document.querySelector('[data-i="' + i + '"] .text');
box.scrollIntoView({block: "center"});
const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
let n = 0;
while (walk.nextNode()) {
  const node = walk.currentNode;
  let at = 0;
  for (const c of node.data) {
    if (n === s) r.setStart(node, at);
    at += c.length; n++;
    if (n === e) r.setEnd(node, at);
  }
}
const q = [...r.getClientRects()].filter(x => x.width), a = q[0], b = q[q.length - 1];
return [a.left + 1, (a.top + a.bottom) / 2, b.right - 1, (b.top + b.bottom) / 2].map(Math.round);
"""

# The page has an empty storage of its own in its first loads. This sometimes
# happens with local files in Chrome and Edge.
ALONE = """<head><script>
if (history.state < %d) {
  sessionStorage.clear();
  Object.defineProperty(window, "localStorage", {value: sessionStorage});
}
</script>"""

PROJECT = """
title = "Test"
text_language = "ja"
texts_per_page = 3
instructions = "First line\\nsecond line with <b> and **bold**\\n\\n- one\\n- two"
passages = [{code = "NAME", name = "Name", note = "of a person"}, "PLACE"]
"""
QUESTIONS = """
[[questions]]
code = "harmful"
choices = [{code = 1, name = "Harmful"}, {code = 0, name = "Not harmful"}]

[[questions]]
code = "emotion"
multiple = true
optional = true
choices = ["joy", "anger", "fear"]
"""


class Server(socketserver.ThreadingTCPServer):
    """A small web server for Safari, which does not let a test open local
    files. HTTPServer looks up the name of the computer. On a Mac, this opens
    a question on the screen, and Safari ignores the mouse until somebody
    answers."""
    daemon_threads = True


class Pages(SimpleHTTPRequestHandler):

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def start(folder):
    """The browser. Files that it saves go to the folder where possible."""
    binary = os.environ.get("BROWSER_BINARY")
    driver = os.environ.get("BROWSER_DRIVER")
    if BROWSER in ("chrome", "edge"):
        if BROWSER == "chrome":
            o = webdriver.ChromeOptions()
            make, service = webdriver.Chrome, webdriver.ChromeService
        else:
            o = webdriver.EdgeOptions()
            make, service = webdriver.Edge, webdriver.EdgeService
        for x in ("--headless=new", "--no-sandbox", "--window-size=1100,900"):
            o.add_argument(x)
        o.add_experimental_option("prefs", {
            "download.default_directory": folder})
    elif BROWSER == "firefox":
        o = webdriver.FirefoxOptions()
        for x in ("-headless", "--width=1100", "--height=900"):
            o.add_argument(x)
        o.set_preference("browser.download.folderList", 2)
        o.set_preference("browser.download.dir", folder)
        make, service = webdriver.Firefox, webdriver.FirefoxService
    elif BROWSER == "webkitgtk":
        o = webdriver.WebKitGTKOptions()
        o.add_argument("--automation")
        make, service = webdriver.WebKitGTK, webdriver.WebKitGTKService
    else:
        return webdriver.Safari()
    if binary:
        o.binary_location = binary
    return make(options=o, service=service(driver) if driver else service())


@unittest.skipIf(webdriver is None, "selenium is not installed")
class Browser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.folder, ignore_errors=True)
        cls.b = start(cls.folder)
        cls.addClassCleanup(cls.b.quit)
        if BROWSER in ("safari", "webkitgtk"):
            cls.b.set_window_size(1100, 900)
        cls.address = Path(cls.folder).as_uri()
        if BROWSER == "safari":
            server = Server(("127.0.0.1", 0),
                            partial(Pages, directory=cls.folder))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cls.addClassCleanup(server.server_close)
            cls.addClassCleanup(server.shutdown)
            cls.address = "http://127.0.0.1:%d" % server.server_address[1]

    # ------------------------------------------------------------- helpers

    def open(self, rows, project=PROJECT, name="page"):
        """Make a page from constructed rows and open it."""
        path = os.path.join(self.folder, "project.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(project)
        self.project = files.read_project(path)
        path = os.path.join(self.folder, "data.jsonl")
        files.write_rows(path, [x if isinstance(x, dict) else {"text": x}
                                for x in rows])
        self.texts = files.read_texts(path, self.project)
        path = os.path.join(self.folder, name + ".html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(page.make(self.project, self.texts, name))
        self.page = "%s/%s.html" % (self.address, quote(name))
        self.load()
        self.js("localStorage.clear()")
        self.load()

    def load(self):
        """Open the page (again). It stores its state when it is left, so
        the test reads what the browser really stored. The page can load
        itself again before it shows the texts."""
        self.b.get(self.page)
        WebDriverWait(self.b, 20, 0.05, [WebDriverException]).until(
            lambda _: self.js("return document.querySelector('.text')"),
            "the page shows no texts")
        self.js("""
            window.savedText = null;
            const old = URL.createObjectURL;
            URL.createObjectURL = b => {
              b.text().then(x => { window.savedText = x; });
              return old.call(URL, b);
            };""")

    def js(self, script, *args):
        return self.b.execute_script(script, *args)

    def find(self, css):
        return self.b.find_element(By.CSS_SELECTOR, css)

    def wait(self, function, message="waited too long"):
        return WebDriverWait(self.b, 10, 0.05).until(
            lambda _: function(), message)

    def press(self, *keys):
        for k in keys:
            self.b.switch_to.active_element.send_keys(k)

    def drag(self, i, s, e):
        """Select the characters from s to e of the text i."""
        x1, y1, x2, y2 = self.js(PLACE, i, s, e)
        a = ActionChains(self.b, duration=20)
        p = a.w3c_actions.pointer_action
        p.move_to_location(x1, y1).pointer_down()
        p.move_to_location((x1 + x2) // 2, y2)
        p.move_to_location(x2, y2).pointer_up()
        a.perform()

    def click(self, i, s, times=1):
        x, y, *_ = self.js(PLACE, i, s, s + 1)
        a = ActionChains(self.b, duration=0)
        p = a.w3c_actions.pointer_action
        p.move_to_location(x + 3, y)
        for _ in range(times):
            p.pointer_down().pointer_up()
        a.perform()

    def menu(self):
        """The words of the open menu."""
        self.wait(lambda: self.find("#menu").is_displayed(), "no menu")
        return [x.text for x in self.b.find_elements(
            By.CSS_SELECTOR, "#menu button")]

    def push(self, button):
        """Click a button (or the element of a CSS selector). WebKitGTK
        needs a moment before it can do it, because its window changes when
        a file is saved."""
        if isinstance(button, str):
            button = self.find(button)
        self.js("arguments[0].scrollIntoView({block: 'center'})", button)

        def click():
            try:
                button.click()
            except ElementNotInteractableException:
                return False
            return True
        self.wait(click, "the button cannot be clicked")

    def choose(self, word):
        self.menu()
        for x in self.b.find_elements(By.CSS_SELECTOR, "#menu button"):
            if x.text.split("\n")[-1].strip().endswith(word):
                return self.push(x)
        self.fail("no label " + word)

    def mark(self, i, words, label):
        s = self.texts[i]["text"].index(words)
        self.drag(i, s, s + len(words))
        self.choose(label)

    def state(self):
        """What the browser has stored. Firefox does not let a test read the
        variables of the page."""
        items = self.js("""
            return Object.keys(localStorage).map(
                x => [x, localStorage.getItem(x)]);""")
        out = {"labels": {}, "checked": {}}
        start = "offline-annotator %s " % files.key_of(self.texts)
        for key, value in items:
            if key.startswith(start):
                kind, *i = key[len(start):].split()
                if i:
                    out[kind][int(i[0])] = json.loads(value)
                else:
                    out[kind] = json.loads(value)
        return out

    def now(self, i):
        """The labels of a text."""
        x = self.texts[i]
        return self.state()["labels"].get(i) or {
            "spans": x["spans"], "answers": x["answers"]}

    def place(self):
        """The page, the number of checked texts and the code."""
        w = self.state()
        return [w["place"]["page"], len(w["checked"]), w["place"]["who"]]

    def marks(self):
        """The passages on the screen with their labels."""
        return self.js("""return Array.from(document.querySelectorAll(
            ".text .tag"), x => x.getAttribute("aria-label"));""")

    def turn(self, page):
        self.js("""const p = document.getElementById("page");
                p.value = arguments[0];
                p.dispatchEvent(new Event("change"));""", page)

    def note(self):
        return self.find("#note").text

    def save(self, who="A"):
        """Press Save result and read the result."""
        box = self.find("#who")
        if box.get_attribute("value") != who:
            box.clear()
            box.send_keys(who)
        self.js("window.savedText = null")
        self.push("#save")
        text = self.wait(lambda: self.js("return window.savedText"))
        path = os.path.join(self.folder, "result.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def open_result(self, path):
        """Choose a file for Open saved result. A test in Safari cannot read
        files, so the file is made in the page there."""
        box = self.find("#file")
        if BROWSER != "safari":
            return box.send_keys(path)
        with open(path, encoding="utf-8") as f:
            self.js("""
                const d = new DataTransfer();
                d.items.add(new File([arguments[1]], "result.json"));
                arguments[0].files = d.files;
                arguments[0].dispatchEvent(new Event("change"));""",
                    box, f.read())

    def collect(self, path):
        return labels.collect(self.texts, files.read_results([path]),
                              self.project)

    # ------------------------------------------------------------- tests

    def test_positions(self):
        """The positions are the same as in Python, for all kinds of
        characters."""
        words = [("昨日、田中さんと会った。", "田中"),
                 ("👨‍👩‍👧と😀のあとの佐藤さん", "佐藤"),
                 ("Zoe\u0308 \t met  <b>Bob</b> & co", "Bob"),
                 ("two\r\nlines with Ann\nand more", "Ann"),
                 ("か\u3099くせいの山田君は🇯🇵が好き", "山田君は🇯🇵"),
                 ("one Janek", "Janek")]
        self.open([x for x, _ in words])
        for i, (text, w) in enumerate(words):
            self.mark(i, w, "Name")
            s = text.index(w)
            self.assertEqual(self.now(i)["spans"], [[s, s + len(w), "NAME"]])
            if i == 2:
                self.push("#next")
        self.push("#next")
        rows = self.collect(self.save())
        self.assertEqual([x["text"][x["spans"][0][0]:x["spans"][0][1]]
                          for x in rows], [w for _, w in words])

    def test_change_and_remove(self):
        self.open([{"text": "Ann and Bob live in Oslo.",
                    "spans": [[0, 3, "NAME"], [20, 24, "NAME"]]}])
        self.click(0, 21)
        self.assertEqual(len(self.menu()), 3)
        self.choose("PLACE")
        self.assertEqual(self.now(0)["spans"][1], [20, 24, "PLACE"])
        self.click(0, 1)
        self.choose("Remove label")
        self.assertEqual(self.now(0)["spans"], [[20, 24, "PLACE"]])
        self.mark(0, "live in Oslo", "Name")        # over an old passage
        self.assertEqual(self.now(0)["spans"], [[12, 24, "NAME"]])
        self.push("#undo")
        self.assertEqual(self.now(0)["spans"], [[20, 24, "PLACE"]])
        self.push("#undo")
        self.push("#undo")
        self.assertEqual(self.now(0)["spans"], self.texts[0]["spans"])
        self.assertFalse(self.find("#undo").is_enabled())
        self.assertEqual(self.state()["labels"], {})

    def test_selection_over_a_mark(self):
        """The name of a label is not a part of the text."""
        self.open([{"text": "Dr. Ann Smith called.",
                    "spans": [[4, 7, "NAME"]]}])
        self.click(0, 10, times=3)
        self.choose("PLACE")
        self.assertEqual(self.now(0)["spans"], [[0, 21, "PLACE"]])
        self.push("#undo")
        self.mark(0, "Ann Smith", "Name")
        self.assertEqual(self.now(0)["spans"], [[4, 13, "NAME"]])
        self.mark(0, "Dr. Ann Smith called", "PLACE")
        self.assertEqual(self.now(0)["spans"], [[0, 20, "PLACE"]])

    def test_spaces_and_whole_text(self):
        self.open(["a  Bob\u3000b", "second text", "third"])
        self.drag(0, 1, 7)
        self.choose("Name")
        self.assertEqual(self.now(0)["spans"], [[3, 6, "NAME"]])
        self.click(1, 0, times=3)
        self.choose("Name")
        self.assertEqual(self.now(1)["spans"], [[0, 11, "NAME"]])
        self.assertEqual(self.now(2)["spans"], [])

    def test_keyboard_in_the_menu(self):
        self.open(["Ann and Bob"])
        self.drag(0, 0, 3)
        self.menu()
        self.press("2")
        self.assertEqual(self.now(0)["spans"], [[0, 3, "PLACE"]])
        self.drag(0, 8, 11)
        self.menu()
        self.press(Keys.ESCAPE)
        self.assertFalse(self.find("#menu").is_displayed())
        self.assertEqual(self.js("return String(getSelection())"), "")
        self.js("document.querySelector('.text .tag').focus()")
        self.press(Keys.ENTER)
        self.menu()
        self.press(Keys.DELETE)
        self.assertEqual(self.now(0)["spans"], [])
        self.press(Keys.CONTROL + "z", Keys.NULL)   # Safari needs NULL
        self.assertEqual(self.now(0)["spans"], [[0, 3, "PLACE"]])
        self.js("document.querySelector('.text .tag').focus()")
        self.press(Keys.DELETE)         # without the menu
        self.assertEqual(self.now(0)["spans"], [])

    def test_questions(self):
        self.open(["one", "two", "three", "four"], PROJECT + QUESTIONS)
        q = self.b.find_elements(By.CSS_SELECTOR, ".q button")
        for n in (0, 2, 4):
            self.push(q[n])
        self.assertEqual(self.now(0)["answers"], {
            "harmful": "1", "emotion": ["joy", "fear"]})
        self.push(q[1])
        self.push(q[2])
        self.assertEqual(self.now(0)["answers"], {
            "harmful": "0", "emotion": ["fear"]})
        self.push(q[1])     # a second click takes the answer back
        self.assertEqual(self.now(0)["answers"], {"emotion": ["fear"]})
        # not all questions have an answer
        self.push("#next")
        self.assertIn("missing on this page: 3", self.note())
        self.assertEqual(self.state()["checked"], {})
        # the first missing answer has the focus, so the keys work now
        self.press("1", Keys.ENTER, "2", "1", "3", Keys.ENTER, "2",
                   Keys.ARROW_DOWN)
        self.assertEqual([self.now(i)["answers"] for i in range(3)], [
            {"harmful": "1", "emotion": ["fear"]},
            {"harmful": "0", "emotion": ["joy", "fear"]},
            {"harmful": "0"}])
        self.press(Keys.ENTER)      # the button "Page is checked"
        self.assertEqual(self.state()["place"]["page"], 1)
        self.assertEqual(len(self.state()["checked"]), 3)
        self.press("2")
        self.push("#next")
        self.assertIn("All 4 texts are checked", self.note())
        rows = self.collect(self.save())
        self.assertEqual([x["harmful"] for x in rows], ["1", "0", "0", "0"])
        self.assertEqual(rows[1]["emotion"], ["joy", "fear"])

    def test_pages(self):
        self.open(["text %d" % n for n in range(8)])
        self.assertFalse(self.find("#back").is_enabled())
        self.turn(2)
        self.assertIn("last page", self.find("#next").text)
        self.push("#next")      # goes to the first open page
        self.assertEqual(self.state()["place"]["page"], 0)
        self.assertIn("not checked yet", self.note())
        self.push("#next")
        self.assertEqual(self.note(), "")
        self.push("#next")
        self.assertIn("All 8 texts are checked", self.note())
        self.push("#back")
        self.assertEqual(self.state()["place"]["page"], 0)

    def test_work_is_stored(self):
        self.open(["Ann", "Bob", "Carl", "Dora"])
        self.mark(0, "Ann", "Name")
        self.push("#next")
        self.find("#who").send_keys("KN")
        self.load()
        self.assertEqual(self.now(0)["spans"], [[0, 3, "NAME"]])
        self.assertEqual(self.place(), [1, 3, "KN"])
        # only labels are stored, not the texts
        store = self.js("return JSON.stringify(localStorage)")
        self.assertNotIn("Ann", store)

    def test_open_saved_result(self):
        self.open(["Ann", "Bob", "Carl", "Dora"])
        self.mark(1, "Bob", "Name")
        self.push("#next")
        path = self.save("KN")
        # an empty browser: the page cannot store its work when it is left
        self.js("localStorage.clear(); Storage.prototype.setItem = () => {}")
        self.load()
        self.assertEqual(self.now(1)["spans"], [])
        self.open_result(path)
        self.wait(lambda: "saved result is open" in self.note())
        self.assertEqual(self.now(1)["spans"], [[0, 3, "NAME"]])
        self.assertEqual(self.place(), [1, 3, "KN"])
        # the page asks before it replaces work
        self.open_result(path)
        alert = self.wait(lambda: self.alert())
        self.assertIn("3 texts checked", alert.text)
        alert.dismiss()
        # a file that belongs to another page
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        r["key"] = "0"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(r, f)
        self.open_result(path)
        self.wait(lambda: "cannot be opened" in self.note())

    def alert(self):
        try:
            return self.b.switch_to.alert
        except NoAlertPresentException:
            return None

    def test_result(self):
        """The saved file: name, code and content."""
        self.open([{"id": "a b", "text": "secret Ann", "spans": [
            [7, 10, "NAME"]]}, "other"], PROJECT + QUESTIONS, "my page")
        self.push("#save")
        alert = self.wait(lambda: self.alert())
        alert.send_keys("K N")
        alert.accept()
        self.wait(lambda: "my-page_K-N.json" in self.note())
        path = os.path.join(self.folder, "my-page_K-N.json")
        if BROWSER in ("chrome", "edge", "firefox"):
            self.wait(lambda: os.path.exists(path), "no saved file")
            time.sleep(0.2)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), self.js("return savedText"))
        text = self.wait(lambda: self.js("return savedText"))
        self.assertNotIn("secret", text)
        r = json.loads(text)
        self.assertEqual((r["annotator"], r["name"], r["key"]),
                         ("K N", "my page", files.key_of(self.texts)))
        self.assertEqual(r["texts"][0], {
            "id": "a b", "length": 10, "checked": False,
            "first": {"spans": [[7, 10, "NAME"]], "answers": {}},
            "spans": [[7, 10, "NAME"]], "answers": {}})

    def test_second_window(self):
        """Work in two windows with the same page is not lost, also when a
        browser does not tell one window about the changes in the other."""
        self.open(["Ann", "Bob", "Carl"])
        one = self.b.current_window_handle
        self.b.switch_to.new_window("tab")
        two = self.b.current_window_handle
        # the clean-up runs from the last line to the first
        self.addCleanup(self.b.switch_to.window, one)
        self.addCleanup(self.b.close)
        self.addCleanup(self.b.switch_to.window, two)
        self.load()
        self.b.switch_to.window(one)
        self.mark(0, "Ann", "Name")
        self.b.switch_to.window(two)
        self.js("document.getElementById('next').click()")
        self.b.switch_to.window(one)
        self.mark(1, "Bob", "Name")
        self.load()
        self.assertEqual([self.now(i)["spans"] for i in range(3)],
                         [[[0, 3, "NAME"]], [[0, 3, "NAME"]], []])
        self.assertEqual(self.place(), [0, 3, ""])
        self.assertIn("3 of 3", self.find("#count").text)

    def test_news_from_a_second_window(self):
        """The page shows what another window has stored."""
        self.open(["Ann", "Bob"])
        self.mark(0, "Ann", "Name")
        self.js("""
            const key = Object.keys(localStorage).find(
                x => x.endsWith("labels 0")).replace("labels 0", "");
            const labels = {spans: [[0, 3, "PLACE"]], answers: {}};
            localStorage.setItem(key + "labels 1", JSON.stringify(labels));
            localStorage.removeItem(key + "labels 0");
            localStorage.setItem(key + "checked 0", "1");
            window.dispatchEvent(new StorageEvent("storage", {
                key: key + "labels 1"}));""")
        self.wait(lambda: "1 of 2" in self.find("#count").text)
        self.assertEqual(self.marks(), ["Bob: PLACE"])
        self.assertFalse(self.find("#undo").is_enabled())

    def test_deleted_storage(self):
        """Work on the screen is stored again after the data of the browser
        were deleted."""
        self.open(["Ann", "Bob"])
        self.mark(0, "Ann", "Name")
        self.js("localStorage.clear()")
        self.js("window.dispatchEvent(new Event('focus'))")
        self.mark(1, "Bob", "Name")
        self.load()
        self.assertEqual([self.now(i)["spans"] for i in (0, 1)],
                         [[[0, 3, "NAME"]]] * 2)

    def test_storage_of_its_own(self):
        """The page loads itself again until it has the common storage of
        all windows. Otherwise, work would be lost."""
        self.open(["Ann", "Bob"])
        self.mark(0, "Ann", "Name")
        path = os.path.join(self.folder, "page.html")
        with open(path, encoding="utf-8") as f:
            text = f.read()

        def load(alone):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("<head>", ALONE % alone, 1))
            self.load()

        load(3)
        self.assertEqual(self.marks(), ["Ann: Name"])
        self.mark(1, "Bob", "Name")
        load(0)
        self.assertEqual(self.marks(), ["Ann: Name", "Bob: Name"])
        load(99)        # the page never has the common storage
        self.assertEqual(self.marks(), [])
        self.assertIn("cannot store your work", self.note())
        self.mark(0, "Ann", "PLACE")
        self.assertIn("cannot store your work", self.note())
        load(3)
        self.assertEqual(self.marks(), ["Ann: Name", "Bob: Name"])

    def test_text_is_only_text(self):
        bad = "<img src=x onerror='window.bad=1'></script><script>bad=1"
        self.open([bad], PROJECT.replace("Test", "<i>T</i>"))
        self.assertEqual(self.find(".text").text, bad)
        self.assertEqual(self.find("h1").text, "<i>T</i>")
        self.assertIsNone(self.js("return window.bad || null"))
        self.assertEqual(self.js(
            "return document.querySelectorAll('main img, h1 i').length"), 0)
        self.assertEqual(self.find("#project p").text,
                         "First line second line with <b> and bold")
        self.assertEqual(self.find("#project p b").text, "bold")
        self.assertEqual([x.text for x in self.b.find_elements(
            By.CSS_SELECTOR, "#project li")], ["one", "two"])

    def test_no_connection(self):
        """The browser refuses every request of the page."""
        self.open(["x"])
        blocked = self.b.execute_async_script("""
            const done = arguments[0], out = [];
            document.addEventListener("securitypolicyviolation", e => {
              out.push(e.effectiveDirective);
              if (out.length === 2) done(out.sort());
            });
            const i = document.createElement("img");
            i.src = "http://127.0.0.1:9/x.png"; document.body.append(i);
            fetch("http://127.0.0.1:9/").catch(() => {});""")
        self.assertEqual(blocked, ["connect-src", "img-src"])

    def test_language(self):
        self.open([{"text": "Ann", "spans": [[0, 3, "NAME"]]}],
                  "language = 'ja'\n" + PROJECT + QUESTIONS)
        self.assertEqual(self.find("#save").text, "結果を保存")
        self.assertIn("複数選択可", self.find("#rows").text)
        self.js("document.querySelector('[data-lang=en]').click()")
        self.assertEqual(self.find("#save").text, "Save result")
        self.assertIn("more than one answer", self.find("#rows").text)
        self.load()
        self.assertEqual(self.find("#save").text, "Save result")

    def test_time(self):
        """A pause of more than a minute counts as one minute."""
        self.open(["x"])
        self.js("""
            const base = window.Date.now();
            let clock = 0;
            window.Date.now = () => base + clock;
            for (const pause of [5, 20, 600, 10]) {
              clock += pause * 1000;
              window.dispatchEvent(new Event("scroll"));
            }""")
        with open(self.save(), encoding="utf-8") as f:
            seconds = json.load(f)["seconds"]
        self.assertTrue(95 <= seconds <= 98, seconds)

    def test_browser_without_storage(self):
        self.open(["Ann"])
        self.js("Storage.prototype.setItem = () => { throw new Error(); }")
        self.mark(0, "Ann", "Name")
        self.assertIn("cannot store your work", self.note())
        # the browser asks before it closes the page, but not after saving
        leave = """const e = new Event("beforeunload", {cancelable: true});
                   window.dispatchEvent(e); return e.defaultPrevented;"""
        self.assertTrue(self.js(leave))
        with open(self.save(), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["texts"][0]["spans"],
                             [[0, 3, "NAME"]])
        self.assertFalse(self.js(leave))


if __name__ == "__main__":
    unittest.main()
