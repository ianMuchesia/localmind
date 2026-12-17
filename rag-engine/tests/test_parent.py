"""Parent document retrieval: a found runbook is completed, other documents are left alone."""

from rag.parent import whole_documents


def piece(doc_id, text, kind):
    return {"doc_id": doc_id, "text": text, "metadata": {"type": kind}}


CHUNKS = [piece("RUN-014", "maintenance on", "runbook"), piece("RUN-014", "maintenance off", "runbook"),
          piece("INC-012", "forgot to switch off", "incident"), piece("INC-012", "timeline", "incident")]


def test_the_missing_piece_of_a_runbook_is_added():
    found = [("RUN-014", 0.9, "maintenance on"), ("INC-012", 0.8, "timeline")]
    assert whole_documents(found, CHUNKS) == [("RUN-014", 0.9, "maintenance on\n\nmaintenance off"),
                                              ("INC-012", 0.8, "timeline")]


def test_a_runbook_found_twice_is_sent_once_in_document_order():
    found = [("RUN-014", 0.9, "maintenance off"), ("INC-012", 0.8, "timeline"), ("RUN-014", 0.7, "maintenance on")]
    out = whole_documents(found, CHUNKS)
    assert [i for i, *_ in out] == ["RUN-014", "INC-012"]
    assert out[0][2] == "maintenance on\n\nmaintenance off"
