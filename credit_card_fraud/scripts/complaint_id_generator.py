from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
COUNTER_FILE = BASE_DIR / "data" / "complaint_counter.txt"

def generate_complaint_id():
    current = int(COUNTER_FILE.read_text().strip())
    current += 1

    COUNTER_FILE.write_text(str(current))

    return f"COMP_{current:06d}"


if __name__ == "__main__":
    print(generate_complaint_id())