# import hlb gap formula for test
from backend.v2.score import hlb_gap

# import griffin and davies
from backend.hlb import griffin_hlb ,  davies_hlb

# test hlb gap formula
def test_hlb_gap():
    assert hlb_gap(10 , 4) == 6

# test griffin method hlb calculation for lauric acid
def test_griffin_hlb():
    assert round(griffin_hlb('CCCCCCCCCCCC(=O)O'), 2) == 4.49

# test davies method hlb calculation for lauric acid and sodium lauryl sulfate
def test_davies_hlb():
    assert round(davies_hlb('CCCCCCCCCCCC(=O)O'), 2) == 3.88
    assert round(davies_hlb('CCCCCCCCCCCCOS(=O)(=O)[O-]'), 2) == 40.48





