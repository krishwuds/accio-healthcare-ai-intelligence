from pipeline.prediction_scoreboard import extract_predictions


def test_extract_predictions():
    content = "Prediction: FDA will clear 3 radiology AI tools by month-end."
    assert extract_predictions(content)
