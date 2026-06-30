import pandas as pd
import sqlite3

# Load CSV
#df = pd.read_csv('C:\Users\Krunal Bhatia\Desktop\smartflow-rpa\data\test_set_final.csv')
df = pd.read_csv('data/test_set_final.csv')

# Keep only what RPA needs
df_clean = df[['Complaint ID', 'Consumer complaint narrative', 'Product', 'Issue', 'group_id']].copy()
df_clean.columns = ['complaint_id', 'complaint_narrative', 'product', 'issue', 'group_id']
df_clean['processed'] = 0

# Load into SQLite
conn = sqlite3.connect('data/case_management.db')

# Add group_id column to existing table
try:
    conn.execute('ALTER TABLE input_queue ADD COLUMN group_id TEXT')
except:
    pass  # column already exists

df_clean.to_sql('input_queue', conn, if_exists='replace', index=False)
conn.commit()

print(f"Loaded {len(df_clean)} records into input_queue")
print(df_clean['group_id'].value_counts())
conn.close()