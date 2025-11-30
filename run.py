#!/usr/bin/env python
"""
Run script for MDK2CMake.

Usage:
    python run.py
"""

import sys
from pathlib import Path

# Add src to path
src_dir = Path(__file__).parent
sys.path.insert(0, str(src_dir))

from src.main import main

if __name__ == "__main__":
    main()
