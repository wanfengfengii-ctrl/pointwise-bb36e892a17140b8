"""Run the two local services for the API runtime manifest.

The version 1 manifest starts this launcher with an argv array. Its verify
and demo arrays run the existing business checks. The readiness request reads
the league seed list and the manual commands in the README use persistent paths.
"""
import argparse
import signal
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from app.court.service import serve_court
from app.draw.service import serve_league


def stop_on_term(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", required=True, choices=["127.0.0.1"])
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, stop_on_term)
    key = "local-league-link"
    with TemporaryDirectory(prefix="xq-league-") as directory:
        folder = Path(directory)
        with serve_court(folder / "court.sqlite", 0, key) as court:
            court_url = f"http://{args.host}:{court.server_port}"
            with serve_league(folder / "league.sqlite", args.port, court_url, key) as league:
                worker = Thread(target=court.serve_forever, name="local-court")
                worker.start()
                try:
                    league.serve_forever()
                finally:
                    court.shutdown()
                    worker.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
