
import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from functools import partial

from app.scrapers.biletix_scraper import main as run_biletix
from app.scrapers.cankaya_scraper import main as run_cankaya


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def update_events():
    logger.info("Etkinlik guncelleme basladi.")

    
    for name, scraper in [
         ("Biletix", partial(run_biletix, limit=10)),
         ("Cankaya", run_cankaya),
    ]:

        try:
            logger.info("%s taramasi basladi.", name)
            scraper()
            logger.info("%s taramasi tamamlandi.", name)
        except Exception:
            logger.exception("%s taramasinda hata olustu.", name)

    logger.info("Etkinlik guncelleme tamamlandi.")


def main():
    scheduler = BlockingScheduler(timezone="Europe/Istanbul")

    scheduler.add_job(
        update_events,
        trigger="interval",
        hours=6,
        id="event_refresh",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )

    logger.info("Zamanlayici hazir. Etkinlikler 6 saatte bir guncellenecek.")
    scheduler.start()


if __name__ == "__main__":
    main()
