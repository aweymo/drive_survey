import sys
import os
import csv
import heapq
import shutil
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
A_DIR = os.path.join(REPO_ROOT, "A")
CSV_PATH = os.path.join(A_DIR, "drive_survey.csv")

# Noise macOS scatters across external volumes — excluded from file counts
IGNORE_FILES = {".DS_Store", ".localized"}
IGNORE_DIR_PREFIXES = (
    ".Spotlight-V100",
    ".Trashes",
    ".fseventsd",
    ".TemporaryItems",
    ".DocumentRevisions-V100",
)


def human_readable(num_bytes):
    """Convert a byte count into a human-readable string."""
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} EB"


def survey_drive(drive_path):
    """Walk the drive once, returning capacity stats, file count, and the
    10 largest files found (as a sorted list of (size, path) tuples)."""
    total, used, free = shutil.disk_usage(drive_path)

    file_count = 0
    largest_heap = []  # min-heap capped at 10 -> ends up holding the 10 largest

    for root, dirs, files in os.walk(drive_path, onerror=lambda e: None):
        dirs[:] = [d for d in dirs if not d.startswith(IGNORE_DIR_PREFIXES)]
        for name in files:
            if name in IGNORE_FILES:
                continue
            full_path = os.path.join(root, name)
            try:
                size = os.path.getsize(full_path)
            except OSError:
                continue
            file_count += 1
            if len(largest_heap) < 10:
                heapq.heappush(largest_heap, (size, full_path))
            elif size > largest_heap[0][0]:
                heapq.heapreplace(largest_heap, (size, full_path))

    largest_sorted = sorted(largest_heap, key=lambda x: x[0], reverse=True)

    return {
        "total": total,
        "used": used,
        "free": free,
        "file_count": file_count,
        "largest_files": largest_sorted,
    }


def print_report(drive_path, stats):
    print("=" * 60)
    print(f" Drive Survey: {drive_path}")
    print("=" * 60)
    print()
    print(f"Total capacity : {human_readable(stats['total'])}")
    print(f"Used space     : {human_readable(stats['used'])}")
    print(f"Free space     : {human_readable(stats['free'])}")
    print(f"Percent used   : {stats['used'] / stats['total'] * 100:.1f}%")
    print(f"File count     : {stats['file_count']}")
    print()
    print("Top 10 largest files:")
    if stats["largest_files"]:
        for size, path in stats["largest_files"]:
            print(f"  {human_readable(size):>12}  {path}")
    else:
        print("  (no files found)")
    print()
    print("=" * 60)


def write_csv_row(drive_path, stats):
    os.makedirs(A_DIR, exist_ok=True)
    file_exists = os.path.isfile(CSV_PATH)

    headers = [
        "timestamp",
        "drive_path",
        "total_capacity_bytes",
        "total_capacity_human",
        "used_bytes",
        "used_human",
        "free_bytes",
        "free_human",
        "percent_used",
        "file_count",
        "top_10_largest_files",
    ]

    largest_str = " | ".join(
        f"{human_readable(size)} :: {path}" for size, path in stats["largest_files"]
    )

    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "drive_path": drive_path,
        "total_capacity_bytes": stats["total"],
        "total_capacity_human": human_readable(stats["total"]),
        "used_bytes": stats["used"],
        "used_human": human_readable(stats["used"]),
        "free_bytes": stats["free"],
        "free_human": human_readable(stats["free"]),
        "percent_used": f"{stats['used'] / stats['total'] * 100:.1f}",
        "file_count": stats["file_count"],
        "top_10_largest_files": largest_str,
    }

    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    print(f"Logged this survey to: {CSV_PATH}")


def main():
    if len(sys.argv) != 2:
        print("Usage: python script.py <drive_path>")
        print("Example: python script.py /Volumes/Archives")
        sys.exit(1)

    drive_path = sys.argv[1]

    if not os.path.isdir(drive_path):
        print(f"Error: '{drive_path}' is not a valid directory or is not mounted.")
        sys.exit(1)

    stats = survey_drive(drive_path)
    print_report(drive_path, stats)
    write_csv_row(drive_path, stats)


if __name__ == "__main__":
    main()
