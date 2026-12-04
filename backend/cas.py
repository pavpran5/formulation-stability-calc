import re

CAS_FORMAT = re.compile(r"^\d{2,7}-\d{2}-\d$")


# a CAS number as typed, minus surrounding whitespace (nothing else is changed)
def normalize_cas(text):
    return text.strip()


# which check fails: None if the CAS number is valid, otherwise "format" or "check digit"
# check digit: weight the digits before the last one 1, 2, 3, ... from the right, sum, mod 10
def cas_problem(text):
    cas = normalize_cas(text)
    if not CAS_FORMAT.match(cas):
        return "format"
    digits = cas.replace("-", "")
    body, check = digits[:-1], int(digits[-1])
    total = 0
    for weight, digit in enumerate(reversed(body), start=1):
        total += weight * int(digit)
    if total % 10 != check:
        return "check digit"
    return None


def is_valid_cas(text):
    return cas_problem(text) is None


def cas_to_smiles(cas):
    """Placeholder until the CAS lookup task: always returns None, so CAS entries come back "not found"."""
    return None
