"""Simulated star ratings, for display only.

The UCI Online Retail dataset has no customer reviews or ratings. To show how
ratings would look in the shop, each product gets a stable, made-up rating
derived from its stock code. Every rating is labelled "simulated" where it
appears, and ratings are never used to rank, select or validate suggestions -
the recommender works only from real purchase records.
"""
import hashlib


def _hash01(code: str, salt: str) -> float:
    """Deterministic pseudo-random float in [0, 1) for a stock code."""
    h = hashlib.sha256(f"{salt}:{code}".encode("utf-8")).hexdigest()
    return int(h[:12], 16) / float(0xFFFFFFFFFFFF)


def rating(code: str) -> float:
    """Stable simulated rating between 3.5 and 5.0, in 0.1 steps.

    The span is 16 steps, not 15: with 15 no stock code could reach 5.0 and
    stars() never filled the fifth star.
    """
    return round((35 + int(_hash01(str(code), "stars") * 16)) / 10, 1)


def rating_count(code: str) -> int:
    """Stable simulated number of ratings, 12 to 480 inclusive."""
    return 12 + int(_hash01(str(code), "count") * 469)


def stars(code: str) -> str:
    """Five-glyph star string (filled/empty) for the simulated rating."""
    full = int(round(rating(code)))
    return "\u2605" * full + "\u2606" * (5 - full)
