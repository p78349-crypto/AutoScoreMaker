"""AutoScoreMaker 진입점."""

from datetime import datetime
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui.main_window import run  # noqa: E402


def _setup_logging() -> None:
    app_dir = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
    log_dir = app_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"app_{datetime.now():%Y%m%d}.log"
    fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    handlers: list[logging.Handler] = [logging.FileHandler(log_file, encoding="utf-8")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def main() -> None:
    _setup_logging()
    if "--selftest" in sys.argv or "--selftest-full" in sys.argv:
        from packaging_asm.selftest import run as selftest
        try:
            result = selftest(full="--selftest-full" in sys.argv)
        except Exception:
            logging.exception("자가진단 실패")
            sys.exit(1)
        sys.exit(result)
    run()


if __name__ == "__main__":
    main()
