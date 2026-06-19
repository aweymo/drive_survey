import sys
import os
import csv
import heapq
import shutil
from collections import defaultdict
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


def resolve_drive_path(raw_args):
    """Turn the script's positional CLI args into a clean drive path.

    Handles the common /Volumes/Ex 2 problem: if the path contains a space
    and the user forgot to quote it, the shell splits it into multiple
    argv entries (e.g. ['/Volumes/Ex', '2']). Rejoining them with a space
    recovers the original path. Also strips stray quote characters and
    a trailing slash so the same drive is always logged under one
    consistent string.
    """
    drive_path = " ".join(raw_args).strip()
    drive_path = drive_path.strip("'\"")
    drive_path = os.path.expanduser(drive_path)
    if len(drive_path) > 1:
        drive_path = drive_path.rstrip("/")
    return drive_path


def human_readable(num_bytes):
    """Convert a byte count into a human-readable string."""
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} EB"


def format_date(timestamp):
    """Format a Unix timestamp as a readable date/time string."""
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")


def survey_drive(drive_path):
    """Walk the drive once, returning capacity stats, file/folder counts,
    the 10 largest files, the modified-date range across all files, a
    breakdown of file types, and average file size — everything useful
    for getting a feel for what's actually on the drive."""
    total, used, free = shutil.disk_usage(drive_path)

    file_count = 0
    dir_count = 0
    bytes_scanned = 0
    largest_heap = []  # min-heap capped at 10 -> ends up holding the 10 largest

    earliest_file = None  # (mtime, path)
    latest_file = None    # (mtime, path)

    # extension (lowercase, no dot) -> [count, total_size]
    type_stats = defaultdict(lambda: [0, 0])

    for root, dirs, files in os.walk(drive_path, onerror=lambda e: None):
        dirs[:] = [d for d in dirs if not d.startswith(IGNORE_DIR_PREFIXES)]
        dir_count += len(dirs)

        for name in files:
            if name in IGNORE_FILES:
                continue
            full_path = os.path.join(root, name)
            try:
                st = os.stat(full_path)
            except OSError:
                continue

            size = st.st_size
            mtime = st.st_mtime

            file_count += 1
            bytes_scanned += size

            if len(largest_heap) < 10:
                heapq.heappush(largest_heap, (size, full_path))
            elif size > largest_heap[0][0]:
                heapq.heapreplace(largest_heap, (size, full_path))

            if earliest_file is None or mtime < earliest_file[0]:
                earliest_file = (mtime, full_path)
            if latest_file is None or mtime > latest_file[0]:
                latest_file = (mtime, full_path)

            ext = os.path.splitext(name)[1].lower().lstrip(".") or "(no extension)"
            type_stats[ext][0] += 1
            type_stats[ext][1] += size

    largest_sorted = sorted(largest_heap, key=lambda x: x[0], reverse=True)
    top_types = sorted(type_stats.items(), key=lambda kv: kv[1][0], reverse=True)[:5]
    avg_size = bytes_scanned / file_count if file_count else 0

    return {
        "total": total,
        "used": used,
        "free": free,
        "file_count": file_count,
        "dir_count": dir_count,
        "bytes_scanned": bytes_scanned,
        "avg_size": avg_size,
        "largest_files": largest_sorted,
        "earliest_file": earliest_file,
        "latest_file": latest_file,
        "top_types": top_types,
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
    print(f"Folder count   : {stats['dir_count']}")
    print(f"Avg file size  : {human_readable(stats['avg_size'])}")
    print()

    print("Date range (by last-modified time):")
    if stats["earliest_file"] and stats["latest_file"]:
        e_time, e_path = stats["earliest_file"]
        l_time, l_path = stats["latest_file"]
        span_days = (l_time - e_time) / 86400
        print(f"  Earliest : {format_date(e_time)}  —  {e_path}")
        print(f"  Latest   : {format_date(l_time)}  —  {l_path}")
        print(f"  Span     : {span_days:,.0f} days")
    else:
        print("  (no files found)")
    print()

    print("File types (top 5 by count):")
    if stats["top_types"]:
        for ext, (count, size) in stats["top_types"]:
            label = ext if ext == "(no extension)" else f".{ext}"
            print(f"  {label:<16} {count:>6} files   {human_readable(size):>10}")
    else:
        print("  (no files found)")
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
        "folder_count",
        "avg_file_size_bytes",
        "avg_file_size_human",
        "earliest_file_date",
        "earliest_file_path",
        "latest_file_date",
        "latest_file_path",
        "date_range_days",
        "top_file_types",
        "top_10_largest_files",
    ]

    largest_str = " | ".join(
        f"{human_readable(size)} :: {path}" for size, path in stats["largest_files"]
    )

    types_str = " | ".join(
        f"{ext}: {count} files, {human_readable(size)}"
        for ext, (count, size) in stats["top_types"]
    )

    if stats["earliest_file"] and stats["latest_file"]:
        e_time, e_path = stats["earliest_file"]
        l_time, l_path = stats["latest_file"]
        earliest_date = format_date(e_time)
        latest_date = format_date(l_time)
        date_range_days = f"{(l_time - e_time) / 86400:.0f}"
    else:
        e_path = l_path = ""
        earliest_date = latest_date = ""
        date_range_days = ""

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
        "folder_count": stats["dir_count"],
        "avg_file_size_bytes": f"{stats['avg_size']:.0f}",
        "avg_file_size_human": human_readable(stats["avg_size"]),
        "earliest_file_date": earliest_date,
        "earliest_file_path": e_path,
        "latest_file_date": latest_date,
        "latest_file_path": l_path,
        "date_range_days": date_range_days,
        "top_file_types": types_str,
        "top_10_largest_files": largest_str,
    }

    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    print(f"Logged this survey to: {CSV_PATH}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python script.py <drive_path>")
        print("Example: python script.py /Volumes/Archives")
        print('If the drive name has a space in it, quote it:')
        print('  python script.py "/Volumes/Ex 2"')
        sys.exit(1)

    drive_path = resolve_drive_path(sys.argv[1:])

    if not os.path.isdir(drive_path):
        print(f"Error: '{drive_path}' is not a valid directory or is not mounted.")
        if " " in drive_path:
            print('Tip: quote paths that contain spaces, e.g. "/Volumes/Ex 2"')
        sys.exit(1)

    stats = survey_drive(drive_path)
    print_report(drive_path, stats)
    write_csv_row(drive_path, stats)


if __name__ == "__main__":
    main()