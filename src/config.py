"""
Configuration constants for MDK2CMake.
"""

from pathlib import Path

# Application info
APP_NAME = "MDK2CMake"
APP_VERSION = "1.0.0"

# Default values
DEFAULT_C_STANDARD = 11
DEFAULT_HEAP_SIZE = 0x200  # 512 bytes
DEFAULT_STACK_SIZE = 0x400  # 1KB

# API defaults
DEFAULT_OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"
DEFAULT_ANTHROPIC_ENDPOINT = "https://api.anthropic.com/v1/messages"
DEFAULT_OPENAI_MODEL = "gpt-4o"
DEFAULT_ANTHROPIC_MODEL = "claude-3-5-sonnet-20241022"

# File patterns
DRIVER_PATTERNS = [
    "Drivers/",
    "drivers/",
    "HAL_Driver",
    "hal_driver",
    "CMSIS/",
    "cmsis/",
    "Middlewares/",
    "middlewares/",
    "system_stm32",
]

# CPU flags mapping
CPU_FLAGS_MAP = {
    "Cortex-M0": "-mcpu=cortex-m0",
    "Cortex-M0+": "-mcpu=cortex-m0plus",
    "Cortex-M3": "-mcpu=cortex-m3",
    "Cortex-M4": "-mcpu=cortex-m4",
    "Cortex-M7": "-mcpu=cortex-m7",
    "Cortex-M23": "-mcpu=cortex-m23",
    "Cortex-M33": "-mcpu=cortex-m33",
    "Cortex-M55": "-mcpu=cortex-m55",
}

# FPU flags mapping
FPU_FLAGS_MAP = {
    "fpv4-sp-d16": " -mfpu=fpv4-sp-d16 -mfloat-abi=hard",
    "fpv5-sp-d16": " -mfpu=fpv5-sp-d16 -mfloat-abi=hard",
    "fpv5-d16": " -mfpu=fpv5-d16 -mfloat-abi=hard",
}

# Template directory
TEMPLATES_DIR = Path(__file__).parent / "generators" / "templates"
