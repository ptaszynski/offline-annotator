"""Agreement of the annotators. The measures use only the results, so the
texts are not needed."""
from __future__ import annotations

from collections import Counter
from itertools import combinations

from .files import Problem

FIRST = "first labels"          # the labels of the data file, as an annotator


# --------------------------------------------------------------- measures

def ratio(a, b):
    return a / b if b else None


def kappa(pairs):
    """Cohen's kappa from {(label of one, label of the other): number}."""
    n = sum(pairs.values())
    if not n:
        return None
    one, two = Counter(), Counter()
    for (a, b), k in pairs.items():
        one[a] += k
        two[b] += k
    same = sum(k for (a, b), k in pairs.items() if a == b) / n
    chance = sum(k * two[x] for x, k in one.items()) / n ** 2
    return (same - chance) / (1 - chance) if chance < 1 else None


def fleiss(units):
    """Fleiss' kappa. A unit is the list of all labels of one text. All texts
    have the same number of labels."""
    if not units:
        return None
    n, m, total, same = len(units), len(units[0]), Counter(), 0
    for labels in units:
        count = Counter(labels)
        total.update(count)
        same += sum(k * (k - 1) for k in count.values())
    same /= n * m * (m - 1)
    chance = sum(k * k for k in total.values()) / (n * m) ** 2
    return (same - chance) / (1 - chance) if chance < 1 else None


def alpha(units):
    """Krippendorff's alpha for labels without an order. The texts can have
    different numbers of labels."""
    total, differ = Counter(), 0
    for labels in units:
        m = len(labels)
        if m > 1:
            count = Counter(labels)
            total.update(count)
            differ += (m * m - sum(k * k for k in count.values())) / (m - 1)
    n = sum(total.values())
    chance = n * n - sum(k * k for k in total.values())
    return 1 - (n - 1) * differ / chance if chance else None


def characters(one, two, length):
    """The number of characters for each pair of labels. A character without
    a mark has the label None."""
    points = sorted({0, length, *(p for x in one + two for p in x[:2])})
    pairs = Counter()
    for s, e in zip(points, points[1:]):
        pairs[tuple(next((x[2] for x in spans if x[0] <= s < x[1]), None)
                    for spans in (one, two))] += e - s
    return pairs


def compare_passages(rows):
    """Two annotators. A row has the passages of one, the passages of the
    other and the length of the text."""
    both = only1 = only2 = place = 0
    pairs = Counter()
    for one, two, length in rows:
        a, b = ({tuple(x) for x in spans} for spans in (one, two))
        both += len(a & b)
        only1 += len(a - b)
        only2 += len(b - a)
        place += len({x[:2] for x in a} & {x[:2] for x in b})
        pairs.update(characters(one, two, length))
    total = 2 * both + only1 + only2
    return {"both": both, "only_first": only1, "only_second": only2,
            "f1": ratio(2 * both, total),
            "f1_without_label": ratio(2 * place, total),
            "kappa_of_characters": kappa(pairs)}


# ----------------------------------------------------------------- report

def variables(results):
    """The questions, and for a question with more than one answer each of
    its answers: {name: function that reads the value from the answers}."""
    out = {}
    for r in results:
        for q in r["questions"]:
            code = q["code"]
            if not q["multiple"]:
                out[code] = lambda x, code=code: x.get(code)
                continue
            for c in q["choices"]:
                out["%s: %s" % (code, c)] = \
                    lambda x, code=code, c=c: c in x.get(code, ())
    return out


def report(results):
    """All values of the report as a dictionary."""
    people, marks, first, length = {}, {}, {}, {}
    for r in results:
        who = r["annotator"]
        p = people.setdefault(who, Counter())
        p["texts"] += len(r["texts"])
        p["seconds"] += r["seconds"]
        begun = any(x["first"]["spans"] or x["first"]["answers"]
                    for x in r["texts"])
        for x in r["texts"]:
            if length.setdefault(x["id"], x["length"]) != x["length"]:
                raise Problem("The id '%s' stands for different texts in the "
                              "results. Give only results that belong to the "
                              "same data file" % x["id"])
            new = {"spans": x["spans"], "answers": x["answers"]}
            changed = new != x["first"]
            if not x["checked"]:
                p["changed on pages that are not checked"] += changed
                continue
            p["checked"] += 1
            p["changed"] += changed
            p.update("label " + s[2] for s in x["spans"])
            marks.setdefault(who, {})[x["id"]] = new
            if begun:
                first.setdefault(who, {})[x["id"]] = x["first"]

    with_passages = any(r["passages"] for r in results)
    read = variables(results)

    def compare(name1, one, name2, two):
        ids = [i for i in one if i in two]
        row = {"pair": [name1, name2], "texts": len(ids)}
        if with_passages:
            row["passages"] = compare_passages(
                [(one[i]["spans"], two[i]["spans"], length[i]) for i in ids])
        for name, value in read.items():
            pairs = Counter((value(one[i]["answers"]), value(
                two[i]["answers"])) for i in ids)
            row.setdefault("questions", {})[name] = {
                "same": ratio(sum(k for (a, b), k in pairs.items()
                                  if a == b), len(ids)),
                "kappa": kappa(pairs)}
        return row

    out = {"annotators": {who: {
        "texts": p.pop("texts"), "checked": p.pop("checked", 0),
        "changed": p.pop("changed", 0),
        "minutes": round(p.pop("seconds") / 60),
        "changed_on_pages_not_checked": p.pop(
            "changed on pages that are not checked", 0),
        "labels": {k[6:]: p[k] for k in sorted(p)}}
        for who, p in sorted(people.items())}}
    out["first_labels"] = [compare(FIRST, first[who], who, marks[who])
                           for who in sorted(first)]
    out["pairs"] = [x for x in (
        compare(a, marks[a], b, marks[b])
        for a, b in combinations(sorted(marks), 2)) if x["texts"]]
    if len(marks) > 1 and read:
        out["all"] = {}
        for name, value in read.items():
            units = {}
            for one in marks.values():
                for i, x in one.items():
                    units.setdefault(i, []).append(value(x["answers"]))
            full = [x for x in units.values() if len(x) == len(marks)]
            out["all"][name] = {
                "annotators": len(marks), "texts_of_all": len(full),
                "fleiss_kappa": fleiss(full),
                "texts_of_two_or_more": sum(len(x) > 1
                                            for x in units.values()),
                "krippendorff_alpha": alpha(units.values())}
    return out


# ------------------------------------------------------------------- text

def table(head, rows):
    """Lines of a table: the first column on the left, numbers on the
    right."""
    rows = [head] + [["-" if x is None else "%.3f" % x
                      if isinstance(x, float) else str(x) for x in row]
                     for row in rows]
    size = [max(len(row[n]) for row in rows) for n in range(len(head))]
    return ["  " + "  ".join(x.ljust(size[n]) if n == 0 else x.rjust(size[n])
                             for n, x in enumerate(row)).rstrip()
            for row in rows]


def comparison(rows, title):
    """The tables for pairs of annotators."""
    lines = []
    if rows and "passages" in rows[0]:
        keys = ("both", "only_first", "only_second", "f1",
                "f1_without_label", "kappa_of_characters")
        lines += ["", title + "passages"] + table(
            ["pair", "texts", "same", "only 1st", "only 2nd", "F1",
             "F1 without label", "kappa of characters"],
            [[" and ".join(x["pair"]), x["texts"],
              *(x["passages"][k] for k in keys)] for x in rows])
    if rows and "questions" in rows[0]:
        lines += ["", title + "questions"] + table(
            ["question", "pair", "texts", "same answer", "Cohen's kappa"],
            [[name, " and ".join(x["pair"]), x["texts"],
              *x["questions"][name].values()]
             for name in rows[0]["questions"] for x in rows])
    return lines


def show(r):
    """The report as text."""
    lines = ["Annotators"] + table(
        ["code", "texts", "checked", "changed", "minutes"],
        [[who, p["texts"], p["checked"], p["changed"], p["minutes"]]
         for who, p in r["annotators"].items()])
    codes = sorted({c for p in r["annotators"].values() for c in p["labels"]})
    if codes:
        lines += ["", "Marked passages"] + table(
            ["code", *codes], [[who, *(p["labels"].get(c, 0) for c in codes)]
                               for who, p in r["annotators"].items()])
    for who, p in r["annotators"].items():
        n = p["changed_on_pages_not_checked"]
        if n:
            lines += ["", "%s changed %d texts on pages that are not marked "
                      "as checked. They are not counted here." % (who, n)]
    lines += comparison(r["first_labels"], "First labels and annotator, ")
    lines += comparison(r["pairs"], "Agreement, ")
    if "all" in r:
        lines += ["", "Agreement of all annotators"] + table(
            ["question", "annotators", "texts of all", "Fleiss' kappa",
             "texts of two or more", "Krippendorff's alpha"],
            [[name, *x.values()] for name, x in r["all"].items()])
    return "\n".join(lines)
