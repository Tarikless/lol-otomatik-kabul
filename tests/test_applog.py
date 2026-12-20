from applog import FileLog


def test_appends_with_time(tmp_path):
    p = tmp_path / "log.txt"
    log = FileLog(p, clock=lambda: "12:00:00")
    log("lock action=10 champ=103 -> 204")
    log("ikinci")
    assert p.read_text(encoding="utf-8").splitlines() == ["12:00:00 lock action=10 champ=103 -> 204", "12:00:00 ikinci"]


def test_big_file_is_started_over(tmp_path):
    p = tmp_path / "log.txt"
    p.write_text("x" * 600_000, encoding="utf-8")
    FileLog(p, clock=lambda: "t")("yeni")
    assert p.read_text(encoding="utf-8") == "t yeni\n"


def test_write_errors_are_ignored(tmp_path):
    FileLog(tmp_path)("klasöre yazılamaz, sessizce geçilir")
