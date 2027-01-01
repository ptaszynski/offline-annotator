# Offline Annotator

Offline Annotator is a tool for the annotation of texts by people. A small Python program writes the texts, the labels and the instructions into one HTML file. The annotators open this file in a browser and work without an installation, an account or an Internet connection.

Annotators can

- mark passages, such as names, and choose a label for each of them,
- answer questions about a whole text, such as "Is the message harmful?",
- correct labels that a program has assigned before.

At the end, each annotator saves a result file. The program then joins the results with the texts, finds the label of the majority, and calculates the agreement of the annotators.

![A page with three messages. The annotator has selected the word "loser" and chooses the label in the menu.](docs/images/messages.png)

The buttons and the instructions for the annotators are available in English and Japanese. The texts can be in any language.

![A page with Japanese sentences. The annotator corrects the label of the name of a dog.](docs/images/names.png)

All texts in the pictures and in the examples are constructed.

## Installation

Offline Annotator needs Python 3.11 or newer. It uses only the standard library of Python.

```bash
pip install git+https://github.com/ptaszynski/offline-annotator
```

Only the person who prepares the project needs this installation. The annotators need a browser on a computer with a mouse or a trackpad.

## Quick start

The repository contains two small examples. These commands use the English one:

```bash
git clone https://github.com/ptaszynski/offline-annotator
cd offline-annotator/examples/harmful-en
```

**1. Make the HTML file.** The project file `project.toml` contains the labels, the questions and the instructions. The table `messages.csv` contains the texts.

```bash
offline-annotator make messages.csv --project project.toml --out messages.html
```

**2. Annotate.** Open `messages.html` in a browser. Label the texts, press "Page is checked" at the end of each page, and press "Save result" at the end. In a real project, you send the HTML file to the annotators, and they send their result files back to you.

**3. Compare the annotators.** The folder `results` contains the results of two constructed annotators.

```bash
offline-annotator report results/messages_A.json results/messages_B.json
```

A part of the output:

```
Agreement, passages
  pair     texts  same  only 1st  only 2nd     F1  F1 without label  kappa of characters
  A and B     12     4         2         1  0.727             0.727                0.781

Agreement, questions
  question              pair  texts  same answer  Cohen's kappa
  harmful            A and B     12        0.917          0.833
  emotion: joy       A and B     12        1.000          1.000
  emotion: anger     A and B     12        0.833          0.571
```

**4. Join the results with the texts.** The file `finished.csv` contains the texts with the labels of the majority and the labels of each annotator. The file `open.csv` contains the texts without a majority, which another annotator can decide.

```bash
offline-annotator collect messages.csv results/messages_A.json results/messages_B.json \
    --project project.toml --out finished.csv --open open.csv
```

## A project of your own

You need two files. The first one is the project file, for example `names.toml`:

```toml
title = "Names in messages"
instructions = "Mark all names. Titles such as **Dr.** are not a part of a name."

[[passages]]
code = "PERSON"
name = "Person"
note = "First name, last name or nickname"

[[passages]]
code = "PLACE"
name = "Place"

[[questions]]
code = "harmful"
text = "Is the message harmful to a person?"
choices = [{code = 1, name = "Harmful"}, {code = 0, name = "Not harmful"}]
```

A project can have only `passages`, only `questions`, or both. The second file contains the texts. It can be a table (`.csv` or `.tsv`) with the column `text`, a `.jsonl` file, or a `.txt` file with one text in each line. Labels that are already in the data, for example from a program, appear in the HTML file and can be corrected there.

## Commands

| Command | Purpose |
| --- | --- |
| `offline-annotator make DATA --project FILE.toml --out FILE.html` | Make the HTML file for the annotators |
| `offline-annotator report RESULT ...` | Show the progress and the agreement of the annotators |
| `offline-annotator collect DATA RESULT ... --project FILE.toml --out FILE` | Join the results with the texts |

`make` has four options:

| Option | Purpose |
| --- | --- |
| `--blank` | Leave out the labels that are already in the data |
| `--shuffle [WORD]` | Mix the texts. The order is always the same for the same word. |
| `--limit N` | Use only the first N texts (after `--shuffle`), for example for a test |
| `--split N` | Make a number of HTML files with N texts each |

`offline-annotator COMMAND --help` shows all options of a command.

## Documentation

- [Running an annotation project](docs/running-a-project.md): the steps from the first test to the finished data
- [The project file](docs/project-file.md): all settings for labels, questions and instructions
- [File formats](docs/file-formats.md): the data file, the result file and the finished data
- [Agreement of annotators](docs/agreement.md): the measures in the report, with formulas and references
- Guide for annotators in [English](docs/guide-for-annotators-en.md) and [Japanese](docs/guide-for-annotators-ja.md)
- [Development](docs/development.md): structure of the program, tests, and how to add a language

## Privacy

The HTML file contains the texts, so please protect it in the same way as the texts. The file cannot load or send anything, because its [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP) forbids all connections. The annotation takes place only in the browser of the annotator.

The browser stores the positions and the labels, but not the texts. A result file contains the positions and the labels, the ids and the lengths of the texts, the code of the annotator and the working time. It does not contain the texts. Please use ids that do not reveal anything about a person.

## Limits

- Passages cannot overlap.
- The page was made for computers. Tablets and phones are not supported.
- The work is stored in one browser on one computer. A saved result can be opened on another computer.

The page was tested in Chrome, Edge, Firefox and Safari. It was also tested with 10,000 texts in one HTML file.

## Citation

If you use Offline Annotator in your research, please cite it as described in [CITATION.cff](CITATION.cff):

> Michal Ptaszynski (2027). *Offline Annotator* (version 1.0.0) [computer software]. Zenodo. https://doi.org/10.5281/zenodo.25857695

This DOI stands for all versions and leads to the page of the newest version. Zenodo lists the DOI of each version on the same page.

## License

[BSD 3-Clause License](LICENSE), Copyright (c) 2026-2027, Michal Ptaszynski
