import pytest

from backend.cas import cas_problem, cas_to_smiles, is_valid_cas, normalize_cas


# worked by hand (weights 1, 2, 3, ... from the right, over the digits before the check digit):
#   64-17-5:   7*1 + 1*2 + 4*3 + 6*4 = 45, 45 % 10 = 5
#   56-81-5:   1*1 + 8*2 + 6*3 + 5*4 = 55, 55 % 10 = 5
#   7732-18-5: 8*1 + 1*2 + 2*3 + 3*4 + 7*5 + 7*6 = 105, 105 % 10 = 5
@pytest.mark.parametrize("cas", ["64-17-5", "56-81-5", "7732-18-5"])
def test_valid_cas_numbers(cas):
    assert is_valid_cas(cas)
    assert cas_problem(cas) is None


def test_wrong_check_digit():
    # same digits as 64-17-5, so the sum is 45 and the check digit should be 5, not 6
    assert not is_valid_cas("64-17-6")
    assert cas_problem("64-17-6") == "check digit"


@pytest.mark.parametrize("cas", [
    "64-17-X",          # letter
    "ab-cd-e",          # letters
    "6-17-5",           # first part too short
    "12345678-17-5",    # first part too long
    "64-7-5",           # middle part too short
    "64-17-55",         # check part too long
    "64 -17-5",         # space inside
    "64-17-5 (generic)",  # suffix
    "64-17-5/56-81-5",  # two numbers in one value
    "6417-5",           # missing a dash
    "",
])
def test_bad_format(cas):
    assert not is_valid_cas(cas)
    assert cas_problem(cas) == "format"


def test_surrounding_whitespace_is_stripped():
    assert normalize_cas("  64-17-5\t") == "64-17-5"
    assert is_valid_cas("  64-17-5\n")


def test_cas_to_smiles_is_a_placeholder():
    assert cas_to_smiles("64-17-5") is None
