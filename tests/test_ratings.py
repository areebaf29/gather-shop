import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ratings


def test_simulated_ratings_are_stable_and_in_range():
    for code in ["85123A", "20725", "22423", "10001"]:
        r = ratings.rating(code)
        assert 3.5 <= r <= 5.0
        assert r == ratings.rating(code)              # deterministic
        n = ratings.rating_count(code)
        assert 12 <= n <= 480
        s = ratings.stars(code)
        assert len(s) == 5
        assert set(s) <= {"\u2605", "\u2606"}


def test_ratings_vary_across_products():
    codes = [str(20000 + i) for i in range(50)]
    assert len({ratings.rating(c) for c in codes}) > 3
