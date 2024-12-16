import os
import sys
import shutil
from pathlib import Path
from parsing import ProjectModel


def main(src: str) -> None:
    trg = Path("/tmp/skels")

    if trg.exists() and trg.is_dir():
        shutil.rmtree(trg)
    trg.mkdir(exist_ok=True)

    pm = ProjectModel(proj_root_path=trg)
    src_path = Path(src)
    pm.file_man.src_paths = [src_path]
    pm.parse_all()
    summary_file = pm.file_man.summary_file_path
    shutil.copy2(summary_file, src_path)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        src_path = sys.argv[1]
    else:
        # Use current working directory if no path is provided
        src_path = os.getcwd()

    main(src_path)
