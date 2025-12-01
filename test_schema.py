import sqlite3

db_path = 'd:/esameSQL/sustainable_energy.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

print("--- Using sqlite_master ---")
try:
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='sustainable_energy'")
    print(cursor.fetchone()[0])
except Exception as e:
    print(f"Error: {e}")

print("\n--- Using pragma_table_info ---")
try:
    cursor.execute("SELECT * FROM pragma_table_info('sustainable_energy')")
    columns = cursor.fetchall()
    for col in columns:
        print(col)
except Exception as e:
    print(f"Error: {e}")

conn.close()
