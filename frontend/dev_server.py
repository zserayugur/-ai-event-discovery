"""Yerel geliştirme sunucusu (Seray): `python3 -m http.server` gibi çalışır ama tarayıcıya
"önbelleğe alma" der. Böylece Safari/Chrome değişen HTML/CSS/JS dosyalarının eskisini göstermez.

Repo kökünden:
    python3 frontend/dev_server.py          # http://localhost:5500/frontend/index.html
    python3 frontend/dev_server.py 8080     # başka port
"""
import functools
import http.server
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo kökü


class NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Expires", "0")
        super().end_headers()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5500
    handler = functools.partial(NoCacheHandler, directory=ROOT)
    with http.server.ThreadingHTTPServer(("", port), handler) as httpd:
        print(f"Site: http://localhost:{port}/frontend/index.html  (önbelleksiz, durdurmak için Ctrl+C)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
