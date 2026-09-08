# import molecular weight and lipophilic tail weight from descriptors
from backend.descriptors import molW, lipoW

# test both weights
def test_molW_ethanol():
    assert round(molW('CCO'), 2) == 46.07

def test_molW_water():
    assert round(molW('O'), 2) == 18.02

def test_lipoW_hexane():
    assert round(lipoW('CCCCCC'), 2) == 86.18