import sqlite3, json

con = sqlite3.connect('data/case_management.db')

# Count per status
stats = con.execute("SELECT status, COUNT(*) FROM complaints_queue GROUP BY status").fetchall()
print("=== QUEUE STATS ===")
for status, count in stats:
    print(f"  {status}: {count}")

total = con.execute("SELECT COUNT(*) FROM complaints_queue").fetchone()[0]
complete = con.execute("SELECT COUNT(*) FROM complaints_queue WHERE status='COMPLETE'").fetchone()[0]
print(f"\nTotal complaints in DB: {total}")
print(f"Completed: {complete}")
print()

# Show last 5 completed complaints with full output
print("=== LAST 5 COMPLETED COMPLAINTS ===")
rows = con.execute("""
    SELECT complaint_id, status, narrative, llm_output, rpa_result
    FROM complaints_queue 
    WHERE status='COMPLETE'
    ORDER BY updated_at DESC
    LIMIT 5
""").fetchall()

for row in rows:
    print("\n" + "="*60)
    print(f"Complaint ID : {row[0]}")
    print(f"Status       : {row[1]}")
    print(f"Narrative    : {row[2][:100]}...")
    if row[3]:
        llm = json.loads(row[3])
        print(f"\n--- LLM OUTPUT ---")
        print(json.dumps(llm, indent=2))
    if row[4]:
        rpa = json.loads(row[4])
        print(f"\n--- RPA RESULT ---")
        print(json.dumps(rpa, indent=2))

con.close()