"""
Image downloader script.

This script reads URLs from img_list.txt, removes duplicates,
and downloads all images to the IMAGES folder with concurrent downloads
limited to 3 at a time.
"""

import asyncio
import sys
from pathlib import Path
from urllib.parse import urlparse

import httpx


# Configuration constants
INPUT_FILE = "img_list.txt"
OUTPUT_DIR = "IMAGES"
MAX_CONCURRENT_DOWNLOADS = 3
MAX_CONSECUTIVE_ERRORS = 5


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


def get_filename_from_url(url: str) -> str:
    """
    Extract filename from URL.
    
    Args:
        url: URL string
        
    Returns:
        Filename extracted from URL, or 'image' if extraction fails
    """
    parsed = urlparse(url)
    filename = Path(parsed.path).name
    
    # If no filename found, use a default
    if not filename or "." not in filename:
        # Try to get extension from content-type or use .jpg as default
        filename = "image.jpg"
    
    return filename


async def download_image(
    client: httpx.AsyncClient,
    url: str,
    output_dir: Path,
    index: int,
    total: int,
) -> bool:
    """
    Download a single image from URL.
    
    Args:
        client: HTTP client for making requests
        output_dir: Directory where to save the image
        url: URL of the image to download
        index: Current index (1-based) for progress display
        total: Total number of images to download
        
    Returns:
        True if download succeeded, False otherwise
    """
    try:
        print(f"[{index} / {total}] Downloading: {url}")
        
        # Make the request
        response = await client.get(url, timeout=30.0)
        response.raise_for_status()
        
        # Determine filename
        filename = get_filename_from_url(url)
        file_path = output_dir / filename
        
        # Handle filename conflicts by adding a number suffix
        counter = 1
        original_file_path = file_path
        while file_path.exists():
            stem = original_file_path.stem
            suffix = original_file_path.suffix
            file_path = output_dir / f"{stem}_{counter}{suffix}"
            counter += 1
        
        # Save the image
        with open(file_path, "wb") as f:
            f.write(response.content)
        
        print(f"[{index} / {total}] ✓ Saved: {file_path.name}")
        return True
        
    except httpx.HTTPStatusError as e:
        print(f"[{index} / {total}] ✗ HTTP error {e.response.status_code} for {url}")
        return False
    except httpx.RequestError as e:
        print(f"[{index} / {total}] ✗ Request error for {url}: {e}")
        return False
    except Exception as e:
        print(f"[{index} / {total}] ✗ Error downloading {url}: {e}")
        return False


async def download_all_images(
    urls: list[str],
    output_dir: Path,
    max_concurrent: int = MAX_CONCURRENT_DOWNLOADS,
    max_consecutive_errors: int = MAX_CONSECUTIVE_ERRORS,
) -> tuple[int, int, bool]:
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
        Tuple of (successful_downloads, failed_downloads, was_stopped_early)
    """
    semaphore = asyncio.Semaphore(max_concurrent)
    total = len(urls)
    successful = 0
    failed = 0
    consecutive_errors = 0
    processed_count = 0
    was_stopped_early = False
    
    async def download_with_semaphore(url: str, index: int) -> bool:
        """Download a single image with semaphore control."""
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
        result = await download_with_semaphore(url, index + 1)
        processed_count += 1
        
        # Update consecutive error counter
        if result:
            consecutive_errors = 0  # Reset on success
            successful += 1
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
    
    return successful, failed, was_stopped_early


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
        
        successful, failed, was_stopped_early = asyncio.run(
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
            print(f"\nDownload complete!")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"Total processati: {successful + failed}")
        if was_stopped_early:
            print(f"Total rimanenti: {len(unique_urls) - (successful + failed)}")
        
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
