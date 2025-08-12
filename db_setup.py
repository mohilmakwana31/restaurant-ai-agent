import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv
from logger import logger, log_database_operation, log_error_with_context

def setup_databases():
    """Setup PostgreSQL databases with proper error handling and logging."""
    
    # Load environment variables
    load_dotenv()
    logger.info("Starting database setup process")
    
    # Database config
    host = os.getenv('PG_HOST', 'localhost')
    port = os.getenv('PG_PORT', '5432')
    user = os.getenv('PG_USER', 'postgres')
    password = os.getenv('PG_PASSWORD', '')
    
    logger.info(f"Connecting to PostgreSQL at {host}:{port} as user {user}")
    
    # Step 1: Connect to PostgreSQL and create databases
    try:
        logger.info("Connecting to PostgreSQL server...")
        conn = psycopg2.connect(
            host=host, 
            port=port, 
            user=user, 
            password=password, 
            database='postgres'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        logger.info("Successfully connected to PostgreSQL server")
        
        # Create vector_db database
        try:
            logger.info("Checking if 'vector_db' database exists...")
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = 'vector_db'")
            if not cursor.fetchone():
                logger.info("Creating 'vector_db' database...")
                cursor.execute('CREATE DATABASE vector_db')
                logger.info("Successfully created 'vector_db' database")
                log_database_operation("CREATE DATABASE", "vector_db", "New database created")
            else:
                logger.info("Database 'vector_db' already exists")
        except psycopg2.Error as e:
            log_error_with_context(e, "creating vector_db database")
            raise
        
        # Create restaurant database
        try:
            logger.info("Checking if 'restaurant' database exists...")
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = 'restaurant'")
            if not cursor.fetchone():
                logger.info("Creating 'restaurant' database...")
                cursor.execute('CREATE DATABASE restaurant')
                logger.info("Successfully created 'restaurant' database")
                log_database_operation("CREATE DATABASE", "restaurant", "New database created")
            else:
                logger.info("Database 'restaurant' already exists")
        except psycopg2.Error as e:
            log_error_with_context(e, "creating restaurant database")
            raise
        
        cursor.close()
        conn.close()
        logger.info("Closed connection to PostgreSQL server")
        
    except psycopg2.Error as e:
        log_error_with_context(e, "connecting to PostgreSQL server")
        logger.error("Failed to connect to PostgreSQL. Please check your connection settings.")
        raise
    except Exception as e:
        log_error_with_context(e, "database creation process")
        raise
    
    # Step 2: Setup vector_db with pgvector extension
    try:
        logger.info("Setting up vector_db with pgvector extension...")
        conn = psycopg2.connect(
            host=host, 
            port=port, 
            user=user, 
            password=password, 
            database='vector_db'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        logger.info("Connected to vector_db")
        
        try:
            logger.info("Creating pgvector extension...")
            cursor.execute('CREATE EXTENSION IF NOT EXISTS vector')
            logger.info("Successfully created/verified pgvector extension")
            log_database_operation("CREATE EXTENSION", "vector_db", "pgvector extension")
        except psycopg2.Error as e:
            log_error_with_context(e, "creating pgvector extension")
            logger.warning("Failed to create pgvector extension. Make sure pgvector is installed.")
            raise
        
        cursor.close()
        conn.close()
        logger.info("Closed connection to vector_db")
        
    except psycopg2.Error as e:
        log_error_with_context(e, "setting up vector_db")
        logger.error("Failed to setup vector_db. Please ensure pgvector is properly installed.")
        raise
    except Exception as e:
        log_error_with_context(e, "vector_db setup process")
        raise
    
    # Step 3: Setup restaurant tables
    try:
        logger.info("Setting up restaurant database tables...")
        conn = psycopg2.connect(
            host=host, 
            port=port, 
            user=user, 
            password=password, 
            database='restaurant'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        logger.info("Connected to restaurant database")
        
        # Create master_order table
        try:
            logger.info("Creating master_order table...")
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS master_order (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                total_order_value NUMERIC(10, 2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            ''')
            logger.info("Successfully created/verified master_order table")
            log_database_operation("CREATE TABLE", "master_order", "Table created with email, total_order_value columns")
        except psycopg2.Error as e:
            log_error_with_context(e, "creating master_order table")
            raise
        
        # Create orders table
        try:
            logger.info("Creating orders table...")
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                order_id INTEGER NOT NULL,
                order_item VARCHAR(255) NOT NULL,
                item_price NUMERIC(10, 2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_order_id 
                    FOREIGN KEY (order_id) 
                    REFERENCES master_order(id) 
                    ON DELETE CASCADE
            )
            ''')
            logger.info("Successfully created/verified orders table")
            log_database_operation("CREATE TABLE", "orders", "Table created with foreign key to master_order")
        except psycopg2.Error as e:
            log_error_with_context(e, "creating orders table")
            raise
        
        cursor.close()
        conn.close()
        logger.info("Closed connection to restaurant database")
        
    except psycopg2.Error as e:
        log_error_with_context(e, "setting up restaurant tables")
        logger.error("Failed to setup restaurant tables.")
        raise
    except Exception as e:
        log_error_with_context(e, "restaurant tables setup process")
        raise
    
    logger.info("Database setup completed successfully!")
    return True

def verify_database_setup():
    """Verify that all databases and tables were created successfully."""
    
    load_dotenv()
    host = os.getenv('PG_HOST', 'localhost')
    port = os.getenv('PG_PORT', '5432')
    user = os.getenv('PG_USER', 'postgres')
    password = os.getenv('PG_PASSWORD', '')
    
    logger.info("Verifying database setup...")
    
    try:
        # Check vector_db
        conn = psycopg2.connect(host=host, port=port, user=user, password=password, database='vector_db')
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        conn.close()
        logger.info("✓ vector_db is accessible")
        
        # Check restaurant db and tables
        conn = psycopg2.connect(host=host, port=port, user=user, password=password, database='restaurant')
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'master_order'")
        master_order_exists = cursor.fetchone()[0] > 0
        
        cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'orders'")
        orders_exists = cursor.fetchone()[0] > 0
        
        cursor.close()
        conn.close()
        
        if master_order_exists:
            logger.info("✓ master_order table exists")
        else:
            logger.error("✗ master_order table not found")
        
        if orders_exists:
            logger.info("✓ orders table exists")
        else:
            logger.error("✗ orders table not found")
        
        if master_order_exists and orders_exists:
            logger.info("✓ All database setup verification passed")
            return True
        else:
            logger.error("✗ Database setup verification failed")
            return False
            
    except Exception as e:
        log_error_with_context(e, "database setup verification")
        return False

if __name__ == "__main__":
    try:
        setup_databases()
        verify_database_setup()
    except KeyboardInterrupt:
        logger.info("Database setup interrupted by user")
    except Exception as e:
        logger.error(f"Database setup failed: {str(e)}")
        logger.error("Please check the logs for more details")
        raise