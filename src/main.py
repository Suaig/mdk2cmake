"""
MDK2CMake - Keil MDK to CMake Converter.

Main entry point for the application.
"""

import sys
from pathlib import Path

# Add src to path for package imports
src_dir = Path(__file__).parent.parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from src.gui.main_window import MainWindow
from src.utils.logger import setup_logger, logger


def main() -> None:
    """Main entry point for the application."""
    # Setup logging
    setup_logger(level=20)  # INFO level

    logger.info("Starting MDK2CMake")

    try:
        # Create and run main window
        app = MainWindow()
        app.run()
    except Exception as e:
        logger.exception("Application error: %s", e)
        sys.exit(1)

    logger.info("MDK2CMake exited")


if __name__ == "__main__":
    main()
