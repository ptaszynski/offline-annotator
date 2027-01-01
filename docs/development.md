# Development

## Structure

| File | Content |
| --- | --- |
| `offline_annotator/cli.py` | The commands `make`, `collect` and `report` |
| `offline_annotator/files.py` | Reading and checking of all files, writing of the finished data |
| `offline_annotator/page.py` | Making of the HTML file |
| `offline_annotator/page.html` | The page for the annotators: HTML, style and script in one file |
| `offline_annotator/labels.py` | Joining of the results, decision by majority |
| `offline_annotator/agreement.py` | Measures of agreement, report |
| `tests/` | Tests of the commands, of the page and of the measures |

The program uses only the standard library of Python. The page is written in plain JavaScript and uses only functions of the browser.

To work on the program, install it from a copy of the repository. After that, your changes take effect without a new installation:

```bash
git clone https://github.com/ptaszynski/offline-annotator
cd offline-annotator
pip install -e .
```

## How the HTML file is made

The command `make` replaces three marks in `page.html`:

| Mark | Replaced with |
| --- | --- |
| `%%TITLE%%` | The title of the project |
| `%%DATA%%` | The settings, the texts and the first labels as JSON |
| `%%POLICY%%` | The Content Security Policy |

The policy contains a hash of the script and a hash of the style, so the browser runs only this script. The program calculates both hashes each time. To see a change in `page.html`, you only need to make an HTML file again, for example from the folder `examples/harmful-en`.

The page stores the work of the annotator in the `localStorage` of the browser. The names of the entries start with a key that is calculated from the ids, the texts and the first labels. After a change of the settings, the new HTML file therefore still shows the work that was stored with the old one. In Firefox, this works only if the new file has the same name and is in the same folder, because Firefox has a separate storage for each local file. The comments in `page.html` describe the entries.

Chrome and Edge sometimes open a local file with an empty `localStorage` of its own. In our tests with version 159, this happened in 2 of 700 openings in Chrome and in 18 of 280 openings in Edge. In such a window, annotators do not see their stored work. Their new work is lost when they close the window. For this reason, the page checks at its start whether it finds an entry of an earlier load. If this entry is missing, the page stores a new entry and loads itself again, at most nine times. This also happens when an annotator opens the page for the first time.

## Tests

The tests of the commands use only the standard library:

```bash
python -m unittest tests.test_program
```

The tests of the page need a browser and the package [Selenium](https://www.selenium.dev/):

```bash
pip install selenium
python -m unittest tests.test_browser
BROWSER=firefox python -m unittest tests.test_browser
```

The variable `BROWSER` can be `chrome`, `edge`, `firefox`, `safari` or `webkitgtk`. Safari allows these tests after you have entered `safaridriver --enable` once. Safari does not let a test open local files, so the tests use a small local web server for this browser.

The tests of the measures need three packages that also calculate the agreement of annotators:

```bash
pip install scikit-learn statsmodels krippendorff
python -m unittest tests.test_measures
```

The command `python -m unittest` runs all tests and skips the tests for which a package is missing.

GitHub runs the tests after each change of the branch `main` and for each pull request. The tests of the commands run on Linux and Windows. The tests of the page run in Chrome, Edge, Firefox and Safari. The steps are described in `.github/workflows/tests.yml`.

## Add a language

The buttons of the page can be translated into other languages. For example, these steps add Polish:

1. In `offline_annotator/page.html`, copy the list `en` in `WORDS`, call the copy `pl`, and translate it. Leave the parts in braces, such as `{a}`, as they are, because the page replaces them with numbers or names.
2. In the header of the same file, add the button `<button data-lang="pl" lang="pl">Polski</button>`.
3. In `offline_annotator/files.py`, add `"pl"` to `LANGUAGES`.
4. Run the tests of the commands. They check that all languages have the same entries.

A translation of the [guide for annotators](guide-for-annotators-en.md) is also welcome.

## Release a new version

1. Change the version in `offline_annotator/__init__.py`, in `CITATION.cff` (with the date) and in the section "Citation" of the README. Describe the changes in `CHANGELOG.md`.
2. Push the changes, and wait until all tests pass.
3. Publish the new version on the [page of releases](https://github.com/ptaszynski/offline-annotator/releases), with a tag such as `v1.1.0`.

Zenodo archives each release and assigns a DOI to it. The DOI in the README and in `CITATION.cff` stands for all versions, so it stays the same. Zenodo reads the title, the authors and the license of the release from `CITATION.cff`. This file can name only one license, because Zenodo refuses a list of licenses.

If the format of the result file changes, please raise the number `version` in `page.html`, and extend `read_result` in `files.py` so that it reads the old and the new format. During a project, some annotators can still have an older HTML file.
