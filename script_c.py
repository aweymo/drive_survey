import sys
import os
import shutil
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
B_DIR = os.path.join(REPO_ROOT, "B")
C_DIR = os.path.join(REPO_ROOT, "C")

CONSOLIDATED_FOLDER_NAME = "Consolidated"


def resolve_drive_path(raw_args):
    """Turn the script's positional CLI args into a clean drive path.

    Handles the common /Volumes/Ex 2 problem: if the path contains a space
    and the user forgot to quote it, the shell splits it into multiple
    argv entries (e.g. ['/Volumes/Ex', '2']). Rejoining them with a space
    recovers the original path. Also strips stray quote characters and
    a trailing slash so paths stay consistent.
    """
    drive_path = " ".join(raw_args).strip()
    drive_path = drive_path.strip("'\"")
    drive_path = os.path.expanduser(drive_path)
    if len(drive_path) > 1:
        drive_path = drive_path.rstrip("/")
    return drive_path


def gather_b_manifest():
    """Return {relative_path: size_in_bytes} for every file currently in B/."""
    manifest = {}
    for root, dirs, files in os.walk(B_DIR):
        for name in files:
            if name == ".gitkeep":
                continue
            full_path = os.path.join(root, name)
            rel_path = os.path.relpath(full_path, B_DIR)
            try:
                manifest[rel_path] = os.path.getsize(full_path)
            except OSError:
                manifest[rel_path] = None
    return manifest


def copy_b_to_target(target_drive):
    dest_root = os.path.join(target_drive, CONSOLIDATED_FOLDER_NAME)
    os.makedirs(dest_root, exist_ok=True)

    print(f"Copying contents of B/ to '{dest_root}' ...\n")

    copied = 0
    failed = []

    for root, dirs, files in os.walk(B_DIR):
        rel = os.path.relpath(root, B_DIR)
        target_dir = os.path.join(dest_root, rel) if rel != "." else dest_root
        os.makedirs(target_dir, exist_ok=True)

        for name in files:
            if name == ".gitkeep":
                continue
            src_file = os.path.join(root, name)
            dst_file = os.path.join(target_dir, name)
            try:
                shutil.copy2(src_file, dst_file)
                copied += 1
            except (OSError, shutil.Error) as e:
                failed.append((os.path.relpath(src_file, B_DIR), str(e)))

    print(f"Done. Copied {copied} files. {len(failed)} failures during copy.")
    return dest_root, copied, failed


def verify_migration(dest_root, b_manifest):
    """Compare every file recorded in B/ against the destination on the target drive."""
    missing = []
    size_mismatch = []
    verified = []

    for rel_path, b_size in b_manifest.items():
        dest_path = os.path.join(dest_root, rel_path)
        if not os.path.isfile(dest_path):
            missing.append(rel_path)
            continue
        dest_size = os.path.getsize(dest_path)
        if b_size is not None and dest_size != b_size:
            size_mismatch.append((rel_path, b_size, dest_size))
        else:
            verified.append(rel_path)

    return verified, missing, size_mismatch


def write_report(target_drive, dest_root, total_files, verified, missing, size_mismatch, copy_failed):
    os.makedirs(C_DIR, exist_ok=True)
    timestamp = datetime.now()
    report_path = os.path.join(
        C_DIR, f"migration_report_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"
    )

    success = len(missing) == 0 and len(size_mismatch) == 0 and len(copy_failed) == 0

    lines = []
    lines.append(f"# Migration Report — {timestamp.isoformat(timespec='seconds')}")
    lines.append("")
    lines.append("**Source:** `B/` (collected drive contents)")
    lines.append(f"**Target drive:** `{target_drive}`")
    lines.append(f"**Consolidated folder:** `{dest_root}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Total files tracked in B/: **{total_files}**")
    lines.append(f"- Successfully verified on target: **{len(verified)}**")
    lines.append(f"- Missing on target: **{len(missing)}**")
    lines.append(f"- Size mismatches: **{len(size_mismatch)}**")
    lines.append(f"- Copy failures: **{len(copy_failed)}**")
    lines.append("")
    result_line = (
        "## Result: ✅ SUCCESS — all files migrated and verified"
        if success
        else "## Result: ⚠️ INCOMPLETE — see details below"
    )
    lines.append(result_line)
    lines.append("")

    if copy_failed:
        lines.append("## Copy Failures")
        lines.append("")
        for rel_path, err in copy_failed:
            lines.append(f"- `{rel_path}` — {err}")
        lines.append("")

    if missing:
        lines.append("## Missing Files")
        lines.append("")
        for rel_path in missing:
            lines.append(f"- `{rel_path}`")
        lines.append("")

    if size_mismatch:
        lines.append("## Size Mismatches")
        lines.append("")
        lines.append("| File | Source Size (bytes) | Target Size (bytes) |")
        lines.append("|---|---|---|")
        for rel_path, b_size, dest_size in size_mismatch:
            lines.append(f"| `{rel_path}` | {b_size} | {dest_size} |")
        lines.append("")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\nReport written to: {report_path}")
    return report_path, success


def main():
    if len(sys.argv) < 2:
        print("Usage: python script_c.py <target_drive_path>")
        print("Example: python script_c.py /Volumes/ConsolidatedDrive")
        print('If the drive name has a space in it, quote it:')
        print('  python script_c.py "/Volumes/Ex 2"')
        sys.exit(1)

    target_drive = resolve_drive_path(sys.argv[1:])

    if not os.path.isdir(target_drive):
        print(f"Error: '{target_drive}' is not a valid directory or is not mounted.")
        if " " in target_drive:
            print('Tip: quote paths that contain spaces, e.g. "/Volumes/Ex 2"')
        sys.exit(1)

    if not os.path.isdir(B_DIR) or not any(
        f != ".gitkeep" for f in os.listdir(B_DIR)
    ):
        print(f"Error: '{B_DIR}' is empty. Run script_b.py first to collect drive contents.")
        sys.exit(1)

    b_manifest = gather_b_manifest()
    dest_root, copied, copy_failed = copy_b_to_target(target_drive)
    verified, missing, size_mismatch = verify_migration(dest_root, b_manifest)
    report_path, success = write_report(
        target_drive, dest_root, len(b_manifest), verified, missing, size_mismatch, copy_failed
    )

    print()
    if success:
        print("✅ Migration verified successfully. All files accounted for.")
    else:
        print("⚠️ Migration incomplete — see the report for details.")
    print(f"Report: {report_path}")


if __name__ == "__main__":
    main()
