# The project file

The project file describes the task of the annotators: the title, the instructions, the labels and the questions. It is a text file in the format [TOML](https://toml.io/). You can write it with any text editor. The two examples are [examples/harmful-en/project.toml](../examples/harmful-en/project.toml) and [examples/names-ja/project.toml](../examples/names-ja/project.toml).

The program checks the project file. If a setting has a wrong name or a wrong value, the program shows what to correct.

## General settings

```toml
title = "Harmful messages"
language = "en"
text_language = "en"
texts_per_page = 20
instructions = """
Read each message as if it had been sent to one person.

- Decide only from the message itself.
- Mark as few words as possible.
"""
```

| Setting | Meaning | Default |
| --- | --- | --- |
| `title` | Title of the page | required |
| `instructions` | Your instructions for the annotators | empty |
| `language` | Language of the buttons, `"en"` or `"ja"`. Annotators can change it on the page. | `"en"` |
| `text_language` | Language of the texts, for example `"ja"`, `"pl"` or `"zh-Hant"`. The browser uses it to choose the right font. | empty |
| `texts_per_page` | Number of texts on one page | `25` |

The text of the instructions can be formatted in the same way as in Markdown:

| In the project file | On the page |
| --- | --- |
| An empty line | Start of a new paragraph |
| `**word**` | Bold word |
| `- ` at the start of a line | Item of a list |
| `1. ` at the start of a line | Item of a numbered list |
| `## ` at the start of a line | Heading |

The page adds a short description of the buttons below your instructions, so you only need to describe the task.

## Passages

Each label for passages is one `[[passages]]` block:

```toml
[[passages]]
code = "PERSON"
name = "Person"
note = "First name, last name or nickname"
color = "#b7791f"

[[passages]]
code = "PLACE"
```

| Setting | Meaning | Default |
| --- | --- | --- |
| `code` | Short code of the label in the data | required |
| `name` | Name of the label on the page | the code |
| `note` | Explanation for the annotators | empty |
| `color` | Color of the label | one of ten colors |

If the codes are enough, one line can replace the blocks: `passages = ["PERSON", "PLACE"]`. This line must stand above the first line with brackets, for example above `[[questions]]`.

The annotators can choose the first ten labels with the number keys. Each passage has one label. Passages cannot overlap.

## Questions

Each question about a whole text is one `[[questions]]` block:

```toml
[[questions]]
code = "harmful"
text = "Is the message harmful to a person?"
choices = [
    {code = 1, name = "Harmful", note = "It insults or threatens a person."},
    {code = 0, name = "Not harmful"},
]

[[questions]]
code = "emotion"
text = "Which emotions does the writer express?"
multiple = true
optional = true
choices = ["joy", "anger", "fear"]
```

| Setting | Meaning | Default |
| --- | --- | --- |
| `code` | Short code of the question. It is the name of the column in the data. | required |
| `text` | The question on the page | the code |
| `choices` | The possible answers, each with `code`, `name` and `note`, or only the codes | required |
| `multiple` | `true` if a text can have more than one answer | `false` |
| `optional` | `true` if a text can stay without an answer | `false` |

An annotator can mark a page as checked only after all questions on it have an answer, except for optional questions.

It is often useful to add an optional question for problems. Annotators can then report a text that cannot be labeled:

```toml
[[questions]]
code = "problem"
text = "Is there a problem with this text?"
optional = true
choices = ["not a sentence", "other language", "unclear"]
```

## Names of the columns

The program expects the columns `id`, `text` and `spans` in the data file. If your columns have other names, add them at the end of the project file:

```toml
[data]
id = "tweet_id"
text = "tweet"
spans = "entities"
```

## Changes during a project

You can change the title, the instructions, the names, the notes and the colors at any time. Make the HTML file again and send it to the annotators. If the annotators save the new file under the old name in the same folder, their work appears in it, because the page recognizes the texts.

Please do not change the codes of labels and answers after the annotation has started. The results contain these codes.
