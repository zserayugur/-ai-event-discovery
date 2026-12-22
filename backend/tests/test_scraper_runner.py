import sys
import subprocess

import pytest

from app import scraper_runner as runner


EXPECTED_MODULES = [
    "app.scrapers.biletix_scraper",
    "app.scrapers.opera_scraper",
    "app.scrapers.cso_scraper",
    "app.scrapers.cankaya_scraper",
    "app.scrapers.cankaya_kultur_scraper",
    "scripts.geocode_venues",
    "scripts.backfill_event_tags",
]


@pytest.fixture(autouse=True)
def isolated_runner(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "prepare_database", lambda: [])
    monkeypatch.setattr(runner, "LOG_DIR", tmp_path)
    monkeypatch.setattr(
        runner,
        "LOCK_FILE",
        tmp_path / "test.lock",
    )


def run_child():
    code = """
import sys
from pathlib import Path
from app import scraper_runner as runner

runner.LOG_DIR = Path(sys.argv[1])
runner.LOCK_FILE = runner.LOG_DIR / "test.lock"

try:
    with runner.scraper_lock():
        print("LOCK ACQUIRED")
except runner.ScraperAlreadyRunningError:
    print("LOCK BLOCKED")
    sys.exit(2)
"""

    return subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(runner.LOG_DIR),
        ],
        cwd=runner.BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_concurrent_lock():
    with runner.scraper_lock():
        result = run_child()

        assert result.returncode == 2
        assert "LOCK BLOCKED" in result.stdout


def test_lock_release():
    with runner.scraper_lock():
        pass

    result = run_child()

    assert result.returncode == 0
    assert "LOCK ACQUIRED" in result.stdout


def test_lock_recovery_after_exception():
    with pytest.raises(ValueError):
        with runner.scraper_lock():
            raise ValueError("Simulated failure")

    with runner.scraper_lock():
        pass


def test_module_order():
    actual_modules = [
        module for _, module in runner.MODULES
    ]

    assert actual_modules == EXPECTED_MODULES


def test_successful_update(monkeypatch):
    executed = []

    def fake_run(command, **kwargs):
        executed.append(command[-1])

        assert command[0] == sys.executable
        assert command[1] == "-m"
        assert kwargs["check"] is True
        assert kwargs["cwd"] == runner.BACKEND_DIR
        assert kwargs["env"]["PYTHONUTF8"] == "1"
        assert kwargs["env"]["PYTHONIOENCODING"] == "utf-8"
        assert kwargs["env"]["PYTHONUNBUFFERED"] == "1"
        assert kwargs["stderr"] == subprocess.STDOUT

        kwargs["stdout"].write("Simulated output\n")

        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(
        runner.subprocess,
        "run",
        fake_run,
    )

    log_path = runner.run_all_scrapers()

    assert executed == EXPECTED_MODULES
    assert log_path.is_file()

    content = log_path.read_text(encoding="utf-8")

    assert content.count(" COMPLETED =====") == len(EXPECTED_MODULES)
    assert "Simulated output" in content
    assert "All modules completed successfully." in content


def test_partial_failure_continues(monkeypatch):
    executed = []

    def fake_run(command, **kwargs):
        executed.append(command[-1])

        if command[-1] == "app.scrapers.opera_scraper":
            raise subprocess.CalledProcessError(
                1, command
            )

        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(
        runner.subprocess,
        "run",
        fake_run,
    )

    with pytest.raises(RuntimeError):
        runner.run_all_scrapers()

    assert executed == EXPECTED_MODULES

    logs = list(runner.LOG_DIR.glob("update_*.log"))

    assert len(logs) == 1

    content = logs[0].read_text(encoding="utf-8")

    assert "===== Opera FAILED =====" in content
    assert "===== Geocode COMPLETED =====" in content
    assert "Failed modules: Opera" in content
    assert content.count(" COMPLETED =====") == len(EXPECTED_MODULES) - 1


def test_success_exit_code(monkeypatch):
    monkeypatch.setattr(
        runner,
        "run_all_scrapers",
        lambda: None,
    )

    assert runner.main() == 0


def test_failure_exit_code(monkeypatch):
    def fail():
        raise RuntimeError("Simulated error")

    monkeypatch.setattr(
        runner,
        "run_all_scrapers",
        fail,
    )

    assert runner.main() == 1


def test_lock_conflict_exit_code(monkeypatch):
    def fail():
        raise runner.ScraperAlreadyRunningError(
            "Simulated lock conflict"
        )

    monkeypatch.setattr(
        runner,
        "run_all_scrapers",
        fail,
    )

    assert runner.main() == 2



def test_database_prepared_before_scrapers(monkeypatch):
    executed = []

    def fake_prepare():
        executed.append("migration")
        return ["events.total_seats", "events.available_seats"]

    def fake_run(command, **kwargs):
        executed.append(command[-1])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(runner, "prepare_database", fake_prepare)
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    log_path = runner.run_all_scrapers()

    assert executed == ["migration"] + EXPECTED_MODULES

    content = log_path.read_text(encoding="utf-8")

    assert "Database schema ready." in content
    assert "events.total_seats" in content
    assert "events.available_seats" in content


def test_database_failure_prevents_scrapers(monkeypatch):
    executed = []

    def fake_prepare():
        raise RuntimeError("Simulated migration failure")

    def fake_run(command, **kwargs):
        executed.append(command[-1])

    monkeypatch.setattr(runner, "prepare_database", fake_prepare)
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="Simulated migration failure"):
        runner.run_all_scrapers()

    assert executed == []

    logs = list(runner.LOG_DIR.glob("update_*.log"))

    assert len(logs) == 1
    assert "Database preparation failed" in logs[0].read_text(
        encoding="utf-8"
    )

    with runner.scraper_lock():
        pass
