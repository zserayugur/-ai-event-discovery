"""Yerel geliştirme sunucusu (Seray): `python3 -m http.server` gibi çalışır ama tarayıcıya
"önbelleğe alma" der. Böylece Safari/Chrome değişen HTML/CSS/JS dosyalarının eskisini göstermez.

Yalnızca `frontend/` klasörünü, yalnızca bu makineden (127.0.0.1) erişilebilir şekilde
sunar. Eskiden repo kökünü ve tüm ağ arayüzlerini dinliyordu; aynı Wi-Fi'daki başka biri
`/backend/.env` (JWT anahtarı), `/backend/dev.db` (parola hash'leri) ve `/.git` gibi
dosyaları indirebiliyordu.

Repo kökünden:
    python3 frontend/dev_server.py          # http://127.0.0.1:5500/index.html
    python3 frontend/dev_server.py 8080     # başka port
"""
import functools
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))  # yalnızca frontend/


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Expires", "0")
        super().end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5500
    handler = functools.partial(NoCacheHandler, directory=ROOT)
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Site: http://127.0.0.1:{port}/index.html  (önbelleksiz, durdurmak için Ctrl+C)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
