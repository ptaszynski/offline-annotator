"""Joins the results of the annotators: one set of labels for each text."""
from __future__ import annotations

from collections import Counter

from .files import Problem, key_of


def by_text(texts, results):
    """The labels of each annotator for the texts on checked pages, as
    {id: {annotator: {"spans": ..., "answers": ...}}}."""
    known = {t["id"]: t for t in texts}
    marks = {}
    for r in results:
        page = [{"id": x["id"], "text": known.get(x["id"], {}).get("text"),
                 **x["first"]} for x in r["texts"]]
        if key_of(page) != r["key"]:
            raise Problem("%s belongs to other texts than the data file. The "
                          "ids and the texts must be the same as at the time "
                          "of the command make" % r["path"])
        for x in r["texts"]:
            if x["checked"]:
                one = marks.setdefault(x["id"], {})
                if r["annotator"] in one:
                    raise Problem(
                        "%s: another result of the annotator %s contains "
                        "the text '%s' as well. Leave out one of the two "
                        "files" % (r["path"], r["annotator"], x["id"]))
                one[r["annotator"]] = {"spans": x["spans"],
                                       "answers": x["answers"]}
    return marks


def regions(spans):
    """Groups of passages that overlap, as [start, end]."""
    out = []
    for s, e in sorted((x[0], x[1]) for x in spans):
        if out and s < out[-1][1]:
            out[-1][1] = max(e, out[-1][1])
        else:
            out.append([s, e])
    return out


def vote(versions):
    """The version of more than half of the annotators, and whether there is
    one."""
    version, n = Counter(versions).most_common(1)[0]
    return (version, True) if 2 * n > len(versions) else (None, False)


def decide(labels, questions):
    """The labels of the majority. Returns the labels and "all" (the same
    labels from all annotators), "majority" or "open" (no majority)."""
    labels = list(labels)
    same = all(x == labels[0] for x in labels)
    spans, answers, clear = [], {}, True
    for s, e in regions(x for one in labels for x in one["spans"]):
        version, found = vote([tuple(tuple(x) for x in one["spans"]
                                     if s <= x[0] < e) for one in labels])
        spans += [list(x) for x in version or ()]
        clear &= found
    for q in questions:
        code = q["code"]
        if q["multiple"]:
            answer = []
            for c in q["choices"]:
                chosen, found = vote([c["code"] in one["answers"].get(
                    code, ()) for one in labels])
                answer += [c["code"]] if chosen else []
                clear &= found
        else:
            answer, found = vote([one["answers"].get(code) for one in labels])
            clear &= found
        if answer:
            answers[code] = answer
    return ({"spans": spans, "answers": answers},
            "all" if same else "majority" if clear else "open")


def collect(texts, results, project):
    """The rows of the finished data: the fields of the data file with the
    labels of the majority, and the labels of each annotator."""
    names, marks, rows = project["data"], by_text(texts, results), []

    def fields(one):
        out = {names["spans"]: one["spans"]} if project["passages"] else {}
        for q in project["questions"]:
            out[q["code"]] = one["answers"].get(q["code"])
        return out

    for t in texts:
        labels = marks.get(t["id"])
        if not labels:
            continue
        final, decision = decide(labels.values(), project["questions"])
        rows.append({names["id"]: t["id"], **t["row"], **fields(final),
                     "annotators": sorted(labels), "decision": decision,
                     "by_annotator": {who: fields(labels[who])
                                      for who in sorted(labels)}})
    return rows
