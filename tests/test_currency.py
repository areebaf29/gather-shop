"""Price display: conversion and Indian digit grouping."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import currency


def test_the_rate_is_a_positive_float():
    assert isinstance(currency.GBP_TO_INR, float)
    assert currency.GBP_TO_INR > 0


def test_to_inr_returns_whole_rupees():
    assert currency.to_inr(2.50) == 305
    assert isinstance(currency.to_inr(2.50), int)


def test_to_inr_rounds_to_the_nearest_rupee():
    assert currency.to_inr(1.00) == 122
    assert currency.to_inr(0.01) == 1      # 1.22 rounds down to 1
    assert currency.to_inr(0.005) == 1     # 0.61 rounds up to 1


def test_zero_stays_zero():
    assert currency.to_inr(0.0) == 0
    assert currency.inr_str(0.0) == "\u20b90"


def test_grouping_leaves_three_digit_numbers_alone():
    assert currency._indian_grouping(7) == "7"
    assert currency._indian_grouping(999) == "999"


def test_grouping_uses_indian_digit_groups():
    assert currency._indian_grouping(1000) == "1,000"
    assert currency._indian_grouping(122000) == "1,22,000"
    assert currency._indian_grouping(1234567) == "12,34,567"


def test_inr_str_prefixes_the_rupee_sign():
    assert currency.inr_str(10.00) == "\u20b91,220"
    assert currency.inr_str(1000.00) == "\u20b91,22,000"
