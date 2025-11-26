"""
Image downloader script.

This script reads URLs from img_list.txt, removes duplicates,
and downloads all images to the IMAGES folder with concurrent downloads
limited to 3 at a time.
"""

import asyncio
import sys
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import httpx
from PIL import Image

from config import (
    ERROR_LOG_FILE,
    INPUT_FILE,
    MAX_CONCURRENT_DOWNLOADS,
    MAX_CONSECUTIVE_ERRORS,
    MAX_DOWNLOAD_RETRIES,
    MAX_IMAGE_LONGEST_SIDE,
    OUTPUT_DIR,
    get_error_log_path,
)


def load_urls_from_file(file_path: str) -> list[str]:
    """
    Load URLs from a text file, one per line.
    
    Args:
        file_path: Path to the file containing URLs
        
    Returns:
        List of URLs (with whitespace stripped)
        
    Raises:
        FileNotFoundError: If the file doesn't exist
    """
    file = Path(file_path)
    if not file.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    with open(file, "r", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip()]
    
    return urls


def remove_duplicate_urls(urls: list[str]) -> list[str]:
    """
    Remove duplicate URLs while preserving order.
    
    Args:
        urls: List of URLs (may contain duplicates)
        
    Returns:
        List of unique URLs in original order
    """
    seen = set()
    unique_urls = []
    
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)
    
    return unique_urls


def create_output_directory(dir_path: str) -> Path:
    """
    Create the output directory if it doesn't exist.
    
    Args:
        dir_path: Path to the directory to create
        
    Returns:
        Path object of the created directory
    """
    output_dir = Path(dir_path)
    output_dir.mkdir(exist_ok=True)
    return output_dir


def log_download_error(url: str, message: str) -> None:
    """
    Append a download error entry to the error log file.
    
    Only the source URL and a short message are stored, never local file paths.
    
    Args:
        url: Source URL of the image that caused the error
        message: Human-readable error message
    """
    log_path = get_error_log_path()
    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(f"URL: {url} - ERROR: {message}\n")


def get_filename_from_url(url: str) -> str:
    """
    Extract filename from URL.
    
    Args:
        url: URL string
        
    Returns:
        Filename extracted from URL, or a default name if extraction fails.
    """
    parsed = urlparse(url)
    filename = Path(parsed.path).name
    
    # If no filename found, use a default
    if not filename:
        filename = "image"
    
    return filename


def get_expected_format_and_filename(filename: str) -> tuple[str, str]:
    """
    Determine expected image format and normalized filename based on extension.
    
    The expected format is derived from the file extension in the URL.
    If the extension is unknown or missing, JPEG is used as default.
    
    Args:
        filename: Original filename (may have any extension or none)
        
    Returns:
        Tuple of (expected_format, normalized_filename)
        - expected_format: String used by Pillow (e.g. 'JPEG', 'PNG')
        - normalized_filename: Filename with normalized extension (e.g. '.jpg', '.png')
    """
    path = Path(filename)
    stem = path.stem or "image"
    ext = path.suffix.lower()
    
    if ext in {".jpg", ".jpeg"}:
        expected_format = "JPEG"
        normalized_ext = ".jpg"
    elif ext == ".png":
        expected_format = "PNG"
        normalized_ext = ".png"
    elif ext == ".webp":
        expected_format = "WEBP"
        normalized_ext = ".webp"
    elif ext == ".gif":
        expected_format = "GIF"
        normalized_ext = ".gif"
    else:
        # Default to JPEG if extension is missing or not recognized as an image
        expected_format = "JPEG"
        normalized_ext = ".jpg"
    
    return expected_format, f"{stem}{normalized_ext}"


def resize_image_max_side(image: Image.Image, max_side: int) -> Image.Image:
    """
    Resize an image so that its longest side is at most max_side pixels.
    
    Aspect ratio is preserved. If the image is already smaller than max_side
    on both dimensions, it is returned unchanged.
    
    Args:
        image: PIL Image instance
        max_side: Maximum size (in pixels) for the longest side
        
    Returns:
        A resized PIL Image instance
    """
    width, height = image.size
    longest_side = max(width, height)
    
    # If the longest side is strictly smaller than max_side, no resize is needed
    if longest_side < max_side:
        return image
    
    scale = max_side / float(longest_side)
    new_width = int(width * scale)
    new_height = int(height * scale)
    
    # Use high-quality resampling for better results
    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


async def download_image(
    client: httpx.AsyncClient,
    url: str,
    output_dir: Path,
    index: int,
    total: int,
) -> tuple[bool, bool]:
    """
    Download a single image from URL.
    
    Args:
        client: HTTP client for making requests
        output_dir: Directory where to save the image
        url: URL of the image to download
        index: Current index (1-based) for progress display
        total: Total number of images to download
        
    Returns:
        Tuple:
            - success: True if download succeeded or was skipped, False otherwise
            - skipped: True if the image was already present and has been skipped
    """
    # Determine base filename and expected image format from URL
    raw_filename = get_filename_from_url(url)
    expected_format, normalized_filename = get_expected_format_and_filename(raw_filename)
    file_path = output_dir / normalized_filename

    # If the image already exists, skip download
    if file_path.exists():
        print(f"[{index} / {total}] ✓ Skipping existing file: {file_path.name} (URL: {url})")
        return True, True

    last_error_message = ""

    # Try to download and process the image up to MAX_DOWNLOAD_RETRIES times
    for attempt in range(1, MAX_DOWNLOAD_RETRIES + 1):
        try:
            print(
                f"[{index} / {total}] Downloading (attempt {attempt}/{MAX_DOWNLOAD_RETRIES}): {url}"
            )

            # Make the request
            response = await client.get(url, timeout=30.0)
            response.raise_for_status()

            # Open image from bytes
            image_bytes = BytesIO(response.content)
            with Image.open(image_bytes) as img:
                # Get actual format reported by Pillow (may be None)
                actual_format = (img.format or "").upper()

                # Resize so that the longest side is at most the configured value
                img = resize_image_max_side(img, MAX_IMAGE_LONGEST_SIDE)

                # If expected format is JPEG, ensure RGB for compatibility
                if expected_format == "JPEG" and img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")

                # If expected format differs from actual, saving in expected_format
                # will convert the image data to the desired format.
                save_kwargs: dict = {}
                if expected_format == "JPEG":
                    save_kwargs["quality"] = 90

                img.save(file_path, format=expected_format, **save_kwargs)

            print(
                f"[{index} / {total}] ✓ Saved ({expected_format}, resized): {file_path.name}"
            )
            return True, False

        except httpx.HTTPStatusError as e:
            last_error_message = f"HTTP error {e.response.status_code}"
        except httpx.RequestError as e:
            last_error_message = f"Request error: {e}"
        except Exception:
            # Generic error without exposing local file path, only the source URL
            last_error_message = "Unexpected error while downloading or processing image"

        # If we are here, an error occurred in this attempt
        if attempt < MAX_DOWNLOAD_RETRIES:
            print(
                f"[{index} / {total}] ✗ {last_error_message} for URL: {url} "
                f"- retrying ({attempt}/{MAX_DOWNLOAD_RETRIES})..."
            )
            continue

        # All attempts failed: log and report final error
        print(
            f"[{index} / {total}] ✗ {last_error_message} for URL: {url} "
            f"- giving up after {MAX_DOWNLOAD_RETRIES} attempts"
        )
        log_download_error(url, last_error_message)
        return False, False


async def download_all_images(
    urls: list[str],
    output_dir: Path,
    max_concurrent: int = MAX_CONCURRENT_DOWNLOADS,
    max_consecutive_errors: int = MAX_CONSECUTIVE_ERRORS,
) -> tuple[int, int, int, bool]:
    """
    Download all images with limited concurrency.
    Stops if more than max_consecutive_errors consecutive errors occur.
    
    Downloads are processed sequentially to correctly track consecutive errors,
    but with up to max_concurrent downloads running simultaneously using a semaphore.
    
    Args:
        urls: List of image URLs to download
        output_dir: Directory where to save images
        max_concurrent: Maximum number of concurrent downloads
        max_consecutive_errors: Maximum consecutive errors before stopping
        
    Returns:
        Tuple of (downloaded_count, failed_count, skipped_count, was_stopped_early)
    """
    semaphore = asyncio.Semaphore(max_concurrent)
    total = len(urls)
    downloaded = 0
    failed = 0
    skipped = 0
    consecutive_errors = 0
    processed_count = 0
    was_stopped_early = False
    
    async def download_with_semaphore(url: str, index: int) -> tuple[bool, bool]:
        """Download a single image with semaphore control.

        Returns:
            Tuple[success, skipped]
        """
        async with semaphore:
            async with httpx.AsyncClient() as client:
                return await download_image(client, url, output_dir, index, total)
    
    # Process downloads sequentially to track consecutive errors in order
    # The semaphore allows up to max_concurrent downloads to run simultaneously
    # but we wait for each one to complete before starting the next to track order
    for index, url in enumerate(urls):
        # Check if we should stop due to too many consecutive errors
        if consecutive_errors >= max_consecutive_errors:
            was_stopped_early = True
            remaining = len(urls) - processed_count
            print(
                f"\n{'=' * 80}\n"
                f"ATTENZIONE: Rilevati {consecutive_errors} errori consecutivi!\n"
                f"Il programma è stato interrotto per evitare ulteriori errori.\n"
                f"Immagini rimanenti: {remaining}\n"
                f"{'=' * 80}"
            )
            break
        
        # Download (semaphore ensures max_concurrent limit, but we process sequentially)
        success, was_skipped = await download_with_semaphore(url, index + 1)
        processed_count += 1
        
        # Update consecutive error counter and counters
        if success:
            consecutive_errors = 0  # Reset on success
            if was_skipped:
                skipped += 1
            else:
                downloaded += 1
        else:
            consecutive_errors += 1
            failed += 1
            
            # Check if we should stop
            if consecutive_errors >= max_consecutive_errors:
                was_stopped_early = True
                remaining = len(urls) - processed_count
                print(
                    f"\n{'=' * 80}\n"
                    f"ATTENZIONE: Rilevati {consecutive_errors} errori consecutivi!\n"
                    f"Il programma è stato interrotto per evitare ulteriori errori.\n"
                    f"Immagini rimanenti: {remaining}\n"
                    f"{'=' * 80}"
                )
                break
    
    return downloaded, failed, skipped, was_stopped_early


def main() -> None:
    """Main function to orchestrate the image download process."""
    try:
        # Load URLs from file
        print(f"Loading URLs from {INPUT_FILE}...")
        urls = load_urls_from_file(INPUT_FILE)
        print(f"Loaded {len(urls)} URLs from file")
        
        # Remove duplicates
        print("Removing duplicate URLs...")
        unique_urls = remove_duplicate_urls(urls)
        duplicates_removed = len(urls) - len(unique_urls)
        if duplicates_removed > 0:
            print(f"Removed {duplicates_removed} duplicate URL(s)")
        print(f"Total unique URLs: {len(unique_urls)}")
        
        # Create output directory
        print(f"Creating output directory: {OUTPUT_DIR}")
        output_dir = create_output_directory(OUTPUT_DIR)
        
        # Download all images
        print(f"\nStarting downloads (max {MAX_CONCURRENT_DOWNLOADS} concurrent)...")
        print("-" * 80)
        
        downloaded, failed, skipped, was_stopped_early = asyncio.run(
            download_all_images(
                unique_urls,
                output_dir,
                MAX_CONCURRENT_DOWNLOADS,
                MAX_CONSECUTIVE_ERRORS,
            )
        )
        
        # Print summary
        print("-" * 80)
        if was_stopped_early:
            print(f"\nDownload interrotto a causa di troppi errori consecutivi!")
        else:
            print(f"\nDownload completo!")
        print(f"Downloaded: {downloaded}")
        print(f"Failed: {failed}")
        print(f"Skipped (already present): {skipped}")
        print(f"Total processed: {downloaded + failed + skipped}")
        if was_stopped_early:
            print(f"Total remaining: {len(unique_urls) - (downloaded + failed + skipped)}")
        
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
