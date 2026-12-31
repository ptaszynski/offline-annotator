"""The commands make, collect and report."""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys
from collections import Counter

from . import __version__
from .agreement import report, show
from .files import (Problem, read_project, read_results, read_texts,
                    write_rows)
from .labels import collect
from .page import make


def save(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def texts_of(n):
    return "%d text%s" % (n, "" if n == 1 else "s")


def expand(names):
    """The files for names such as *.json. The command lines of Windows do not
    replace such names."""
    return [path for name in names
            for path in (sorted(glob.glob(name)) if "*" in name else [])
            or [name]]


def check_out(paths, inputs):
    """Stop before a new file takes the place of a file that is needed."""
    for n, path in enumerate(paths):
        for other in inputs + paths[:n]:
            if os.path.realpath(path) == os.path.realpath(other):
                raise Problem("%s is used twice in this command. Please give "
                              "the new file another name" % path)


def run_make(a):
    project = read_project(a.project)
    texts = read_texts(a.data, project)
    stem, end = os.path.splitext(a.out)
    if end.lower() not in (".html", ".htm"):
        raise Problem("%s: the file must end in .html" % a.out)
    if a.blank:
        for t in texts:
            t["spans"], t["answers"] = [], {}
    if a.shuffle is not None:
        texts.sort(key=lambda t: hashlib.sha256(
            ("%s\n%s" % (a.shuffle, t["id"])).encode("utf-8")).digest())
    texts = texts[:a.limit]
    size = a.split or len(texts)
    parts = [texts[i:i + size] for i in range(0, len(texts), size)]
    for n, part in enumerate(parts, 1):
        path = "%s-%d%s" % (stem, n, end) if a.split else a.out
        name = os.path.splitext(os.path.basename(path))[0]
        save(path, make(project, part, name))
        print("%s: %s, %d with first labels" % (
            path, texts_of(len(part)),
            sum(bool(t["spans"] or t["answers"]) for t in part)))


def run_collect(a):
    project = read_project(a.project)
    texts = read_texts(a.data, project)
    results = read_results(a.results)
    check_out([x for x in (a.out, a.open) if x],
              [a.data, a.project, *a.results])
    rows = collect(texts, results, project)
    if not rows:
        raise Problem("No text is on a page that is marked as checked")
    write_rows(a.out, rows)
    n = Counter(row["decision"] for row in rows)
    print("%s: %d of %s checked" % (a.out, len(rows), texts_of(len(texts))))
    if any(len(row["annotators"]) > 1 for row in rows):
        print("the same labels from all annotators: %d, majority: %d, open: "
              "%d" % (n["all"], n["majority"], n["open"]))
    if a.open:
        rows = [row for row in rows if row["decision"] == "open"]
        write_rows(a.open, rows)
        print("%s: %s without a majority" % (a.open, texts_of(len(rows))))


def run_report(a):
    values = report(read_results(a.results))
    print(show(values))
    if a.json:
        check_out([a.json], a.results)
        save(a.json, json.dumps(values, ensure_ascii=False, indent=1) + "\n")


def number(text):
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def parser():
    ap = argparse.ArgumentParser(
        prog="offline-annotator",
        description="Annotation of texts in one HTML file, without a server.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True, metavar="COMMAND")

    p = sub.add_parser("make", help="make the HTML file for the annotators")
    p.add_argument("data", help="the texts: .txt, .csv, .tsv or .jsonl")
    p.add_argument("--project", required=True, metavar="FILE.toml",
                   help="title, instructions, labels and questions")
    p.add_argument("--out", required=True, metavar="FILE.html")
    p.add_argument("--blank", action="store_true",
                   help="leave out the labels that are in the data")
    p.add_argument("--shuffle", nargs="?", const="1", metavar="WORD",
                   help="mix the texts, another word gives another order")
    p.add_argument("--limit", type=number, metavar="N",
                   help="use only the first N texts (after --shuffle)")
    p.add_argument("--split", type=number, metavar="N",
                   help="make a number of HTML files with N texts each")
    p.set_defaults(run=run_make)

    p = sub.add_parser("collect", help="join the results with the texts")
    p.add_argument("data", help="the same file as for make")
    p.add_argument("results", nargs="+", metavar="result",
                   help="files from the button \"Save result\"")
    p.add_argument("--project", required=True, metavar="FILE.toml")
    p.add_argument("--out", required=True, metavar="FILE",
                   help="the finished data: .jsonl, .csv or .tsv")
    p.add_argument("--open", metavar="FILE",
                   help="the texts without a majority, for another annotator")
    p.set_defaults(run=run_collect)

    p = sub.add_parser("report", help="progress and agreement")
    p.add_argument("results", nargs="+", metavar="result",
                   help="files from the button \"Save result\"")
    p.add_argument("--json", metavar="FILE", help="save the values as JSON")
    p.set_defaults(run=run_report)
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        # a terminal of Windows cannot always show every character
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    a = parser().parse_args(argv)
    if "results" in a:
        a.results = expand(a.results)
    try:
        a.run(a)
    except (Problem, OSError) as e:
        print("offline-annotator: %s" % e, file=sys.stderr)
        return 1
    return 0
