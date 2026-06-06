from pipeline.source_verifier import SourceVerifier


def test_verifier_passes_trusted_high_confidence_source():
    content = "Claim. [Source: https://www.fda.gov/news | Confidence: 90%]"
    findings = SourceVerifier().verify_content(content)
    assert findings[0]["status"] == "pass"


def test_verifier_fails_missing_source_tags():
    findings = SourceVerifier().verify_content("Claim without source")
    assert findings[0]["status"] == "fail"
