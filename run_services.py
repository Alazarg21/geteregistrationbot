
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

processes = []
stopping = False


def stop_services(signum=None, frame=None):
    global stopping

    if stopping:
        return

    stopping = True
    print("Stopping GETE services...", flush=True)

    for process in processes:
        if process.poll() is None:
            process.terminate()

    for process in processes:
        if process.poll() is None:
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()


def main():
    port = os.getenv("PORT", "8000")

    env = os.environ.copy()

    bot_command = [
        sys.executable,
        str(BASE_DIR / "bot.py"),
    ]

    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "main:app",
        "--app-dir",
        str(BASE_DIR / "miniapp" / "backend"),
        "--host",
        "0.0.0.0",
        "--port",
        port,
    ]

    signal.signal(signal.SIGTERM, stop_services)
    signal.signal(signal.SIGINT, stop_services)

    try:
        print("Starting GETE Telegram bot...", flush=True)
        processes.append(
            subprocess.Popen(bot_command, cwd=BASE_DIR, env=env)
        )

        print("Starting GETE API...", flush=True)
        processes.append(
            subprocess.Popen(api_command, cwd=BASE_DIR, env=env)
        )

        print("GETE services started.", flush=True)

        while not stopping:
            for process in processes:
                return_code = process.poll()

                if return_code is not None:
                    print(
                        f"A service stopped with exit code {return_code}.",
                        flush=True,
                    )
                    stop_services()
                    return return_code if return_code != 0 else 1

            time.sleep(2)

    except Exception:
        stop_services()
        raise

    return 0


if __name__ == "__main__":
    sys.exit(main())
