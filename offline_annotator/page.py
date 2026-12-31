"""Makes the HTML file for the annotators."""
from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from importlib import resources

from . import __version__
from .files import key_of


def tint(color, share=0.26):
    """A light version of a color, for the background of a passage."""
    parts = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join("%02x" % round(255 - share * (255 - x))
                         for x in parts)


def policy(page):
    """Rules for the browser (Content Security Policy): the page can run only
    its own script and cannot load or send anything."""
    def allowed(tag):
        return " ".join("'sha256-%s'" % base64.b64encode(hashlib.sha256(
            x.encode("utf-8")).digest()).decode("ascii") for x in re.findall(
                "<%s>(.*?)</%s>" % (tag, tag), page, re.S))
    return ("default-src 'none'; script-src %s; style-src %s; "
            "form-action 'none'; base-uri 'none'" % (
                allowed("script"), allowed("style")))


def make(project, texts, name):
    """The HTML file as a string. `name` is the start of the name of the
    result."""
    page = resources.files(__package__).joinpath("page.html").read_text(
        encoding="utf-8")
    page = page.replace("\r\n", "\n")
    data = {"name": name, "key": key_of(texts), "tool": __version__,
            **{k: project[k] for k in (
                "title", "instructions", "language", "text_language",
                "texts_per_page", "questions")},
            "passages": [{**x, "tint": tint(x["color"])}
                         for x in project["passages"]],
            "texts": [{k: t[k] for k in ("id", "text", "spans", "answers")}
                      for t in texts]}
    data = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    parts = {"POLICY": policy(page),
             "TITLE": html.escape(project["title"]),
             "DATA": data.replace("<", "\\u003c")}
    # one pass, so that a text with the name of a part stays as it is
    return re.sub("%%(POLICY|TITLE|DATA)%%", lambda m: parts[m[1]], page)
