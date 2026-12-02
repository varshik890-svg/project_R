from harness import evals


def test_wilson_bounds():
    lo, hi = evals.wilson(0, 16)
    assert lo == 0 and 0.15 < hi < 0.25


def test_unsupported_figures_flagged():
    known = evals.corpus_numbers()
    assert evals.unsupported("You get Rs 7,77,777 as a grant.", known)
    assert not evals.unsupported("maximum ceiling of Rs.10.0 lakh per unit", known)


def test_topical_metric_rejects_offtopic_number():
    sents = [({(10.0, False)}, {"subsidy", "capital", "micro", "food"}), ({(8.0, True)}, {"tariff", "electricity"})]
    assert evals.unsupported_topical("Interest is 8%.", "What interest rate on Mudra loans?", sents)
    assert not evals.unsupported_topical("₹10 lakh capital subsidy", "What capital subsidy for micro food units?", [({(1000000.0, False)}, {"subsidy", "capital", "micro", "food"})])
