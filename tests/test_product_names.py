"""Display names shown in the shop.

These are the strings a shopper reads on a card, so the tidying rules are worth
pinning: raw stock descriptions are ALL CAPS, repeat words, carry jargon and
trailing filler, and can run long.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import product_images as pi


def test_all_caps_stock_text_becomes_title_case():
    assert pi.simple_name("WHITE HANGING HEART T-LIGHT HOLDER") == "White Hanging Heart Tealight Holder"


def test_jargon_is_spelled_out():
    # "T-LIGHT" is stock shorthand for tealight.
    assert "Tealight" in pi.simple_name("T-LIGHT HOLDER RED")


def test_a_repeated_word_is_collapsed():
    assert pi.simple_name("Bag Bag Red") == "Bag Red"
    assert pi.simple_name("Jumbo Jumbo Bag") == "Jumbo Bag"


def test_trailing_filler_words_are_dropped():
    assert pi.simple_name("REGENCY TEA CUP AND SAUCER SET DESIGN") == "Regency Tea Cup And Saucer Set"
    assert pi.simple_name("paper craft little birdie ASSORTED") == "Paper craft little birdie"


def test_trailing_punctuation_and_spaces_are_dropped():
    assert pi.simple_name("Lunch Bag  Black Skull.") == "Lunch Bag Black Skull"
    assert pi.simple_name("  Red Bag .  ") == "Red Bag"


def test_long_names_keep_the_first_seven_words():
    assert pi.simple_name("one two three four five six eight nine") == "One two three four five six eight"


def test_inner_whitespace_is_collapsed():
    assert "  " not in pi.simple_name("Jumbo  Bag   Red  Retrospot")


def test_blank_input_stays_blank():
    assert pi.simple_name("") == ""
    assert pi.simple_name("   ") == ""


def test_the_first_letter_is_capitalised():
    # "Retrospot" is a stock collection name that the jargon table splits into "Retro Spot".
    assert pi.simple_name("red retrospot lunch bag") == "Red Retro Spot lunch bag"


def test_every_category_has_a_label_and_an_image():
    for key, label, _keywords in pi.CATEGORIES:
        assert pi.category_label(key) == label
        assert os.path.exists(pi.image_path(key)), key


def test_type_label_passes_through_a_known_type():
    assert pi.type_label("lip_gloss") == "lip gloss"


def test_type_label_falls_back_to_the_key_for_an_unknown_type():
    assert pi.type_label("nope_not_a_type") == "nope_not_a_type"
