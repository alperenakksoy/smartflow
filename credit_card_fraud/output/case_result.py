import json
import os
from pathlib import Path


def save_case_result(result, output_folder="output"):
    output_path = Path(output_folder)
    output_path.mkdir(exist_ok=True)

    # Move old files backward
    existing_files = list(output_path.glob("case_result*.json"))

    numbers = []
    for file in existing_files:
        name = file.stem

        if name == "case_result":
            numbers.append(0)
        elif name.startswith("case_result"):
            try:
                numbers.append(int(name.replace("case_result", "")))
            except ValueError:
                pass

    if numbers:
        for number in sorted(numbers, reverse=True):
            old_name = "case_result.json" if number == 0 else f"case_result{number}.json"
            new_name = f"case_result{number + 1}.json"

            old_file = output_path / old_name
            new_file = output_path / new_name

            if old_file.exists():
                old_file.rename(new_file)

    # Save newest result
    newest_file = output_path / "case_result.json"

    with open(newest_file, "w", encoding="utf-8") as file:
        json.dump(result, file, indent=4)

    print(f"Saved newest case result to: {newest_file}")