# Running an annotation project

This guide describes a typical project, in which two annotators label all texts. A third annotator labels the texts on which the first two disagree. For a check by one person, you need only steps 1, 3 and 4 and the command `collect`.

## 1. Prepare the files

Write the [project file](project-file.md) and prepare the [data file](file-formats.md#the-data-file). Please check three points:

- Each text needs an id that stays the same. The ids are in the result files, so they should not contain names of persons or user names.
- The instructions should contain examples of difficult cases. Constructed examples are the safest choice if the data are confidential.
- An optional question for problems is useful, because annotators can then report texts that cannot be labeled.

Then make the HTML file, open it in a browser, and label one page yourself:

```bash
offline-annotator make data.csv --project project.toml --out texts.html
```

## 2. Start with a test

Let all annotators label the same small sample, for example 50 texts:

```bash
offline-annotator make data.csv --project project.toml --out test.html --shuffle --limit 50
offline-annotator report test_*.json
```

Discuss the texts on which the annotators disagree, improve the instructions, and repeat the test with other texts if necessary. `--shuffle` mixes the texts, so `--limit` selects a random sample. With a word after this option, for example `--shuffle second`, you get another sample.

## 3. Send the HTML files

Send each annotator the HTML file and the guide in [English](guide-for-annotators-en.md) or [Japanese](guide-for-annotators-ja.md). The HTML file contains all texts, so please send it in a way that is safe enough for your data.

- For a large project, `--split 500` makes a number of files with 500 texts each: `texts-1.html`, `texts-2.html` and so on. You can send one file after the other.
- For the calculation of agreement, at least two annotators need the same file.
- Each annotator needs a different code, for example the initials. The code is a part of the name of the result file.

If the data already have labels, the annotators see and correct them. This is often faster than labeling from the start, but the first labels can influence the annotators. With `--blank`, the HTML file does not contain these labels.

## 4. Collect the results

The annotators press "Save result" and send you the saved files. The result files do not contain the texts. If an annotator has saved a result more than once, please keep only the newest file. The program stops if two results of the same annotator contain the same texts.

## 5. Look at the agreement

```bash
offline-annotator report results/*.json
```

The page [Agreement of annotators](agreement.md) explains the values.

## 6. Decide the open texts

```bash
offline-annotator collect data.csv results/*.json --project project.toml \
    --out finished.csv --open open.jsonl
```

With two annotators, all texts with different labels are open, because no version has a majority. The file `open.jsonl` contains these texts. A third annotator can label them without the labels of the first two:

```bash
offline-annotator make open.jsonl --project project.toml --out open.html --blank
```

If you prefer that the third annotator sees the labels on which the first two agree, leave out `--blank`.

Put the result of the third annotator into the folder with the other results, and run `collect` again with all results and the original data file. A text stays open if all three annotators have chosen different labels. In this case, a further annotator is needed, or you can decide the text in a discussion and enter the labels in the finished file.

## 7. Finish the data

After the last run of `collect`, the file after `--out` contains the finished data. The column `decision` shows for each text whether the annotators chose the same labels (`all`), the majority decided (`majority`), or the text is still open (`open`). For all fields, see [the finished data](file-formats.md#the-finished-data).

For a publication, the following information is useful to readers: the number of annotators, the number of texts that two or more annotators labeled, the agreement before the third annotator, and the instructions. The project file contains the instructions and the labels, so you can publish it with the data.
