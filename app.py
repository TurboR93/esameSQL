from flask import Flask, render_template, request, jsonify
import sqlite3
import os
import csv
import re
import math
import pandas as pd
from werkzeug.utils import secure_filename

app = Flask(__name__)
DB_FILE = 'sustainable_energy.db'
SOURCE_DATA_DIR = 'source_data'
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB limit

def get_db_connection():
    """Get database connection with proper configuration"""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    # Set busy timeout and WAL mode to reduce locking issues
    conn.execute('PRAGMA busy_timeout = 30000')
    conn.execute('PRAGMA journal_mode = WAL')
    return conn

def validate_table_name(table_name):
    """Validate table name to prevent SQL injection"""
    if not table_name:
        return False
    # Only allow alphanumeric and underscores
    return bool(re.match(r'^[a-zA-Z0-9_]+$', table_name))

def sanitize_column_name(header):
    """Sanitize CSV header to valid SQL column name"""
    # Clean headers - remove newline characters
    header = header.replace('\n', ' ').strip()
    # Replace spaces and special characters with underscores
    sql_col = header.replace(' ', '_').replace('(', '').replace(')', '').replace('%', 'pct').replace('$', 'USD').replace('/', '_per_')
    sql_col = sql_col.replace(',', '').replace('-', '_')
    # Remove any remaining special characters
    sql_col = ''.join(c if c.isalnum() or c == '_' else '_' for c in sql_col)
    return sql_col

def detect_column_type(values):
    """Detect SQL column type from sample values"""
    if not values:
        return 'TEXT'
    
    # Check if all non-empty values are integers
    all_int = True
    has_int = False
    for val in values:
        if val and val.strip():
            has_int = True
            try:
                int(val)
            except (ValueError, TypeError):
                all_int = False
                break
    
    if all_int and has_int:
        return 'INTEGER'
    
    # Check if all non-empty values are numeric
    all_numeric = True
    has_numeric = False
    for val in values:
        if val and val.strip():
            has_numeric = True
            try:
                float(val)
            except (ValueError, TypeError):
                all_numeric = False
                break
    
    if all_numeric and has_numeric:
        return 'REAL'
    
    return 'TEXT'

def execute_query(query):
    """Execute SQL query and return results"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Security: Only allow read-only queries
        query_upper = query.strip().upper()
        
        # Whitelist of safe read-only SQL statements
        safe_keywords = ['SELECT', 'WITH', 'PRAGMA']
        is_safe = any(query_upper.startswith(keyword) for keyword in safe_keywords)
        
        # Block dangerous keywords that could modify data
        dangerous_keywords = ['INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER', 
                             'TRUNCATE', 'REPLACE', 'ATTACH', 'DETACH', 'VACUUM']
        contains_dangerous = any(keyword in query_upper for keyword in dangerous_keywords)
        
        if not is_safe or contains_dangerous:
            conn.close()
            return None, None, "Only read-only queries (SELECT, WITH, PRAGMA) are allowed for safety."
        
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

@app.route('/tables', methods=['GET'])
def get_tables():
    """Get list of all tables in the database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        return jsonify({'tables': tables})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload-csv', methods=['POST'])
def upload_csv():
    """Upload and store CSV file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Check file extension
        if not file.filename.lower().endswith('.csv'):
            return jsonify({'error': 'Only CSV files are allowed'}), 400
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        if file_size > MAX_FILE_SIZE:
            return jsonify({'error': f'File size exceeds {MAX_FILE_SIZE / 1024 / 1024}MB limit'}), 400
        
        # Ensure source_data directory exists
        os.makedirs(SOURCE_DATA_DIR, exist_ok=True)
        
        # Check for duplicate
        filename = secure_filename(file.filename)
        filepath = os.path.join(SOURCE_DATA_DIR, filename)
        
        if os.path.exists(filepath):
            return jsonify({'error': 'File with this name already exists'}), 400
        
        # Save file
        file.save(filepath)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'message': 'File uploaded successfully'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/preview-csv', methods=['POST'])
def preview_csv():
    """Preview CSV file before import"""
    try:
        data = request.get_json()
        filename = data.get('filename', '')
        
        if not filename:
            return jsonify({'error': 'No filename provided'}), 400
        
        filepath = os.path.join(SOURCE_DATA_DIR, secure_filename(filename))
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
        
        headers = []
        sample_rows = []
        column_types = []
        
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            headers = next(reader)
            headers = [h.replace('\n', ' ').strip() for h in headers]
            
            # Read first 20 rows for preview
            for i, row in enumerate(reader):
                if i >= 20:
                    break
                sample_rows.append(row)
            
            # Detect column types from sample data
            if sample_rows:
                for col_idx in range(len(headers)):
                    column_values = [row[col_idx] if col_idx < len(row) else '' for row in sample_rows]
                    col_type = detect_column_type(column_values)
                    column_types.append(col_type)
            else:
                column_types = ['TEXT'] * len(headers)
        
        return jsonify({
            'headers': headers,
            'sample_rows': sample_rows[:20],
            'column_types': column_types,
            'row_count': len(sample_rows)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create-table', methods=['POST'])
def create_table():
    """Create table from CSV file"""
    try:
        data = request.get_json()
        filename = data.get('filename', '')
        
        if not filename:
            return jsonify({'error': 'No filename provided'}), 400
        
        # Derive table name from filename
        table_name = os.path.splitext(secure_filename(filename))[0]
        table_name = re.sub(r'[^a-zA-Z0-9_]', '_', table_name)
        
        if not validate_table_name(table_name):
            return jsonify({'error': 'Invalid table name generated from filename'}), 400
        
        filepath = os.path.join(SOURCE_DATA_DIR, secure_filename(filename))
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
        
        # Check if table already exists
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'error': f'Table "{table_name}" already exists'}), 400
        
        # Read CSV and create table
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            headers = next(reader)
            headers = [h.replace('\n', ' ').strip() for h in headers]
            
            # Sanitize column names
            sql_columns = [sanitize_column_name(h) for h in headers]
            
            # Read all rows to detect types properly
            all_rows = list(reader)
            
            # Detect column types
            column_types = []
            for col_idx in range(len(headers)):
                column_values = [row[col_idx] if col_idx < len(row) else '' for row in all_rows]
                col_type = detect_column_type(column_values)
                column_types.append(col_type)
            
            # Create table statement
            create_table_sql = f"CREATE TABLE {table_name} (id INTEGER PRIMARY KEY AUTOINCREMENT"
            for col, col_type in zip(sql_columns, column_types):
                create_table_sql += f",\n    {col} {col_type}"
            create_table_sql += "\n)"
            
            cursor.execute(create_table_sql)
            
            # Prepare insert statement
            placeholders = ','.join(['?' for _ in headers])
            insert_sql = f"INSERT INTO {table_name} ({','.join(sql_columns)}) VALUES ({placeholders})"
            
            # Insert data
            rows_inserted = 0
            for row in all_rows:
                processed_row = []
                for i, value in enumerate(row):
                    if i >= len(column_types):
                        break
                    if value == '' or value is None:
                        processed_row.append(None)
                    elif column_types[i] == 'INTEGER':
                        try:
                            processed_row.append(int(value))
                        except (ValueError, TypeError):
                            processed_row.append(None)
                    elif column_types[i] == 'REAL':
                        try:
                            processed_row.append(float(value))
                        except (ValueError, TypeError):
                            processed_row.append(None)
                    else:
                        processed_row.append(value)
                
                # Pad row if needed
                while len(processed_row) < len(sql_columns):
                    processed_row.append(None)
                
                cursor.execute(insert_sql, processed_row[:len(sql_columns)])
                rows_inserted += 1
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'table_name': table_name,
            'rows_inserted': rows_inserted,
            'message': f'Table "{table_name}" created successfully with {rows_inserted} rows'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/table/<table_name>', methods=['DELETE'])
def delete_table(table_name):
    """Delete table from database"""
    try:
        if not validate_table_name(table_name):
            return jsonify({'error': 'Invalid table name'}), 400
        
        # Prevent deletion of system tables
        if table_name.startswith('sqlite_'):
            return jsonify({'error': 'Cannot delete system tables'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'error': f'Table "{table_name}" does not exist'}), 404
        
        # Drop table
        cursor.execute(f"DROP TABLE {table_name}")
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': f'Table "{table_name}" deleted successfully'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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

@app.route('/schema/<table_name>', methods=['GET'])
def get_schema(table_name):
    """Get schema information for a specific table"""
    try:
        if not validate_table_name(table_name):
            return jsonify({'error': 'Invalid table name'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'error': f'Table "{table_name}" does not exist'}), 404
        
        # Get schema info
        cursor.execute(f"PRAGMA table_info({table_name})")
        rows = cursor.fetchall()
        
        # PRAGMA table_info returns: (cid, name, type, notnull, dflt_value, pk)
        schema_columns = ['cid', 'name', 'type', 'notnull', 'dflt_value', 'pk']
        results = [dict(zip(schema_columns, row)) for row in rows]
        
        conn.close()
        
        return jsonify({
            'columns': schema_columns,
            'results': results,
            'row_count': len(results)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/visualize/<viz_type>', methods=['POST'])
def visualize(viz_type):
    """Generate visualization data based on type"""
    try:
        data = request.get_json() or {}
        table_name = data.get('table_name')
        
        # Custom visualizations don't require table_name since the query contains it
        if viz_type != 'custom':
            if not table_name:
                return jsonify({'error': 'No table specified. Please select a table from the sidebar.'}), 400
            
            if not validate_table_name(table_name):
                return jsonify({'error': 'Invalid table name'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # For non-custom visualizations, validate table exists
        if viz_type != 'custom':
            # Get all available tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
            available_tables = [row[0] for row in cursor.fetchall()]
            
            if not available_tables:
                conn.close()
                return jsonify({'error': 'No tables found in database. Please create a table first by uploading a CSV file.'}), 404
            
            # Check if specified table exists
            if table_name not in available_tables:
                conn.close()
                return jsonify({
                    'error': f'Table "{table_name}" does not exist. Available tables: {", ".join(available_tables)}'
                }), 404
            
            # Verify table exists (double-check)
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
            if not cursor.fetchone():
                conn.close()
                return jsonify({'error': f'Table "{table_name}" does not exist. Available tables: {", ".join(available_tables)}'}), 404
            
            # Check if required columns exist for sustainable_energy specific queries
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns_info = cursor.fetchall()
            column_names = [col[1] for col in columns_info]
        
        # Load data into pandas
        if viz_type == 'renewable_trends':
            # Check if required columns exist (flexible column name matching)
            required_cols = ['Entity', 'Year', 'Renewable_energy_share_in_the_total_final_energy_consumption_pct']
            missing_cols = [col for col in required_cols if col not in column_names]
            if missing_cols:
                conn.close()
                return jsonify({
                    'error': f'This visualization requires columns: {", ".join(required_cols)}. Missing columns: {", ".join(missing_cols)}. Available columns in "{table_name}": {", ".join(column_names[:10])}{"..." if len(column_names) > 10 else ""}'
                }), 400
            
            query = f"""
                SELECT 
                    Entity,
                    Year,
                    Renewable_energy_share_in_the_total_final_energy_consumption_pct
                FROM {table_name}
                WHERE Entity IN ('Germany', 'France', 'Italy', 'Spain', 'United Kingdom')
                    AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
                    AND Year >= 2000
                ORDER BY Entity, Year
            """
            df = pd.read_sql_query(query, conn)
            
            # Pivot data for time series
            df_pivot = df.pivot(index='Year', columns='Entity', 
                               values='Renewable_energy_share_in_the_total_final_energy_consumption_pct')
            
            # Clean labels (convert to string and handle any NaN)
            labels = [str(v) if pd.notna(v) else '' for v in df_pivot.index.values.tolist()]
            
            result = {
                'type': 'line',
                'title': 'Renewable Energy Share Trends (2000-2020)',
                'labels': labels,
                'datasets': []
            }
            
            for country in df_pivot.columns:
                country_series = df_pivot[country] if isinstance(df_pivot[country], pd.Series) else df_pivot[country].iloc[:, 0]
                data_list = country_series.fillna(0).values.tolist()
                # Clean any NaN/Inf values
                data_list = [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v for v in data_list]
                result['datasets'].append({
                    'label': country,
                    'data': data_list,
                    'borderWidth': 2,
                    'fill': False
                })
            
            conn.close()
            return jsonify(result)
        
        elif viz_type == 'top_renewable':
            required_cols = ['Entity', 'Year', 'Renewable_energy_share_in_the_total_final_energy_consumption_pct']
            missing_cols = [col for col in required_cols if col not in column_names]
            if missing_cols:
                conn.close()
                return jsonify({
                    'error': f'This visualization requires columns: {", ".join(required_cols)}. Missing columns: {", ".join(missing_cols)}. Available columns in "{table_name}": {", ".join(column_names[:10])}{"..." if len(column_names) > 10 else ""}'
                }), 400
            
            query = f"""
                SELECT 
                    Entity,
                    Renewable_energy_share_in_the_total_final_energy_consumption_pct
                FROM {table_name}
                WHERE Year = 2020 
                    AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
                ORDER BY Renewable_energy_share_in_the_total_final_energy_consumption_pct DESC
                LIMIT 10
            """
            df = pd.read_sql_query(query, conn)
            
            entity_series = df['Entity'] if isinstance(df['Entity'], pd.Series) else df['Entity'].iloc[:, 0]
            renewable_series = df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'] if isinstance(df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'], pd.Series) else df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'].iloc[:, 0]
            data_list = renewable_series.fillna(0).values.tolist()
            data_list = [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v for v in data_list]
            result = {
                'type': 'bar',
                'title': 'Top 10 Countries by Renewable Energy Share (2020)',
                'labels': entity_series.values.tolist(),
                'datasets': [{
                    'label': 'Renewable Energy Share (%)',
                    'data': data_list,
                    'backgroundColor': 'rgba(75, 192, 192, 0.6)',
                    'borderColor': 'rgba(75, 192, 192, 1)',
                    'borderWidth': 1
                }]
            }
            
            conn.close()
            return jsonify(result)
        
        elif viz_type == 'co2_vs_renewable':
            required_cols = ['Entity', 'Year', 'Value_co2_emissions_kt_by_country', 'Renewable_energy_share_in_the_total_final_energy_consumption_pct']
            missing_cols = [col for col in required_cols if col not in column_names]
            if missing_cols:
                conn.close()
                return jsonify({
                    'error': f'This visualization requires columns: {", ".join(required_cols)}. Missing columns: {", ".join(missing_cols)}. Available columns in "{table_name}": {", ".join(column_names[:10])}{"..." if len(column_names) > 10 else ""}'
                }), 400
            
            query = f"""
                SELECT 
                    Entity,
                    Value_co2_emissions_kt_by_country,
                    Renewable_energy_share_in_the_total_final_energy_consumption_pct
                FROM {table_name}
                WHERE Year = 2020
                    AND Value_co2_emissions_kt_by_country IS NOT NULL
                    AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
            """
            df = pd.read_sql_query(query, conn)
            
            scatter_data = []
            for _, row in df.iterrows():
                x_val = row['Renewable_energy_share_in_the_total_final_energy_consumption_pct']
                y_val = row['Value_co2_emissions_kt_by_country']
                if pd.notna(x_val) and pd.notna(y_val):
                    try:
                        x_float = float(x_val)
                        y_float = float(y_val)
                        if not (math.isnan(x_float) or math.isnan(y_float) or math.isinf(x_float) or math.isinf(y_float)):
                            scatter_data.append({
                                'x': x_float,
                                'y': y_float
                            })
                    except (ValueError, TypeError):
                        continue
            
            result = {
                'type': 'scatter',
                'title': 'CO2 Emissions vs Renewable Energy Share (2020)',
                'datasets': [{
                    'label': 'Countries',
                    'data': scatter_data,
                    'backgroundColor': 'rgba(255, 99, 132, 0.6)',
                    'borderColor': 'rgba(255, 99, 132, 1)',
                    'borderWidth': 1
                }]
            }
            
            conn.close()
            return jsonify(result)
        
        elif viz_type == 'country_dashboard':
            required_cols = ['Entity', 'Year', 'Renewable_energy_share_in_the_total_final_energy_consumption_pct', 
                           'Electricity_from_renewables_TWh', 'Access_to_electricity_pct_of_population', 
                           'Value_co2_emissions_kt_by_country']
            missing_cols = [col for col in required_cols if col not in column_names]
            if missing_cols:
                conn.close()
                return jsonify({
                    'error': f'This visualization requires columns: {", ".join(required_cols)}. Missing columns: {", ".join(missing_cols)}. Available columns in "{table_name}": {", ".join(column_names[:10])}{"..." if len(column_names) > 10 else ""}'
                }), 400
            
            country = data.get('country', 'Italy')
            query = f"""
                SELECT 
                    Year,
                    Renewable_energy_share_in_the_total_final_energy_consumption_pct,
                    Electricity_from_renewables_TWh,
                    Access_to_electricity_pct_of_population,
                    Value_co2_emissions_kt_by_country
                FROM {table_name}
                WHERE Entity = ?
                    AND Year >= 2000
                ORDER BY Year
            """
            df = pd.read_sql_query(query, conn, params=(country,))
            
            def clean_data_list(series):
                """Clean a pandas series, replacing NaN/Inf with 0"""
                if not isinstance(series, pd.Series):
                    series = series.iloc[:, 0] if hasattr(series, 'iloc') else pd.Series(series)
                data_list = series.fillna(0).values.tolist()
                return [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v for v in data_list]
            
            year_series = df['Year'] if isinstance(df['Year'], pd.Series) else df['Year'].iloc[:, 0]
            result = {
                'country': country,
                'labels': year_series.values.tolist(),
                'datasets': [
                    {
                        'label': 'Renewable Energy Share (%)',
                        'data': clean_data_list(df['Renewable_energy_share_in_the_total_final_energy_consumption_pct']),
                        'borderColor': 'rgb(75, 192, 192)',
                        'yAxisID': 'y'
                    },
                    {
                        'label': 'Electricity from Renewables (TWh)',
                        'data': clean_data_list(df['Electricity_from_renewables_TWh']),
                        'borderColor': 'rgb(54, 162, 235)',
                        'yAxisID': 'y1'
                    },
                    {
                        'label': 'Electricity Access (%)',
                        'data': clean_data_list(df['Access_to_electricity_pct_of_population']),
                        'borderColor': 'rgb(255, 206, 86)',
                        'yAxisID': 'y2'
                    },
                    {
                        'label': 'CO2 Emissions (kt)',
                        'data': clean_data_list(df['Value_co2_emissions_kt_by_country']),
                        'borderColor': 'rgb(255, 99, 132)',
                        'yAxisID': 'y3'
                    }
                ]
            }
            
            conn.close()
            return jsonify(result)
        
        elif viz_type == 'custom':
            # Custom query visualization
            sql_query = data.get('query', '')
            if not sql_query:
                conn.close()
                return jsonify({'error': 'No query provided'}), 400
            
            # Validate query (read-only)
            query_upper = sql_query.strip().upper()
            safe_keywords = ['SELECT', 'WITH', 'PRAGMA']
            is_safe = any(query_upper.startswith(keyword) for keyword in safe_keywords)
            dangerous_keywords = ['INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER']
            contains_dangerous = any(keyword in query_upper for keyword in dangerous_keywords)
            
            if not is_safe or contains_dangerous:
                conn.close()
                return jsonify({'error': 'Only read-only queries are allowed'}), 400
            
            chart_type = data.get('chart_type', 'bar')
            x_column = data.get('x_column', '')
            y_column = data.get('y_column', '')
            
            df = pd.read_sql_query(sql_query, conn)
            
            if df.empty:
                conn.close()
                return jsonify({'error': 'Query returned no results'}), 400
            
            if not x_column or not y_column:
                # Auto-detect: first text column as x, first numeric column as y
                text_cols = df.select_dtypes(include=['object']).columns
                numeric_cols = df.select_dtypes(include=['number']).columns
                
                x_column = text_cols[0] if len(text_cols) > 0 else df.columns[0]
                y_column = numeric_cols[0] if len(numeric_cols) > 0 else df.columns[-1]
            
            if x_column not in df.columns or y_column not in df.columns:
                conn.close()
                return jsonify({'error': 'Invalid column names'}), 400
            
            result = {
                'type': chart_type,
                'title': f'Custom Visualization: {y_column} by {x_column}',
                'labels': df[x_column].astype(str).tolist(),
                'datasets': [{
                    'label': y_column,
                    'data': df[y_column].fillna(0).tolist(),
                    'backgroundColor': 'rgba(75, 192, 192, 0.6)',
                    'borderColor': 'rgba(75, 192, 192, 1)',
                    'borderWidth': 1
                }]
            }
            
            conn.close()
            return jsonify(result)
        
        elif viz_type == 'dynamic':
            # Dynamic visualization based on user-selected columns
            x_column = data.get('x_column')
            y_column = data.get('y_column')
            group_column = data.get('group_column')
            aggregate = data.get('aggregate', 'SUM')
            filter_column = data.get('filter_column')
            filter_operator = data.get('filter_operator', '=')
            filter_value = data.get('filter_value')
            limit = data.get('limit', 100)
            chart_type = data.get('chart_type', 'bar')

            if not x_column or not y_column:
                conn.close()
                return jsonify({'error': 'X-axis and Y-axis columns are required'}), 400

            # Validate columns exist
            missing_cols = [col for col in [x_column, y_column, group_column, filter_column] 
                           if col and col not in column_names]
            if missing_cols:
                conn.close()
                return jsonify({
                    'error': f'Columns not found: {", ".join(missing_cols)}. Available columns: {", ".join(column_names[:10])}'
                }), 400

            # Build query
            if group_column:
                # Grouped query with aggregation
                select_cols = f"{x_column}, {group_column}, {aggregate}({y_column}) as {y_column}"
                group_by = f"GROUP BY {x_column}, {group_column}"
                order_by = f"ORDER BY {aggregate}({y_column}) DESC"
            else:
                # Simple query
                select_cols = f"{x_column}, {y_column}"
                group_by = ""
                order_by = f"ORDER BY {x_column}"

            where_clause = ""
            if filter_column and filter_value:
                if filter_operator.upper() == 'IN':
                    # Handle IN operator - split comma-separated values
                    values = [v.strip() for v in filter_value.split(',')]
                    placeholders = ','.join(['?' for _ in values])
                    where_clause = f"WHERE {filter_column} IN ({placeholders})"
                    filter_params = values
                elif filter_operator.upper() == 'LIKE':
                    where_clause = f"WHERE {filter_column} LIKE ?"
                    filter_params = [f'%{filter_value}%']
                else:
                    where_clause = f"WHERE {filter_column} {filter_operator} ?"
                    filter_params = [filter_value]
            else:
                filter_params = []

            query = f"""
                SELECT {select_cols}
                FROM {table_name}
                {where_clause}
                {group_by}
                {order_by}
                LIMIT {limit}
            """

            try:
                if filter_params:
                    df = pd.read_sql_query(query, conn, params=filter_params)
                else:
                    df = pd.read_sql_query(query, conn)
            except Exception as e:
                conn.close()
                return jsonify({'error': f'Query error: {str(e)}'}), 400

            if df.empty:
                conn.close()
                return jsonify({'error': 'Query returned no results. Try adjusting filters.'}), 400

            # Prepare chart data
            if group_column:
                # Pivot for grouped data
                try:
                    df_pivot = df.pivot(index=x_column, columns=group_column, values=y_column)
                    # Clean labels (convert to string and handle any NaN)
                    labels = [str(v) if pd.notna(v) else '' for v in df_pivot.index.values.tolist()]
                    datasets = []
                    
                    for col in df_pivot.columns:
                        # Fill NaN and convert to list, then clean any remaining NaN
                        # Ensure we're working with Series
                        col_series = df_pivot[col] if isinstance(df_pivot[col], pd.Series) else df_pivot[col].iloc[:, 0]
                        data_list = col_series.fillna(0).values.tolist()
                        # Clean any NaN/Inf that might have slipped through
                        data_list = [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else (None if v is None else v) for v in data_list]
                        datasets.append({
                            'label': str(col),
                            'data': data_list,
                            'backgroundColor': f'rgba({hash(str(col)) % 255}, {hash(str(col) + "1") % 255}, {hash(str(col) + "2") % 255}, 0.6)',
                            'borderColor': f'rgba({hash(str(col)) % 255}, {hash(str(col) + "1") % 255}, {hash(str(col) + "2") % 255}, 1)',
                            'borderWidth': 1
                        })
                except Exception as e:
                    # Fallback to simple structure if pivot fails
                    # Clean labels (convert to string and handle any NaN)
                    # Ensure we're working with Series, not DataFrame
                    x_series = df[x_column] if isinstance(df[x_column], pd.Series) else df[x_column].iloc[:, 0]
                    y_series = df[y_column] if isinstance(df[y_column], pd.Series) else df[y_column].iloc[:, 0]
                    labels = [str(v) if pd.notna(v) else '' for v in x_series.values.tolist()]
                    data_list = y_series.fillna(0).values.tolist()
                    data_list = [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v for v in data_list]
                    datasets = [{
                        'label': y_column,
                        'data': data_list,
                        'backgroundColor': 'rgba(75, 192, 192, 0.6)',
                        'borderColor': 'rgba(75, 192, 192, 1)',
                        'borderWidth': 1
                    }]
            else:
                # Clean labels (convert to string and handle any NaN)
                # Ensure we're working with Series, not DataFrame
                x_series = df[x_column] if isinstance(df[x_column], pd.Series) else df[x_column].iloc[:, 0]
                y_series = df[y_column] if isinstance(df[y_column], pd.Series) else df[y_column].iloc[:, 0]
                labels = [str(v) if pd.notna(v) else '' for v in x_series.values.tolist()]
                data_list = y_series.fillna(0).values.tolist()
                data_list = [0 if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v for v in data_list]
                datasets = [{
                    'label': y_column,
                    'data': data_list,
                    'backgroundColor': 'rgba(75, 192, 192, 0.6)',
                    'borderColor': 'rgba(75, 192, 192, 1)',
                    'borderWidth': 1
                }]

            # Helper function to clean NaN values
            def clean_nan(value):
                """Replace NaN with None (becomes null in JSON)"""
                if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                    return None
                return value

            # Helper function to clean list of values
            def clean_list(lst):
                """Clean a list of values, replacing NaN with None"""
                return [clean_nan(v) for v in lst]

            # Handle scatter plot differently
            if chart_type == 'scatter' and not group_column:
                scatter_data = []
                for _, row in df.iterrows():
                    x_val = row[x_column]
                    y_val = row[y_column]
                    try:
                        x_float = float(x_val) if pd.notna(x_val) else None
                        y_float = float(y_val) if pd.notna(y_val) else None
                        if x_float is not None and y_float is not None:
                            scatter_data.append({
                                'x': clean_nan(x_float),
                                'y': clean_nan(y_float)
                            })
                    except (ValueError, TypeError):
                        continue  # Skip invalid rows
                
                datasets = [{
                    'label': y_column,
                    'data': scatter_data,
                    'backgroundColor': 'rgba(255, 99, 132, 0.6)',
                    'borderColor': 'rgba(255, 99, 132, 1)',
                    'borderWidth': 1
                }]
                labels = None
            else:
                # Clean labels and data
                labels = clean_list(labels) if labels else []
                for dataset in datasets:
                    dataset['data'] = clean_list(dataset['data'])

            result = {
                'type': chart_type,
                'title': f'{y_column} by {x_column}' + (f' grouped by {group_column}' if group_column else ''),
                'labels': labels,
                'datasets': datasets,
                'x_label': x_column,
                'y_label': y_column
            }

            conn.close()
            return jsonify(result)

        else:
            conn.close()
            return jsonify({'error': f'Unknown visualization type: {viz_type}'}), 400
            
    except pd.errors.DatabaseError as e:
        error_msg = str(e)
        if 'no such table' in error_msg.lower():
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
                available_tables = [row[0] for row in cursor.fetchall()]
                conn.close()
                tables_str = ", ".join(available_tables) if available_tables else "none"
            except:
                tables_str = "unknown"
            return jsonify({
                'error': f'Table not found. Available tables: {tables_str}. Please run "python create_database.py" to create the sustainable_energy table, or use the CSV upload feature to create a table.'
            }), 404
        return jsonify({'error': f'Database error: {error_msg}'}), 500
    except Exception as e:
        error_msg = str(e)
        if 'no such table' in error_msg.lower() or 'does not exist' in error_msg.lower():
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
                available_tables = [row[0] for row in cursor.fetchall()]
                conn.close()
                tables_str = ", ".join(available_tables) if available_tables else "none"
            except:
                tables_str = "unknown"
            return jsonify({
                'error': f'Table not found. Available tables: {tables_str}. Please run "python create_database.py" to create the sustainable_energy table.'
            }), 404
        return jsonify({'error': f'Error: {error_msg}'}), 500

if __name__ == '__main__':
    # Check if database exists
    if not os.path.exists(DB_FILE):
        print(f"Error: Database file '{DB_FILE}' not found!")
        print("Please run 'python create_database.py' first.")
    else:
        print(f"Starting server...")
        print(f"Open http://localhost:8080 in your browser")
        app.run(debug=True, host='127.0.0.1', port=8080)

