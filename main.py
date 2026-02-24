import pandas as pd
import duckdb
import os

# --- Config ---
RAW_FILE = 'raw/Marketing.csv'
DB_FILE = 'marketing_pipeline.duckdb'

def load_raw_data():
    print("Loading raw data...")
    df = pd.read_csv(RAW_FILE)
    
    # Basic cleaning before loading
    df.columns = [col.lower().strip() for col in df.columns]
    df['campaign_name'] = df['campaign_name'].str.lower().str.strip()
    df['category'] = df['category'].str.lower().str.strip()
    df['c_date'] = pd.to_datetime(df['c_date'])
    
    print(f"Loaded {len(df)} rows and {len(df.columns)} columns")
    return df

def load_to_duckdb(df):
    print("Loading into DuckDB...")
    
    # Connect to (or create) the database
    con = duckdb.connect(DB_FILE)
    
    # Drop table if it exists so we can reload cleanly
    con.execute("DROP TABLE IF EXISTS raw_campaigns")
    
    # Load the dataframe directly into DuckDB
    con.execute("CREATE TABLE raw_campaigns AS SELECT * FROM df")
    
    # Verify it loaded
    count = con.execute("SELECT COUNT(*) FROM raw_campaigns").fetchone()[0]
    print(f"Successfully loaded {count} rows into raw_campaigns table")
    
    # Quick sanity check
    print("\nSample from database:")
    print(con.execute("SELECT * FROM raw_campaigns LIMIT 3").df())
    
    con.close()

if __name__ == "__main__":
    df = load_raw_data()
    load_to_duckdb(df)
    print("\nIngestion complete!")