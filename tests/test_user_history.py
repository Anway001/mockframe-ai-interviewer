from src.services import database


def test_interview_history_is_scoped_by_user(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "history.db")
    database.init_db()
    report = {"overall_score": 77}
    database.save_interview("Maya", "Backend Developer", "Text", report, [], "maya@example.com")
    database.save_interview("Alex", "Data Engineer", "Text", {"overall_score": 81}, [], "alex@example.com")

    maya_history = database.list_interviews(user_email="maya@example.com")
    assert len(maya_history) == 1
    assert maya_history[0]["candidate_name"] == "Maya"
    assert database.list_interviews(user_email="unknown@example.com") == []
