import sqlite3

c = sqlite3.connect('data/case_management.db')

tables = c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('Tables:', [r[0] for r in tables])

print('\nNotifications sent:')
rows = c.execute("""
    SELECT complaint_id, notification_type, intended_recipient_email,
           actual_recipient, status
    FROM notifications_sent
""").fetchall()
for r in rows:
    print(' ', r)

print('\nClosure responses:')
rows = c.execute("""
    SELECT complaint_id, resolution_label, generated_at
    FROM closure_responses
""").fetchall()
for r in rows:
    print(' ', r)

print('\nResponse deadlines:')
rows = c.execute("""
    SELECT complaint_id, deadline_date, status
    FROM response_deadlines
""").fetchall()
for r in rows:
    print(' ', r)

c.close()