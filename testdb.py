from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

# Credentials from your Docker inspect
DB_USER = "postgres"
DB_PASS = "mysecretpassword"
DB_HOST = "127.0.0.1"  # Use 127.0.0.1 to avoid socket issues
DB_PORT = "5432"
DB_NAME = "codegpt_db"

# Create the connection URI
DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

def test_connection():
    # Create the SQLAlchemy engine
    engine = create_engine(DATABASE_URL)
    
    print(f"Connecting to {DB_NAME} at {DB_HOST}...")
    
    try:
        # Attempt to connect and execute a simple query
        with engine.connect() as connection:
            result = connection.execute(text("SELECT version();"))
            version = result.fetchone()
            print("✅ Success! Connected to PostgreSQL.")
            print(f"PostgreSQL Version: {version[0]}")
            
            # Check if pgvector extension is available
            vector_check = connection.execute(text("SELECT extname FROM pg_catalog.pg_extension WHERE extname = 'vector';"))
            if vector_check.fetchone():
                print("✅ pgvector extension is installed.")
            else:
                print("ℹ️ pgvector extension is NOT installed in this database.")
                
    except OperationalError as e:
        print("❌ Connection Failed!")
        print(f"Error details: {e}")

if __name__ == "__main__":
    test_connection()
