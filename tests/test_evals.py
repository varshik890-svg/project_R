from harness import evals


def test_wilson_bounds():
    lo, hi = evals.wilson(0, 16)
    assert lo == 0 and 0.15 < hi < 0.25


def test_unsupported_figures_flagged():
    known = evals.corpus_numbers()
    assert evals.unsupported("You get Rs 7,77,777 as a grant.", known)
    assert not evals.unsupported("maximum ceiling of Rs.10.0 lakh per unit", known)
