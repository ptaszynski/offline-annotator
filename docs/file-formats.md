# File formats

All files are in UTF-8. Positions of passages are counted in Unicode characters from the start of the text, beginning with 0. They have the same meaning as in Python: `text[start:end]` is the passage. An emoji such as 🎂 can consist of one or more characters.

## The data file

The ending of the file name decides how the program reads the file:

| Ending | Content |
| --- | --- |
| `.txt` | One text in each line. Empty lines are skipped. |
| `.csv`, `.tsv` | A table with the names of the columns in the first row. The cells of a `.csv` file can be separated by commas, semicolons or tabs. |
| `.jsonl` | One JSON object in each line |

The cells of a table can be enclosed in quotation marks, as in the files of spreadsheet programs. If the quotation marks in a `.tsv` file do not follow this form, the program reads them as a part of the texts.

The program uses these columns or fields:

| Name | Content | If it is missing |
| --- | --- | --- |
| `text` | The text | The program stops with a message |
| `id` | A different id for each text | The number of the line or row is used |
| `spans` | Passages with labels | The annotators start without passages |
| code of a question | Answer to this question | The annotators start without an answer |

Other columns are not shown to the annotators. `collect` copies them to the finished data. The first three names can be changed in the [project file](project-file.md#names-of-the-columns).

### Labels that are already in the data

Passages are a list with the start, the end and the label of each passage. The labels must be in the project file. Both of these forms are possible:

```json
{"id": 1, "text": "Ann lives in Oslo.", "spans": [[0, 3, "PERSON"], [13, 17, "PLACE"]], "harmful": 0}
{"id": 2, "text": "Ann lives in Oslo.", "spans": [{"start": 0, "end": 3, "label": "PERSON"}]}
```

In a table, the cell in the column `spans` contains the same list, for example `[[0, 3, "PERSON"]]`. If a question can have more than one answer, a cell contains the answers with semicolons between them, for example `joy;anger`.

### Tables from Excel

Please save the table as "CSV UTF-8". The normal CSV format of Excel uses another encoding, in which Japanese and many other characters can be lost.

## The result file

The button "Save result" saves a JSON file. Its name consists of the name of the HTML file and the code of the annotator, for example `messages_A.json`. This is a part of the file [messages_A.json](../examples/harmful-en/results/messages_A.json) with only one text (the line breaks were added for reading):

```json
{
  "format": "offline-annotator result",
  "version": 1,
  "tool": "1.0.0",
  "name": "messages",
  "key": "58d867956d516e94",
  "annotator": "A",
  "saved": "2026-12-31T15:55:48.784Z",
  "seconds": 187,
  "passages": ["HARM"],
  "questions": [
    {"code": "harmful", "multiple": false, "choices": ["1", "0"]},
    {"code": "emotion", "multiple": true,
     "choices": ["joy", "anger", "dislike", "sadness", "fear", "surprise"]}
  ],
  "texts": [
    {"id": "m04", "length": 51, "checked": true,
     "first": {"spans": [], "answers": {}},
     "spans": [[11, 17, "HARM"]],
     "answers": {"harmful": "1", "emotion": ["anger", "dislike"]}}
  ]
}
```

| Name | Content |
| --- | --- |
| `key` | Calculated from the ids, the texts and the first labels. The program uses it to check that a result belongs to the data. |
| `saved` | Time of saving (UTC) |
| `seconds` | Working time. A pause of more than one minute counts as one minute. |
| `length` | Number of characters of the text |
| `checked` | `true` if the text is on a page that is marked as checked |
| `first` | The labels that were in the data before the annotation |
| `spans`, `answers` | The labels after the annotation |

The result does not contain the texts.

## The finished data

`collect` writes one row for each text that at least one annotator has checked. The ending of the name after `--out` decides the format: `.jsonl`, `.csv` or `.tsv`. The rows contain all columns of the data file. The labels of the majority replace the labels that were in the data before. Three fields are added:

| Name | Content |
| --- | --- |
| `annotators` | Codes of the annotators who have checked the text |
| `decision` | `all`, `majority` or `open`, as described below |
| `by_annotator` | The labels of each annotator. In a table, these labels are in separate columns, for example `harmful_A` and `spans_A`. |

| `decision` | Meaning |
| --- | --- |
| `all` | All annotators have chosen the same labels |
| `majority` | The annotators have chosen different labels, but each label has a majority |
| `open` | For at least one label, no version has a majority |

A majority means more than half of the annotators who have checked the text. The program looks for the majority separately for each question and for each place in the text where passages overlap. If only one annotator has checked a text, the labels of this annotator are used.

In an open text, the parts without a majority stay empty, so the answer or the passage is missing there. The labels of each annotator are still in `by_annotator`.
