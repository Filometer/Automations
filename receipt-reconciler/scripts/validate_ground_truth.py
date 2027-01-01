"""Check data/ground_truth.json before it is used to score the model.

Usage: python -m scripts.validate_ground_truth [path]
"""

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from app.schemas import GroundTruthRecord


def find_problems(truth_file: Path, samples_dir: Path) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for number, raw in enumerate(json.loads(truth_file.read_text("utf-8")), start=1):
        try:
            record = GroundTruthRecord.model_validate(raw)
        except ValidationError as error:
            for item in error.errors():
                field = ".".join(str(part) for part in item["loc"])
                problems.append(f"record {number}: {field}: {item['msg']}")
            continue
        if record.file_name in seen:
            problems.append(f"record {number}: duplicate file {record.file_name}")
        seen.add(record.file_name)
        if not (samples_dir / record.file_name).is_file():
            problems.append(f"record {number}: missing file {record.file_name}")
    return problems


def main() -> int:
    truth_file = Path(sys.argv[1] if len(sys.argv) > 1 else "data/ground_truth.json")
    if not truth_file.is_file():
        print(f"{truth_file} not found. Copy data/ground_truth.example.json to start.")
        return 1
    problems = find_problems(truth_file, truth_file.parent / "samples")
    print("\n".join(problems) or "Ground truth is valid.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
