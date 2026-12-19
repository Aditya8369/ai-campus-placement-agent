from utils.post_offer_checklist import REQUIRED_DOCUMENTS, evaluate_document_readiness


def test_evaluate_document_readiness():
    partial = evaluate_document_readiness(REQUIRED_DOCUMENTS[:2])
    assert partial["ready"] is False
    assert len(partial["missing"]) == len(REQUIRED_DOCUMENTS) - 2
    assert evaluate_document_readiness(REQUIRED_DOCUMENTS)["ready"] is True
