"""Compares the measures of agreement with three established packages, for 300
random sets of labels. The test is left out if one of them is missing:
    pip install scikit-learn statsmodels krippendorff
    python -m unittest tests.test_measures
"""
import random
import unittest
import warnings
from collections import Counter

from offline_annotator import agreement

try:
    import krippendorff
    import numpy as np
    from sklearn.metrics import cohen_kappa_score
    from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa
except ImportError:
    krippendorff = None


def labels(rnd):
    """Labels of 2 to 6 annotators for 5 to 60 texts. The annotators often
    choose the true label, and otherwise any label."""
    texts, people, kinds = (rnd.randint(5, 60), rnd.randint(2, 6),
                            rnd.randint(2, 5))
    share = rnd.random()
    true = [rnd.randrange(kinds) for _ in range(texts)]
    return [[x if rnd.random() < share else rnd.randrange(kinds)
             for x in true] for _ in range(people)]


@unittest.skipIf(krippendorff is None, "the other packages are not installed")
class Measures(unittest.TestCase):

    def setUp(self):
        warnings.simplefilter("ignore")
        rnd = random.Random(1)
        self.sets = [labels(rnd) for _ in range(300)]
        self.rnd = rnd

    def test_cohen(self):
        for one, two, *_ in self.sets:
            if len({*one, *two}) > 1:
                self.assertAlmostEqual(
                    agreement.kappa(Counter(zip(one, two))),
                    cohen_kappa_score(one, two), 12)

    def test_fleiss(self):
        for people in self.sets:
            texts = [list(x) for x in zip(*people)]
            if len({x for t in texts for x in t}) > 1:
                table, _ = aggregate_raters(np.array(texts))
                self.assertAlmostEqual(agreement.fleiss(texts),
                                       fleiss_kappa(table), 12)

    def test_krippendorff(self):
        for people in self.sets:
            data = np.array(people, float)
            for _ in range(len(people[0])):     # some labels are missing
                data[self.rnd.randrange(data.shape[0]),
                     self.rnd.randrange(data.shape[1])] = np.nan
            texts = [[x for x in t if not np.isnan(x)] for t in data.T]
            if len({x for t in texts if len(t) > 1 for x in t}) > 1:
                self.assertAlmostEqual(
                    agreement.alpha(texts),
                    krippendorff.alpha(reliability_data=data,
                                       level_of_measurement="nominal"), 12)


if __name__ == "__main__":
    unittest.main()
