# Sustainable Energy Database

This project contains a SQLite database populated with global sustainable energy data from the CSV file.

## Files

- `sustainable_energy.db` - SQLite database containing all the data
- `source_data/global-data-on-sustainable-energy.csv` - Source CSV file for sustainable energy data
- `source_data/world-data-2023.csv` - Source CSV file for world data 2023
- `create_database.py` - Python script used to create the database
- `sample_queries.sql` - Example SQL queries to explore the data
- `app.py` - Flask web application for SQL query interface
- `templates/index.html` - Web UI for querying the database
- `start_server.sh` - Script to start the web server
- `start_server.bat` - Windows batch script to start the web server

## Database Structure

**Table:** `world_data_2023` (or table name created from CSV upload)

 `id` - Primary key (auto-increment)
- `Country` - Country name (TEXT)
- `Density_P_Km2` - Population density per square kilometer
- `Abbreviation` - Country abbreviation (TEXT)
- `Agricultural_Land_pct` - Agricultural land as percentage
- `Land_AreaKm2` - Land area in square kilometers
- `Armed_Forces_size` - Size of armed forces
- `Birth_Rate` - Birth rate
- `Calling_Code` - International calling code (TEXT)
- `Capital_per_Major_City` - Capital or major city (TEXT)
- `Co2_Emissions` - CO2 emissions
- `CPI` - Consumer Price Index
- `CPI_Change_pct` - CPI change percentage
- `Currency_Code` - Currency code (TEXT)
- `Fertility_Rate` - Fertility rate
- `Forested_Area_pct` - Forested area percentage
- `Gasoline_Price` - Gasoline price
- `GDP` - Gross Domestic Product
- `Gross_primary_education_enrollment_pct` - Gross primary education enrollment percentage
- `Gross_tertiary_education_enrollment_pct` - Gross tertiary education enrollment percentage
- `Infant_morta**Columns:**
-lity` - Infant mortality rate
- `Largest_city` - Largest city name (TEXT)
- `Life_expectancy` - Life expectancy in years
- `Maternal_mortality_ratio` - Maternal mortality ratio
- `Minimum_wage` - Minimum wage
- `Official_language` - Official language (TEXT)
- `Out_of_pocket_health_expenditure` - Out of pocket health expenditure
- `Physicians_per_thousand` - Number of physicians per thousand people
- `Population` - Total population
- `Population_Labor_force_participation_pct` - Labor force participation percentage
- `Tax_revenue_pct` - Tax revenue percentage
- `Total_tax_rate` - Total tax rate
- `Unemployment_rate` - Unemployment rate
- `Urban_population` - Urban population
- `Latitude` - Geographic latitude
- `Longitude` - Geographic longitude

## Data Analysis and Visualization with Pandas & Matplotlib

The database can be easily loaded into pandas DataFrames for advanced data analysis and visualization. Here are practical examples demonstrating the capabilities of the system:

### Installation

First, install the required packages:

```bash
pip install pandas matplotlib
```

### Example 1: Loading Data into Pandas

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

# Connect to the database
conn = sqlite3.connect('sustainable_energy.db')

# Load data from sustainable_energy table
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Year,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct,
        Electricity_from_renewables_TWh,
        Value_co2_emissions_kt_by_country,
        Access_to_electricity_pct_of_population
    FROM sustainable_energy
    WHERE Entity IN ('Germany', 'France', 'Italy', 'Spain', 'United Kingdom')
        AND Year >= 2010
    ORDER BY Entity, Year
""", conn)

print(df.head())
print(f"\nData shape: {df.shape}")
print(f"\nData types:\n{df.dtypes}")

conn.close()
```

### Example 2: Time Series Visualization - Renewable Energy Trends

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

conn = sqlite3.connect('sustainable_energy.db')

# Load renewable energy data for multiple countries
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Year,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct
    FROM sustainable_energy
    WHERE Entity IN ('Germany', 'France', 'Italy', 'Spain', 'United Kingdom')
        AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
        AND Year >= 2000
    ORDER BY Entity, Year
""", conn)

# Pivot data for easier plotting
df_pivot = df.pivot(index='Year', columns='Entity', 
                    values='Renewable_energy_share_in_the_total_final_energy_consumption_pct')

# Create visualization
plt.figure(figsize=(12, 6))
for country in df_pivot.columns:
    plt.plot(df_pivot.index, df_pivot[country], marker='o', label=country, linewidth=2)

plt.xlabel('Year', fontsize=12)
plt.ylabel('Renewable Energy Share (%)', fontsize=12)
plt.title('Renewable Energy Share Trends (2000-2020)', fontsize=14, fontweight='bold')
plt.legend(loc='best', frameon=True, shadow=True)
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('renewable_energy_trends.png', dpi=300, bbox_inches='tight')
plt.show()

conn.close()
```

### Example 3: Bar Chart - Top Countries by Renewable Energy (2020)

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

conn = sqlite3.connect('sustainable_energy.db')

# Get top 10 countries by renewable energy share in 2020
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct
    FROM sustainable_energy
    WHERE Year = 2020 
        AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
    ORDER BY Renewable_energy_share_in_the_total_final_energy_consumption_pct DESC
    LIMIT 10
""", conn)

# Create horizontal bar chart
plt.figure(figsize=(10, 6))
colors = plt.cm.viridis(df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'] / 
                        df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'].max())
plt.barh(df['Entity'], df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'], 
         color=colors, edgecolor='black', linewidth=1.2)

plt.xlabel('Renewable Energy Share (%)', fontsize=12)
plt.ylabel('Country', fontsize=12)
plt.title('Top 10 Countries by Renewable Energy Share (2020)', fontsize=14, fontweight='bold')
plt.gca().invert_yaxis()  # Show highest at top
plt.grid(True, alpha=0.3, axis='x')
plt.tight_layout()
plt.savefig('top_renewable_countries.png', dpi=300, bbox_inches='tight')
plt.show()

conn.close()
```

### Example 4: Scatter Plot - CO2 Emissions vs Renewable Energy

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

conn = sqlite3.connect('sustainable_energy.db')

# Load data for correlation analysis
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Value_co2_emissions_kt_by_country,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct
    FROM sustainable_energy
    WHERE Year = 2020
        AND Value_co2_emissions_kt_by_country IS NOT NULL
        AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
""", conn)

# Create scatter plot
plt.figure(figsize=(10, 6))
plt.scatter(df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'],
            df['Value_co2_emissions_kt_by_country'],
            alpha=0.6, s=100, c=df['Value_co2_emissions_kt_by_country'],
            cmap='YlOrRd', edgecolors='black', linewidth=0.5)

plt.xlabel('Renewable Energy Share (%)', fontsize=12)
plt.ylabel('CO2 Emissions (kt)', fontsize=12)
plt.title('CO2 Emissions vs Renewable Energy Share (2020)', fontsize=14, fontweight='bold')
plt.colorbar(label='CO2 Emissions (kt)')
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('co2_vs_renewable.png', dpi=300, bbox_inches='tight')
plt.show()

# Calculate correlation
correlation = df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'].corr(
    df['Value_co2_emissions_kt_by_country'])
print(f"\nCorrelation coefficient: {correlation:.3f}")

conn.close()
```

### Example 5: Multi-Panel Dashboard

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

conn = sqlite3.connect('sustainable_energy.db')

# Load comprehensive data
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Year,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct,
        Electricity_from_renewables_TWh,
        Access_to_electricity_pct_of_population,
        Value_co2_emissions_kt_by_country
    FROM sustainable_energy
    WHERE Entity = 'Italy'
        AND Year >= 2000
    ORDER BY Year
""", conn)

# Create multi-panel figure
fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle('Italy: Sustainable Energy Dashboard (2000-2020)', fontsize=16, fontweight='bold')

# Panel 1: Renewable Energy Share Over Time
axes[0, 0].plot(df['Year'], df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'], 
                marker='o', color='green', linewidth=2, markersize=6)
axes[0, 0].set_xlabel('Year')
axes[0, 0].set_ylabel('Renewable Energy Share (%)')
axes[0, 0].set_title('Renewable Energy Share Trend')
axes[0, 0].grid(True, alpha=0.3)

# Panel 2: Electricity from Renewables
axes[0, 1].bar(df['Year'], df['Electricity_from_renewables_TWh'], 
               color='lightblue', edgecolor='navy', linewidth=1)
axes[0, 1].set_xlabel('Year')
axes[0, 1].set_ylabel('Electricity from Renewables (TWh)')
axes[0, 1].set_title('Renewable Electricity Generation')
axes[0, 1].grid(True, alpha=0.3, axis='y')

# Panel 3: Electricity Access
axes[1, 0].plot(df['Year'], df['Access_to_electricity_pct_of_population'], 
                marker='s', color='orange', linewidth=2, markersize=6)
axes[1, 0].set_xlabel('Year')
axes[1, 0].set_ylabel('Electricity Access (%)')
axes[1, 0].set_title('Population with Electricity Access')
axes[1, 0].set_ylim([95, 101])
axes[1, 0].grid(True, alpha=0.3)

# Panel 4: CO2 Emissions
axes[1, 1].plot(df['Year'], df['Value_co2_emissions_kt_by_country'], 
                marker='^', color='red', linewidth=2, markersize=6)
axes[1, 1].set_xlabel('Year')
axes[1, 1].set_ylabel('CO2 Emissions (kt)')
axes[1, 1].set_title('CO2 Emissions Trend')
axes[1, 1].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('italy_dashboard.png', dpi=300, bbox_inches='tight')
plt.show()

conn.close()
```

### Example 6: Statistical Analysis and Summary

```python
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

conn = sqlite3.connect('sustainable_energy.db')

# Load data for statistical analysis
df = pd.read_sql_query("""
    SELECT 
        Entity,
        Year,
        Renewable_energy_share_in_the_total_final_energy_consumption_pct,
        Value_co2_emissions_kt_by_country
    FROM sustainable_energy
    WHERE Year = 2020
        AND Renewable_energy_share_in_the_total_final_energy_consumption_pct IS NOT NULL
        AND Value_co2_emissions_kt_by_country IS NOT NULL
""", conn)

# Statistical summary
print("=== Statistical Summary ===")
print(df.describe())
print("\n=== Correlation Matrix ===")
print(df[['Renewable_energy_share_in_the_total_final_energy_consumption_pct', 
           'Value_co2_emissions_kt_by_country']].corr())

# Create histogram
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

axes[0].hist(df['Renewable_energy_share_in_the_total_final_energy_consumption_pct'], 
             bins=30, color='green', alpha=0.7, edgecolor='black')
axes[0].set_xlabel('Renewable Energy Share (%)')
axes[0].set_ylabel('Frequency')
axes[0].set_title('Distribution of Renewable Energy Share (2020)')
axes[0].grid(True, alpha=0.3)

axes[1].hist(df['Value_co2_emissions_kt_by_country'], 
             bins=30, color='red', alpha=0.7, edgecolor='black')
axes[1].set_xlabel('CO2 Emissions (kt)')
axes[1].set_ylabel('Frequency')
axes[1].set_title('Distribution of CO2 Emissions (2020)')
axes[1].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('statistical_distributions.png', dpi=300, bbox_inches='tight')
plt.show()

conn.close()
```

### Tips for Advanced Analysis

1. **Data Cleaning**: Use pandas to handle missing values:
   ```python
   df = df.dropna(subset=['Renewable_energy_share_in_the_total_final_energy_consumption_pct'])
   df = df.fillna(0)  # or use forward fill: df.fillna(method='ffill')
   ```

2. **Grouping and Aggregation**:
   ```python
   # Average renewable energy by region
   df_grouped = df.groupby('Entity')['Renewable_energy_share_in_the_total_final_energy_consumption_pct'].mean()
   ```

3. **Export Results**:
   ```python
   df.to_csv('analysis_results.csv', index=False)
   df.to_excel('analysis_results.xlsx', index=False)
   ```

4. **Interactive Visualizations**: Consider using `plotly` for interactive charts:
   ```bash
   pip install plotly
   ```

## Usage

### Windows
1. Install Python from the Microsoft Store or python.org
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Initialize the database:
   ```
   python create_database.py
   ```
4. Run the application:
   Double-click `start_server.bat` or run:
   ```
   python app.py
   ```

### 🌐 Web UI (Easiest Way!)

The simplest way to query the database is using the web interface:

```bash
# Start the web server
python3 app.py

# Or use the startup script
./start_server.sh
```

Then open your browser and go to: **http://localhost:8080**

You'll see a beautiful web interface where you can:
- Write SQL queries in a text area
- Click example queries to try them out
- See results in a formatted table
- Use Ctrl+Enter to quickly execute queries

**Note:** Only read-only queries (SELECT, WITH, PRAGMA) are allowed for security reasons.

### Using SQLite Command Line

```bash
# Open the database
sqlite3 sustainable_energy.db

# Run a query
SELECT Country, GDP, Life_expectancy, Population
FROM world_data_2023
WHERE Country = 'Italy';

# Run queries from a file
sqlite3 sustainable_energy.db < sample_queries.sql

# Exit SQLite
.quit
```

### Using Python

```python
import sqlite3

conn = sqlite3.connect('sustainable_energy.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT Country, GDP, Life_expectancy, Co2_Emissions
    FROM world_data_2023
    WHERE Country = 'Italy'
    ORDER BY GDP DESC
""")


## Statistics

- **Total Records:** 3,649 rows
- **Data Source:** Global data on sustainable energy
- **Time Period:** 2000-2020 (varies by country)
- **Countries:** Multiple countries and regions

## Notes

- Empty values in the CSV are stored as NULL in the database
- Column names have been sanitized for SQL compatibility (spaces and special characters replaced with underscores)
- The database uses SQLite, which is a file-based database that doesn't require a server

