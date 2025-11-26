"""
Application configuration constants.

All tunable parameters for the image downloader are defined here so that
they can be easily adjusted without modifying the main script logic.
"""

from pathlib import Path


# Input / output configuration
INPUT_FILE: str = "img_list.txt"
OUTPUT_DIR: str = "IMAGES"
ERROR_LOG_FILE: str = "download_errors.log"

# Concurrency and retry configuration
MAX_CONCURRENT_DOWNLOADS: int = 3
MAX_CONSECUTIVE_ERRORS: int = 10000
MAX_DOWNLOAD_RETRIES: int = 3

# Image processing configuration
# Maximum allowed size (in pixels) for the longest side of the image.
# If the longest side is smaller than or equal to this value, no resize is applied.
MAX_IMAGE_LONGEST_SIDE: int = 1280


def get_output_directory() -> Path:
    """
    Helper to get the output directory as a Path object.
    """
    return Path(OUTPUT_DIR)


def get_error_log_path() -> Path:
    """
    Helper to get the error log file path as a Path object.
    """
    return Path(ERROR_LOG_FILE)


