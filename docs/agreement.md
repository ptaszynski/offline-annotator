# Agreement of annotators

The command `report` shows the progress of the annotators and compares their labels. It needs only the result files, so you can calculate the agreement on a computer without the texts.

```bash
offline-annotator report results/messages_A.json results/messages_B.json --json report.json
```

With `--json`, the program also saves all values in a file. The comparison uses only texts on pages that are marked as checked.

## Progress

| Column | Meaning |
| --- | --- |
| `texts` | Number of texts in the results of the annotator |
| `checked` | Number of texts on checked pages |
| `changed` | Number of checked texts with labels that differ from the first labels in the data. If the data had no labels, this is the number of texts with at least one label. |
| `minutes` | Working time. A pause of more than one minute counts as one minute. |

The table "Marked passages" shows how often each annotator used each label.

## Passages

Two passages are the same if they have the same start, the same end and the same label. For each pair of annotators, the report shows the number of passages that both annotators have marked (`same`). It also shows the number of passages that only one of the two annotators has marked (`only 1st`, `only 2nd`).

### F1

F1 is the main measure for passages. It is calculated from the number of passages of the first annotator ($a$), of the second annotator ($b$), and of both annotators ($c$):

$$F_1 = \frac{2c}{a + b}$$

The value 1 means that all passages are the same. The value 0 means that all passages are different.

Kappa cannot be calculated for whole passages, because there is no defined number of passages that both annotators left without a label. Hripcsak and Rothschild (2005) describe this problem for phrases in texts, and suggest F1 as a measure of agreement for such data.

`F1 without label` compares only the start and the end of the passages. If this value is much higher than F1, the annotators mark the same passages but choose different labels.

### Kappa of characters

F1 counts two passages as different, even if they differ by one character. The kappa of characters shows the agreement on a finer level. Each character has the label of its passage, or "no label" outside of all passages. From these labels, the program calculates Cohen's kappa over all characters of all texts.

## Questions

For each question and each pair of annotators, the report shows the share of texts with the same answer and Cohen's kappa (Cohen, 1960). Kappa is corrected for the cases in which two annotators choose the same answer by chance:

$$\kappa = \frac{p_o - p_e}{1 - p_e}$$

Here, $p_o$ is the share of texts with the same answer. The value $p_e$ is the share that is expected by chance. This share is calculated from the number of times each annotator used each answer.

If a question can have more than one answer, the report treats each possible answer as a separate question with the answers "yes" and "no". For example, `emotion: joy` shows the agreement on joy. If an annotator left an optional question without an answer, "no answer" counts as an answer of its own.

Please look at both values. In the English example, the annotators agree on `emotion: sadness` for 11 of 12 messages. However, kappa is 0, because only one annotator chose this answer, for a single message.

## All annotators

The last table shows the agreement of all annotators on the questions:

- Fleiss' kappa (Fleiss, 1971) for the texts that all annotators have checked,
- Krippendorff's alpha for nominal data (Krippendorff, 2019) for all texts that at least two annotators have checked.

If each annotator has labeled a different part of the texts, only Krippendorff's alpha uses all data.

## First labels

If the data had labels before the annotation, the report also compares these first labels with the labels of each annotator. This shows how good the first labels were. For example, you can check the output of a program in this way.

Annotators who see labels can be influenced by them. If you want labels that do not depend on the program, please make the HTML file with `--blank`.

## Values that cannot be calculated

A dash means that a value cannot be calculated. For kappa and alpha, this happens if all annotators have chosen the same answer for all texts. The agreement that is expected by chance is then 1, so the formula would divide by 0.

## Check of the calculations

The tests of this repository compare the calculations with published examples. In addition, `tests/test_measures.py` compares Cohen's kappa, Fleiss' kappa and Krippendorff's alpha with the packages scikit-learn, statsmodels and krippendorff for 300 random sets of labels. The values are the same.

## References

- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46. https://doi.org/10.1177/001316446002000104
- Fleiss, J. L. (1971). Measuring nominal scale agreement among many raters. *Psychological Bulletin*, 76(5), 378–382. https://doi.org/10.1037/h0031619
- Hripcsak, G., & Rothschild, A. S. (2005). Agreement, the F-measure, and reliability in information retrieval. *Journal of the American Medical Informatics Association*, 12(3), 296–298. https://doi.org/10.1197/jamia.M1733
- Krippendorff, K. (2019). *Content analysis: An introduction to its methodology* (4th ed.). SAGE Publications. https://doi.org/10.4135/9781071878781
