import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.scraper_runner import (
    run_all_scrapers,
    ScraperAlreadyRunningError,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def update_events():
    logger.info("Etkinlik guncelleme basladi.")

    try:
        log_path = run_all_scrapers()

        logger.info(
            "Etkinlik guncelleme tamamlandi. Log: %s",
            log_path,
        )

    except ScraperAlreadyRunningError:
        logger.warning(
            "Baska bir guncelleme calisiyor. Islem atlandi."
        )

    except Exception:
        logger.exception(
            "Etkinlik guncelleme basarisiz oldu."
        )
        raise


def main():
    scheduler = BlockingScheduler(
        timezone="Europe/Istanbul"
    )

    scheduler.add_job(
        update_events,
        trigger="interval",
        hours=6,
        id="event_refresh",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )

    logger.info(
        "Zamanlayici hazir. Etkinlikler 6 saatte bir guncellenecek."
    )

    scheduler.start()


if __name__ == "__main__":
    main()
