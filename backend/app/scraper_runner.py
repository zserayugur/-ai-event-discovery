import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime
from contextlib import contextmanager


BACKEND_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = BACKEND_DIR / "logs"
LOCK_FILE = LOG_DIR / "scraper_update.lock"

MODULES = [
    ("Biletix", "app.scrapers.biletix_scraper"),
    ("Opera", "app.scrapers.opera_scraper"),
    ("CSO", "app.scrapers.cso_scraper"),
    ("Cankaya API", "app.scrapers.cankaya_scraper"),
    ("Cankaya HTML", "app.scrapers.cankaya_kultur_scraper"),
    ("Geocode", "scripts.geocode_venues"),
    # Yeni etkinliklere kaynak, yaş ve yapay zeka etiketleri (app/services/ai_tags.py)
    ("Etiketler", "scripts.backfill_event_tags"),
]


class ScraperAlreadyRunningError(RuntimeError):
    pass


@contextmanager
def scraper_lock():
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    with LOCK_FILE.open("a+b") as lock_file:
        lock_file.seek(0, os.SEEK_END)

        if lock_file.tell() == 0:
            lock_file.write(b"\0")
            lock_file.flush()

        lock_file.seek(0)

        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(
                    lock_file.fileno(),
                    msvcrt.LK_NBLCK,
                    1,
                )
            except OSError as exc:
                raise ScraperAlreadyRunningError(
                    "Another scraper update is running."
                ) from exc

            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(
                    lock_file.fileno(),
                    msvcrt.LK_UNLCK,
                    1,
                )

        else:
            import fcntl

            try:
                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )
            except BlockingIOError as exc:
                raise ScraperAlreadyRunningError(
                    "Another scraper update is running."
                ) from exc

            try:
                yield
            finally:
                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_UN,
                )


def prepare_database():
    from app.database import Base, engine
    from app.core.schema_upgrade import upgrade_schema
    import app.models

    Base.metadata.create_all(bind=engine)
    return upgrade_schema(engine)


def run_all_scrapers():
    with scraper_lock():
        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        log_path = LOG_DIR / f"update_{timestamp}.log"
        failed_modules = []

        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        print(f"Log: {log_path}", flush=True)

        with log_path.open(
            "w", encoding="utf-8", buffering=1
        ) as log:

            def report(message):
                print(message, flush=True)
                print(message, file=log, flush=True)

            report(
                f"===== UPDATE STARTED {datetime.now()} ====="
            )

            try:
                added_columns = prepare_database()
                report("Database schema ready.")

                if added_columns:
                    report("Added columns: " + ", ".join(added_columns))

            except Exception as exc:
                report(f"Database preparation failed: {exc}")
                raise

            for name, module in MODULES:
                report(f"===== {name} STARTED =====")

                try:
                    subprocess.run(
                        [sys.executable, "-m", module],
                        cwd=BACKEND_DIR,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        check=True,
                    )

                    report(f"===== {name} COMPLETED =====")

                except Exception as exc:
                    failed_modules.append(name)

                    report(f"===== {name} FAILED =====")
                    report(f"Error: {exc}")

            report(
                f"===== UPDATE FINISHED {datetime.now()} ====="
            )

            if failed_modules:
                report(
                    "Failed modules: "
                    + ", ".join(failed_modules)
                )

                raise RuntimeError(
                    "Scraper update completed with errors."
                )

            report("All modules completed successfully.")

        return log_path


def main():
    try:
        run_all_scrapers()
        return 0

    except ScraperAlreadyRunningError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
