from backend.names import clean_name, normalize_name


def test_case_variants_give_the_same_key():
    assert normalize_name("AQUA") == normalize_name("Aqua") == normalize_name("aqua") == "aqua"


def test_leading_and_trailing_spaces_are_removed():
    assert normalize_name("  Cetearyl Alcohol  ") == "cetearyl alcohol"


def test_non_breaking_space_counts_as_a_space():
    assert normalize_name("CITRUS GLAUCA FRUIT\xa0POWDER\xa0") == "citrus glauca fruit powder"


def test_repeated_inner_spaces_collapse_to_one():
    assert normalize_name("cetearyl   \t alcohol") == "cetearyl alcohol"


def test_empty_string_stays_empty():
    assert normalize_name("") == ""
    assert normalize_name("   ") == ""


def test_normalizing_twice_changes_nothing():
    for text in ["  AQUA\xa0", "Cetearyl   Alcohol", "PEG-100 Stearate", "", "ＡＱＵＡ"]:
        once = normalize_name(text)
        assert normalize_name(once) == once


def test_clean_name_keeps_the_casing():
    assert clean_name("  Cetearyl\xa0\xa0Alcohol ") == "Cetearyl Alcohol"
