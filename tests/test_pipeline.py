# import optimization pipeline from pipeline.py
from backend.v2.pipeline import pipeline

# test pipeline
def test_pipeline_lauric_acid():
    assert round(pipeline('CCCCCCCCCCCC(=O)O', 'lauric acid'), 8) == round(3.8754457460944256e-05, 8)