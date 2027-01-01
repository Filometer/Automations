from fastapi.testclient import TestClient

from app import api, db
from app.matching import Decision
from app.schemas import ExtractionResult

client = TestClient(api.app)
RESULT = ExtractionResult(
    document_type="handwritten_receipt",
    vendor_name="Mama Nkechi Provisions",
    amount="17250.00",
    confidence_score=10,
)


def send(name="receipt.jpg"):
    return client.post("/upload-receipt", files={"file": (name, b"image")})


def use_temp_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "ROOT", tmp_path)
    monkeypatch.setattr(api, "UPLOAD_DIR", tmp_path / "uploads")


def test_upload_returns_decision_and_keeps_file(monkeypatch, tmp_path):
    use_temp_folder(monkeypatch, tmp_path)
    monkeypatch.setattr(api, "process", lambda path: (RESULT, Decision(3, ())))
    response = send("../../evil.jpg")
    assert response.status_code == 200
    assert response.json()["order_id"] == 3
    assert len(list((tmp_path / "uploads").iterdir())) == 1


def test_duplicate_is_refused_and_file_removed(monkeypatch, tmp_path):
    use_temp_folder(monkeypatch, tmp_path)

    def duplicate(path):
        raise db.DuplicateReceipt("T1")

    monkeypatch.setattr(api, "process", duplicate)
    assert send().status_code == 409
    assert list((tmp_path / "uploads").iterdir()) == []


def test_wrong_file_type_is_refused():
    assert send("notes.docx").status_code == 415
