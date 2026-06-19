import sys
import os
import shutil

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
B_DIR = os.path.join(REPO_ROOT, "B")

IGNORE_FILES = {".DS_Store", ".localized"}
IGNORE_DIR_PREFIXES = (
    ".Spotlight-V100",
    ".Trashes",
    ".fseventsd",
    ".TemporaryItems",
    ".DocumentRevisions-V100",
)


def copy_drive(drive_path):
    drive_name = os.path.basename(os.path.normpath(drive_path))
    dest = os.path.join(B_DIR, drive_name)

    os.makedirs(dest, exist_ok=True)

    print(f"Copying contents of '{drive_path}' to '{dest}' ...")
    print("This may take a while depending on drive size.\n")

    copied = 0
    skipped = 0
    failed = []

    for root, dirs, files in os.walk(drive_path, onerror=lambda e: None):
        dirs[:] = [d for d in dirs if not d.startswith(IGNORE_DIR_PREFIXES)]
        rel = os.path.relpath(root, drive_path)
        target_dir = os.path.join(dest, rel) if rel != "." else dest
        os.makedirs(target_dir, exist_ok=True)

        for name in files:
            if name in IGNORE_FILES or name.startswith("._"):
                skipped += 1
                continue
            src_file = os.path.join(root, name)
            dst_file = os.path.join(target_dir, name)
            try:
                shutil.copy2(src_file, dst_file)
                copied += 1
            except (OSError, shutil.Error) as e:
                failed.append((src_file, str(e)))
                skipped += 1

    print(f"Done. Copied {copied} files, skipped {skipped}.")
    if failed:
        print(f"\n{len(failed)} files failed to copy:")
        for src_file, err in failed[:20]:
            print(f"  - {src_file}: {err}")
        if len(failed) > 20:
            print(f"  ... and {len(failed) - 20} more")
    print(f"\nCollected contents are in: {dest}")
    return dest, copied, skipped, failed


def main():
    if len(sys.argv) != 2:
        print("Usage: python script_b.py <drive_path>")
        print("Example: python script_b.py /Volumes/Archives")
        sys.exit(1)

    drive_path = sys.argv[1]

    if not os.path.isdir(drive_path):
        print(f"Error: '{drive_path}' is not a valid directory or is not mounted.")
        sys.exit(1)

    copy_drive(drive_path)


if __name__ == "__main__":
    main()
