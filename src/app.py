import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from parsing import ProjectModel
from sources import FileMan


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Process project files.')
    parser.add_argument('dirs', nargs='*', default=[os.getcwd()], help='Directories to process (default: current directory)')
    parser.add_argument(
        '-i',
        '--include',
        nargs='+',
        default=[],
        help="Include files if their path contains any of the given strings (substring match).",
    )
    parser.add_argument(
        '-I',
        '--include-exact',
        nargs='+',
        default=[],
        help="Include files if their full path matches one of the given regular expressions. This performs a full regexp match, as opposed to the simple substring match of '--include'.",
    )
    parser.add_argument('-e', '--exclude', nargs='+', default=[], help="Exclude files if their full path matches one of the given regular expressions.")
    parser.add_argument('-o', '--output', help='Output file name or path (default: same as summary file)')

    args = parser.parse_args()
    return args


def get_args_hash(args: argparse.Namespace) -> str:
    """Create a hash from the arguments."""
    args_dict = vars(args)
    # Create a sorted string representation of the dictionary
    # to handle cases where arguments are not always in the same order.
    sorted_args_str = json.dumps(args_dict, sort_keys=True)
    return hashlib.sha256(sorted_args_str.encode('utf-8')).hexdigest()


def get_output_path(src_path: Path, output_spec: str | None) -> Path:
    """
    Determine the output path based on source path and output specification.

    Args:
        src_path: The source directory path
        output_spec: Output file specification - can be None, filename, or path

    Returns:
        Path object for the target output location
    """
    if not output_spec:
        return src_path

    output_path = Path(output_spec)

    # If just a filename without path components, put in source dir
    if len(output_path.parts) == 1:
        return src_path / output_path

    # If relative path, make it relative to source dir
    if not output_path.is_absolute():
        return src_path / output_path

    # Otherwise use absolute path as-is
    return output_path


def debug() -> None:
    import debugpy

    # Allow other processes to connect to debugpy
    debugpy.listen(("0.0.0.0", 5678))  # Use any available port, here 5678

    # Pause execution until a debugger is attached
    print("Waiting for debugger to attach...")
    debugpy.wait_for_client()
    print("Debugger is attached. Starting execution...")


def main() -> None:
    args = parse_args()

    args_hash = get_args_hash(args)
    trg = Path("/tmp/skels") / args_hash

    if trg.exists() and trg.is_dir():
        shutil.rmtree(trg)
    trg.mkdir(parents=True, exist_ok=True)

    pm = ProjectModel(proj_root_path=trg)
    pm.file_man.src_paths = [Path(d) for d in args.dirs]

    includes = []
    if args.include:
        includes.extend(FileMan.make_substring_match(p) for p in args.include)
    if args.include_exact:
        includes.extend(args.include_exact)

    if not includes:
        includes = ['.*']

    pm.file_man.includes = includes
    pm.file_man.excludes = args.exclude
    # debug()

    pm.parse_all()

    for src_path in pm.file_man.src_paths:
        output_path = get_output_path(src_path, args.output)
        # Create parent directories if needed
        output_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"{pm.file_man.summary_file_path}->{output_path}")
        shutil.copy2(pm.file_man.summary_file_path, output_path)


if __name__ == "__main__":
    main()
