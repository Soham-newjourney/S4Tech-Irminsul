"""Execute the repository's training notebook with local Python and NumPy."""

import json
import sys
from pathlib import Path


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Run training with Python 3.12.")
    path = Path(__file__).with_name("train_models.ipynb")
    notebook = json.loads(path.read_text(encoding="utf-8"))
    namespace = {"__name__": "__main__"}
    for index, cell in enumerate(notebook["cells"], start=1):
        if cell["cell_type"] == "code":
            source = "".join(cell["source"])
            exec(compile(source, f"{path.name}:cell-{index}", "exec"), namespace)  # noqa: S102


if __name__ == "__main__":
    main()
