"""Bir kullanıcıya yönetici (admin) yetkisi verir veya geri alır (Seray).

Kullanım (backend klasöründe, kullanıcı önce siteden kayıt olmuş olmalı):

    python -m scripts.make_admin seray@example.com          # yönetici yap
    python -m scripts.make_admin seray@example.com --remove  # yetkiyi geri al

Yönetici; POST/PATCH/DELETE /api/events uçlarını kullanabilir.
Değişikliğin etkisi için kullanıcının tekrar giriş yapması gerekmez (yetki her istekte DB'den okunur).
"""
import argparse
import sys

from sqlalchemy import func, select

import app.models  # noqa: F401
from app.core.schema_upgrade import upgrade_schema
from app.database import Base, SessionLocal, engine
from app.models import User


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kullanıcıya yönetici yetkisi ver/al")
    parser.add_argument("email")
    parser.add_argument("--remove", action="store_true", help="yetkiyi geri al")
    args = parser.parse_args(argv)

    Base.metadata.create_all(bind=engine)
    upgrade_schema(engine)

    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(func.lower(User.email) == args.email.strip().lower()))
        if user is None:
            print(f"Kullanıcı bulunamadı: {args.email} (önce siteden kayıt olun)")
            return 1
        user.is_admin = not args.remove
        db.commit()
        durum = "artık yönetici" if user.is_admin else "artık yönetici değil"
        print(f"{user.email} {durum}.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
