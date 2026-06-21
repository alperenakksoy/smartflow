import sqlite3
import json

DB_PATH = "data/case_management.db"


# ---------- INSERT CASE ----------

def insert_case_record(complaint_id, department, priority, resolution):

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO case_management
        (complaint_id, department, priority, resolution)
        VALUES (?, ?, ?, ?)
    """, (complaint_id, department, priority, resolution))

    conn.commit()
    conn.close()

    return "CASE_INSERTED"


# ---------- ACK GENERATION ----------

def generate_acknowledgment(complaint_id, department, priority):

    filename = f"output/ack_{complaint_id}.txt"

    with open(filename, "w") as f:
        f.write(
            f"Complaint {complaint_id} received.\n"
            f"Department: {department}\n"
            f"Priority: {priority}\n"
        )

    return filename


# ---------- EVALUATION LOGGING ----------

def write_evaluation_log(data):

    with open("logs/evaluation_log.jsonl", "a") as f:
        f.write(json.dumps(data) + "\n")

    return "LOG_WRITTEN"