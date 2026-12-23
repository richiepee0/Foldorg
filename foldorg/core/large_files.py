from __future__ import annotations

import shutil

LARGE_FILE_THRESHOLD_BYTES = 100 * 1024 * 1024
LOW_DISK_SPACE_RATIO = 0.10


def find_large_files(root_folder: str, files: list[dict],
                     threshold_bytes: int = LARGE_FILE_THRESHOLD_BYTES) -> dict:
    """Report large files and the free space on their drive; nothing is modified."""
    large = sorted(
        (record for record in files if record["size_bytes"] >= threshold_bytes),
        key=lambda record: (-record["size_bytes"], record["relative_path"].casefold()),
    )
    try:
        usage = shutil.disk_usage(root_folder)
        free_bytes, disk_bytes = usage.free, usage.total
    except OSError:
        free_bytes, disk_bytes = None, None
    return {
        "files": large,
        "large_file_count": len(large),
        "large_total_bytes": sum(record["size_bytes"] for record in large),
        "threshold_bytes": threshold_bytes,
        "free_bytes": free_bytes,
        "disk_bytes": disk_bytes,
        "low_disk_space": bool(disk_bytes) and free_bytes / disk_bytes < LOW_DISK_SPACE_RATIO,
    }
