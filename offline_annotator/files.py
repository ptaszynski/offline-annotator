"""Reads and writes the files of the user: project, texts, results, labels."""
from __future__ import annotations

import csv
import difflib
import hashlib
import json
import os
import re
import tomllib
import unicodedata

FORMAT = "offline-annotator result"         # first entry of every result
ADDED = ("annotators", "decision", "by_annotator")      # fields of collect
LANGUAGES = ("en", "ja")        # of the buttons, see WORDS in page.html
SEPARATOR = ";"         # between two answers in one cell of a table
COLORS = ("#b7791f", "#0f4c5c", "#8c2d19", "#5b6b1f", "#6b2d5c",
          "#2f5d9e", "#1f7a5c", "#b0306a", "#5c4033", "#5f6b76")

csv.field_size_limit(2 ** 31 - 1)


class Problem(Exception):
    """A mistake in a file of the user. The message says what to correct."""


# ---------------------------------------------------------------- project

def known(table, names, where):
    """Find settings with a wrong name, for example passage for passages."""
    if not isinstance(table, dict):
        raise Problem("%s: a table with settings is expected here" % where)
    for name in table:
        if name not in names:
            near = difflib.get_close_matches(name, names, 1)
            raise Problem("%s: unknown setting '%s'. %s" % (
                where, name, "Did you mean '%s'?" % near[0] if near else
                "The settings are: %s." % ", ".join(names)))


def setting(table, name, kind, default, where):
    value = table.get(name, default)
    if type(value) is not kind:
        raise Problem("%s: '%s' must be %s" % (where, name, {
            str: "a text in quotation marks", int: "a whole number",
            bool: "true or false", list: "a list", dict: "a table"}[kind]))
    return value


def read_label(raw, where, more=()):
    """A label: only its code, or a table with code, name and note."""
    if type(raw) in (str, int):
        raw = {"code": raw}
    known(raw, ("code", "name", "note", *more), where)
    code = raw.get("code", "")
    if type(code) not in (str, int) or not str(code).strip():
        raise Problem("%s: the code is missing" % where)
    code = str(code)
    if code != code.strip() or SEPARATOR in code or "\n" in code:
        raise Problem("%s: the code '%s' must not contain %s, a line break "
                      "or a space at its start or end" % (
                          where, code, SEPARATOR))
    return {"code": code, "name": setting(raw, "name", str, code, where),
            "note": setting(raw, "note", str, "", where)}


def once(codes, where):
    for code in codes:
        if codes.count(code) > 1:
            raise Problem("%s: '%s' occurs twice" % (where, code))


def read_question(raw, where):
    known(raw, ("code", "text", "choices", "multiple", "optional"), where)
    code = read_label({"code": raw.get("code", "")}, where)["code"]
    q = {"code": code, "text": setting(raw, "text", str, code, where),
         "multiple": setting(raw, "multiple", bool, False, where),
         "optional": setting(raw, "optional", bool, False, where),
         "choices": [read_label(c, "%s, choice %d" % (where, n))
                     for n, c in enumerate(
                         setting(raw, "choices", list, [], where), 1)]}
    if not q["choices"]:
        raise Problem("%s: the list 'choices' is missing" % where)
    once([c["code"] for c in q["choices"]], where)
    return q


def read_project(path):
    """The project file (TOML), with the defaults for missing settings."""
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise Problem("%s is not a correct TOML file: %s" % (path, e))
    known(raw, ("title", "instructions", "language", "text_language",
                "texts_per_page", "passages", "questions", "data"), path)
    p = {"title": setting(raw, "title", str, "", path),
         "instructions": setting(raw, "instructions", str, "", path),
         "language": setting(raw, "language", str, "en", path),
         "text_language": setting(raw, "text_language", str, "", path),
         "texts_per_page": setting(raw, "texts_per_page", int, 25, path),
         "passages": [], "questions": []}
    if not p["title"].strip():
        raise Problem("%s: the 'title' is missing" % path)
    if p["language"] not in LANGUAGES:
        raise Problem("%s: 'language' must be one of: %s" % (
            path, ", ".join('"%s"' % x for x in LANGUAGES)))
    if p["texts_per_page"] < 1:
        raise Problem("%s: 'texts_per_page' must be 1 or more" % path)

    for n, x in enumerate(setting(raw, "passages", list, [], path)):
        where = "%s, label %d of 'passages'" % (path, n + 1)
        label = read_label(x, where, ("color",))
        color = x.get("color") if isinstance(x, dict) else None
        color = COLORS[n % len(COLORS)] if color is None else str(color)
        if not re.fullmatch("#[0-9a-fA-F]{6}", color):
            raise Problem("%s: a 'color' looks like \"#b7791f\"" % where)
        p["passages"].append({**label, "color": color.lower()})
    once([x["code"] for x in p["passages"]], path + ", 'passages'")
    p["questions"] = [read_question(x, "%s, question %d" % (path, n))
                      for n, x in enumerate(
                          setting(raw, "questions", list, [], path), 1)]
    if not p["passages"] and not p["questions"]:
        raise Problem("%s: the project needs 'passages' or 'questions'"
                      % path)

    data = setting(raw, "data", dict, {}, path)
    known(data, ("id", "text", "spans"), path + ", 'data'")
    p["data"] = {k: setting(data, k, str, k, path + ", 'data'")
                 for k in ("id", "text", "spans")}
    names = [*p["data"].values(), *ADDED, *(q["code"] for q in
                                            p["questions"])]
    once(names, path + ", columns of the data and codes of the questions")
    return p


# ------------------------------------------------------------------ texts

def read_table(f, path, column):
    """The rows of a table with a header. A table that a spreadsheet program
    saved can have commas, semicolons or tabs between its cells."""
    first = f.readline()
    f.seek(0)
    signs = "\t" if path.lower().endswith(".tsv") else ",;\t"
    for sign in signs:
        if column in next(csv.reader([first], delimiter=sign), []):
            break
    else:
        raise Problem("%s: the column '%s' with the texts is missing. The "
                      "first row must contain the names of the columns. "
                      "Another name of the column can be set under [data] in "
                      "the project file" % (path, column))
    reader = csv.reader(f, delimiter=sign, strict=True)
    try:
        rows = list(reader)
    except csv.Error:
        if sign != "\t":
            raise Problem("%s: the quotation marks near line %d are not "
                          "correct. A cell that starts with a quotation mark "
                          "must end with one, and a mark inside of it must be "
                          "written twice. Spreadsheet programs save tables in "
                          "this form" % (path, reader.line_num))
        # a table in which quotation marks are normal characters
        f.seek(0)
        rows = list(csv.reader(f, delimiter=sign, quoting=csv.QUOTE_NONE))
    head = rows.pop(0)
    once(head, path + ", first row")
    for n, cells in enumerate(rows, 2):
        if any(cells):
            if len(cells) > len(head):
                raise Problem("%s, row %d: more cells than in the first row"
                              % (path, n))
            cells += [""] * (len(head) - len(cells))
            yield n, n - 1, dict(zip(head, cells))


def read_rows(path, names):
    """Number, default id and fields of each row of a data file."""
    kind = os.path.splitext(path)[1].lower()
    if kind not in (".txt", ".csv", ".tsv", ".jsonl"):
        raise Problem("%s: the data file must end in .txt, .csv, .tsv or "
                      ".jsonl" % path)
    table = kind in (".csv", ".tsv")
    try:
        with open(path, encoding="utf-8-sig",
                  newline="" if table else None) as f:
            if table:
                yield from read_table(f, path, names["text"])
                return
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                if kind == ".txt":
                    yield n, n, {names["text"]: line.rstrip("\n")}
                    continue
                try:
                    row = json.loads(line)
                except ValueError as e:
                    raise Problem("%s, line %d: %s" % (path, n, e))
                if not isinstance(row, dict):
                    raise Problem("%s, line %d: an object in braces is "
                                  "expected" % (path, n))
                yield n, n, row
    except UnicodeDecodeError:
        raise Problem("%s is not in UTF-8. A spreadsheet program can save it "
                      "as \"CSV UTF-8\"" % path)


def read_spans(raw, text, codes):
    """The passages as a sorted list of [start, end, code]."""
    if raw in (None, ""):
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise Problem("the passages are not a list such as "
                          "[[0, 5, \"NAME\"]]")
    if not isinstance(raw, list):
        raise Problem("the passages are not a list")
    spans = []
    for x in raw:
        if isinstance(x, dict):
            x = [x.get("start"), x.get("end"), x.get("label")]
        if not (isinstance(x, list) and len(x) == 3
                and type(x[0]) is type(x[1]) is int
                and type(x[2]) in (str, int)):
            raise Problem("the passage %s is not in the form [start, end, "
                          "label]" % json.dumps(x, ensure_ascii=False))
        s, e, code = x[0], x[1], str(x[2])
        if not 0 <= s < e <= len(text):
            raise Problem("the passage from %d to %d is not inside of the "
                          "text, which has %d characters" % (s, e, len(text)))
        if code not in codes:
            raise Problem("the label '%s' is not in 'passages' of the "
                          "project file" % code)
        spans.append([s, e, code])
    spans.sort()
    for a, b in zip(spans, spans[1:]):
        if b[0] < a[1]:
            raise Problem("the passages from %d to %d and from %d to %d "
                          "overlap" % (*a[:2], *b[:2]))
    return spans


def read_answer(raw, q):
    """The answer to a question: a code, or a list of codes."""
    if raw is None or raw == "" or raw == []:
        return None
    if isinstance(raw, str) and q["multiple"]:
        raw = [x.strip() for x in raw.split(SEPARATOR) if x.strip()]
    given = [str(x) for x in (raw if isinstance(raw, list) else [raw])]
    codes = [c["code"] for c in q["choices"]]
    for x in given:
        if x not in codes:
            raise Problem("'%s' is not an answer to the question '%s'. The "
                          "answers are: %s" % (x, q["code"],
                                               ", ".join(codes)))
    if q["multiple"]:
        return [c for c in codes if c in given]
    if len(given) > 1:
        raise Problem("the question '%s' has more than one answer"
                      % q["code"])
    return given[0]


def read_texts(path, project):
    """The texts of a data file with their first labels."""
    names, texts, seen, wrong = project["data"], [], {}, []
    codes = [x["code"] for x in project["passages"]]
    for n, number, row in read_rows(path, names):
        try:
            text = row.get(names["text"])
            if not isinstance(text, str) or not text.strip():
                raise Problem("the text ('%s') is missing" % names["text"])
            try:
                text.encode("utf-8")
            except UnicodeEncodeError:
                raise Problem("the text contains one half of a character")
            one = row.get(names["id"], number)
            if type(one) not in (str, int) or not str(one).strip():
                raise Problem("the id ('%s') is missing" % names["id"])
            one = str(one).strip()
            if one in seen:
                raise Problem("the id '%s' is also in row %d" % (
                    one, seen[one]))
            seen[one] = n
            spans = read_spans(row.get(names["spans"]), text, codes) \
                if codes else []
            answers = {}
            for q in project["questions"]:
                answer = read_answer(row.get(q["code"]), q)
                if answer is not None:
                    answers[q["code"]] = answer
            texts.append({"id": one, "text": text, "spans": spans,
                          "answers": answers, "row": row})
        except Problem as e:
            wrong.append("%s, row %d: %s" % (path, n, e))
    if wrong:
        more = len(wrong) - 10
        raise Problem("\n".join(wrong[:10] + (
            ["and %d more rows with a mistake" % more] if more > 0 else [])))
    if not texts:
        raise Problem("%s contains no texts" % path)
    return texts


def key_of(texts):
    """The key of an HTML file. It depends on the ids, the texts and the
    first labels, but not on the settings."""
    data = [[t["id"], t["text"], t["spans"], sorted(t["answers"].items())]
            for t in texts]
    data = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- results

def read_result(path):
    """A file that the button "Save result" has written."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            r = json.load(f)
        if r["format"] != FORMAT:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise Problem("%s is not a result. A result is the file that the "
                      "button \"Save result\" saves" % path)
    if r["version"] != 1:
        raise Problem("%s was saved with a newer version. Please install the "
                      "newest version of offline-annotator" % path)
    # a Japanese keyboard can write the same code in wide letters
    r["annotator"] = unicodedata.normalize("NFKC", r["annotator"]).strip()
    r["path"] = path
    return r


def read_results(paths):
    """Results of one or more annotators."""
    results, names, seen = [], {}, {}
    for path in paths:
        r = read_result(path)
        who = names.setdefault(r["annotator"].casefold(), r["annotator"])
        r["annotator"] = who
        if (who, r["key"]) in seen:
            raise Problem("%s and %s are two results of the annotator %s for "
                          "the same texts. Leave out the older file" % (
                              seen[who, r["key"]], path, who))
        seen[who, r["key"]] = path
        results.append(r)
    return results


# ----------------------------------------------------------------- labels

def cell(value):
    """A value in a cell of a table."""
    if value is None:
        return ""
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return SEPARATOR.join(value)
    if isinstance(value, (list, dict, bool)):
        return json.dumps(value, ensure_ascii=False)
    return value


def write_rows(path, rows):
    """Labels as .jsonl, or as a table with one column for each label of an
    annotator. The mark at the start of a table (BOM) is for Excel."""
    kind = os.path.splitext(path)[1].lower()
    if kind not in (".jsonl", ".csv", ".tsv"):
        raise Problem("%s: the file must end in .jsonl, .csv or .tsv" % path)
    if kind == ".jsonl":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return
    flat, head = [], {}
    for row in rows:
        row = dict(row)
        for who, labels in row.pop("by_annotator", {}).items():
            row.update(("%s_%s" % (k, who), v) for k, v in labels.items())
        flat.append(row)
        head.update(dict.fromkeys(row))
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter="\t" if kind == ".tsv" else ",")
        w.writerow(head)
        w.writerows([cell(row.get(k)) for k in head] for row in flat)
