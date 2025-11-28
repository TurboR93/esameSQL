from flask import Flask, render_template, request, jsonify
import sqlite3
import os

app = Flask(__name__)
DB_FILE = 'sustainable_energy.db'

def execute_query(query):
    """Execute SQL query and return results"""
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row  # This enables column access by name
        cursor = conn.cursor()
        
        # Only allow SELECT queries for safety
        query_upper = query.strip().upper()
        if not query_upper.startswith('SELECT'):
            return None, "Only SELECT queries are allowed for safety."
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        # Get column names
        columns = [description[0] for description in cursor.description] if cursor.description else []
        
        # Convert rows to list of dictionaries
        results = [dict(row) for row in rows]
        
        conn.close()
        return results, columns, None
    except Exception as e:
        return None, None, str(e)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/query', methods=['POST'])
def query():
    data = request.get_json()
    sql_query = data.get('query', '')
    
    if not sql_query:
        return jsonify({'error': 'No query provided'}), 400
    
    results, columns, error = execute_query(sql_query)
    
    if error:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'columns': columns,
        'results': results,
        'row_count': len(results) if results else 0
    })

if __name__ == '__main__':
    # Check if database exists
    if not os.path.exists(DB_FILE):
        print(f"Error: Database file '{DB_FILE}' not found!")
        print("Please run 'python3 create_database.py' first.")
    else:
        print(f"Starting server...")
        print(f"Open http://localhost:8080 in your browser")
        app.run(debug=True, host='127.0.0.1', port=8080)

