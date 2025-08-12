import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv
from datetime import datetime, timedelta
import random
from logger import logger, log_database_operation, log_error_with_context

# Sample data
SAMPLE_CUSTOMERS = [
    "john.doe@email.com",
    "jane.smith@gmail.com",
    "mike.johnson@yahoo.com",
    "sarah.williams@hotmail.com",
    "david.brown@outlook.com",
    "emily.davis@gmail.com",
    "chris.wilson@email.com",
    "lisa.taylor@yahoo.com",
    "robert.anderson@gmail.com",
    "maria.garcia@hotmail.com"
]

MENU_ITEMS = [
    {"name": "Margherita Pizza", "price": 14.99},
    {"name": "Pepperoni Pizza", "price": 16.99},
    {"name": "Caesar Salad", "price": 8.99},
    {"name": "Grilled Chicken Sandwich", "price": 12.99},
    {"name": "Fish and Chips", "price": 15.99},
    {"name": "Beef Burger", "price": 13.99},
    {"name": "Pasta Carbonara", "price": 16.99},
    {"name": "Mushroom Risotto", "price": 18.99},
    {"name": "Chicken Wings", "price": 11.99},
    {"name": "Chocolate Cake", "price": 6.99},
    {"name": "Tiramisu", "price": 7.99},
    {"name": "Garlic Bread", "price": 6.99},
    {"name": "Soup of the Day", "price": 5.99},
    {"name": "Grilled Salmon", "price": 22.99},
    {"name": "Vegetarian Wrap", "price": 9.99}
]

def get_db_connection():
    """Get database connection with error handling."""
    load_dotenv()
    
    host = os.getenv('PG_HOST', 'localhost')
    port = os.getenv('PG_PORT', '5432')
    user = os.getenv('PG_USER', 'postgres')
    password = os.getenv('PG_PASSWORD', '')
    
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database='restaurant'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        logger.info(f"Successfully connected to restaurant database at {host}:{port}")
        return conn
    except psycopg2.Error as e:
        log_error_with_context(e, "connecting to restaurant database")
        raise

def clear_existing_data():
    """Clear existing sample data from tables."""
    logger.info("Clearing existing sample data...")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Clear orders first (due to foreign key constraint)
        try:
            cursor.execute("DELETE FROM orders")
            deleted_orders = cursor.rowcount
            logger.info(f"Deleted {deleted_orders} existing orders")
            log_database_operation("DELETE", "orders", f"Cleared {deleted_orders} records")
        except psycopg2.Error as e:
            log_error_with_context(e, "clearing orders table")
            raise
        
        # Clear master_order
        try:
            cursor.execute("DELETE FROM master_order")
            deleted_master_orders = cursor.rowcount
            logger.info(f"Deleted {deleted_master_orders} existing master orders")
            log_database_operation("DELETE", "master_order", f"Cleared {deleted_master_orders} records")
        except psycopg2.Error as e:
            log_error_with_context(e, "clearing master_order table")
            raise
        
        # Reset sequences
        try:
            cursor.execute("ALTER SEQUENCE master_order_id_seq RESTART WITH 1")
            cursor.execute("ALTER SEQUENCE orders_id_seq RESTART WITH 1")
            logger.info("Reset ID sequences")
        except psycopg2.Error as e:
            log_error_with_context(e, "resetting sequences")
            logger.warning("Could not reset sequences, continuing anyway...")
        
        cursor.close()
        conn.close()
        logger.info("Successfully cleared existing data")
        
    except Exception as e:
        log_error_with_context(e, "clearing existing data")
        raise

def get_weighted_hour():
    """Get a weighted random hour based on realistic restaurant patterns."""
    # Define hourly weights (higher = more likely)
    # Peak times: 12-14 (lunch), 18-20 (dinner)
    hour_weights = {
        8: 5,   # Breakfast
        9: 8,   # Late breakfast
        10: 3,  # Mid morning
        11: 15, # Pre-lunch
        12: 25, # Lunch peak
        13: 30, # Lunch peak
        14: 20, # Late lunch
        15: 5,  # Afternoon lull
        16: 8,  # Afternoon snack
        17: 15, # Early dinner
        18: 35, # Dinner peak
        19: 40, # Dinner peak
        20: 25, # Late dinner
        21: 15, # Evening
        22: 8,  # Late evening
        23: 3   # Very late
    }
    
    hours = list(hour_weights.keys())
    weights = list(hour_weights.values())
    
    return random.choices(hours, weights=weights)[0]

def generate_sample_orders(num_orders=100):
    """Generate sample order data with realistic hourly distribution."""
    logger.info(f"Generating {num_orders} sample orders with hourly distribution...")
    
    orders_data = []
    base_date = datetime.now() - timedelta(days=30)
    
    for i in range(num_orders):
        # Random customer
        customer_email = random.choice(SAMPLE_CUSTOMERS)
        
        # Random number of items per order (1-5)
        num_items = random.randint(1, 5)
        order_items = random.sample(MENU_ITEMS, num_items)
        
        # Calculate total
        total_value = sum(item["price"] for item in order_items)
        
        # Random date within last 30 days with realistic hour distribution
        days_back = random.randint(0, 30)
        hour = get_weighted_hour()
        minute = random.randint(0, 59)
        
        order_date = base_date + timedelta(
            days=days_back, 
            hours=hour, 
            minutes=minute
        )
        
        order_data = {
            "email": customer_email,
            "total_value": round(total_value, 2),
            "items": order_items,
            "date": order_date,
            "hour": hour  # Store hour for logging
        }
        orders_data.append(order_data)
    
    # Log hourly distribution for verification
    hourly_counts = {}
    for order in orders_data:
        hour = order["hour"]
        hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
    
    logger.info("📊 Generated orders by hour:")
    for hour in sorted(hourly_counts.keys()):
        logger.info(f"   {hour:02d}:00 - {hourly_counts[hour]} orders")
    
    logger.info(f"Generated sample data for {num_orders} orders across {len(hourly_counts)} different hours")
    return orders_data

def insert_sample_data(orders_data):
    """Insert sample data into database."""
    logger.info("Starting sample data insertion...")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        inserted_master_orders = 0
        inserted_order_items = 0
        
        for order_data in orders_data:
            try:
                # Insert master order
                logger.debug(f"Inserting master order for {order_data['email']}")
                cursor.execute("""
                    INSERT INTO master_order (email, total_order_value, created_at)
                    VALUES (%s, %s, %s)
                    RETURNING id
                """, (order_data["email"], order_data["total_value"], order_data["date"]))
                
                master_order_id = cursor.fetchone()[0]
                inserted_master_orders += 1
                
                logger.debug(f"Created master order ID: {master_order_id}")
                
                # Insert order items
                for item in order_data["items"]:
                    logger.debug(f"Inserting order item: {item['name']}")
                    cursor.execute("""
                        INSERT INTO orders (order_id, order_item, item_price, created_at)
                        VALUES (%s, %s, %s, %s)
                    """, (master_order_id, item["name"], item["price"], order_data["date"]))
                    
                    inserted_order_items += 1
                
                logger.info(f"✓ Order {master_order_id} for {order_data['email']} - ${order_data['total_value']:.2f} ({len(order_data['items'])} items) at {order_data['date'].strftime('%H:%M')}")
                
            except psycopg2.Error as e:
                log_error_with_context(e, f"inserting order for {order_data['email']}")
                logger.error(f"Failed to insert order for {order_data['email']}")
                raise
        
        cursor.close()
        conn.close()
        
        logger.info(f"✅ Successfully inserted {inserted_master_orders} master orders")
        logger.info(f"✅ Successfully inserted {inserted_order_items} order items")
        
        log_database_operation("INSERT", "master_order", f"{inserted_master_orders} records inserted")
        log_database_operation("INSERT", "orders", f"{inserted_order_items} records inserted")
        
        return inserted_master_orders, inserted_order_items
        
    except Exception as e:
        log_error_with_context(e, "inserting sample data")
        raise

def verify_data_insertion():
    """Verify that data was inserted correctly."""
    logger.info("Verifying data insertion...")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Count master orders
        cursor.execute("SELECT COUNT(*) FROM master_order")
        master_order_count = cursor.fetchone()[0]
        
        # Count order items
        cursor.execute("SELECT COUNT(*) FROM orders")
        order_items_count = cursor.fetchone()[0]
        
        # Get some sample data
        cursor.execute("""
            SELECT mo.id, mo.email, mo.total_order_value, COUNT(o.id) as item_count
            FROM master_order mo
            LEFT JOIN orders o ON mo.id = o.order_id
            GROUP BY mo.id, mo.email, mo.total_order_value
            ORDER BY mo.id
            LIMIT 5
        """)
        sample_orders = cursor.fetchall()
        
        # Get popular items
        cursor.execute("""
            SELECT order_item, COUNT(*) as order_count, AVG(item_price) as avg_price
            FROM orders
            GROUP BY order_item
            ORDER BY order_count DESC
            LIMIT 5
        """)
        popular_items = cursor.fetchall()
        
        # Get hourly distribution
        cursor.execute("""
            SELECT EXTRACT(HOUR FROM created_at) as hour, COUNT(*) as order_count
            FROM master_order
            GROUP BY EXTRACT(HOUR FROM created_at)
            ORDER BY hour
        """)
        hourly_distribution = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        logger.info(f"📊 Data Verification Results:")
        logger.info(f"   Master Orders: {master_order_count}")
        logger.info(f"   Order Items: {order_items_count}")
        
        logger.info(f"📝 Sample Orders:")
        for order in sample_orders:
            logger.info(f"   Order {order[0]}: {order[1]} - ${order[2]:.2f} ({order[3]} items)")
        
        logger.info(f"🍕 Most Popular Items:")
        for item in popular_items:
            logger.info(f"   {item[0]}: {item[1]} orders, avg ${item[2]:.2f}")
        
        logger.info(f"⏰ Hourly Order Distribution:")
        for hour_data in hourly_distribution:
            hour = int(hour_data[0])
            count = hour_data[1]
            logger.info(f"   {hour:02d}:00 - {count} orders")
        
        logger.info("✅ Data verification completed successfully")
        return True
        
    except Exception as e:
        log_error_with_context(e, "verifying data insertion")
        return False

def load_sample_data(num_orders=100, clear_existing=True):
    """Main function to load sample data."""
    logger.info("=== Restaurant Sample Data Loader ===")
    logger.info(f"Loading {num_orders} sample orders...")
    
    try:
        if clear_existing:
            clear_existing_data()
        
        # Generate sample data
        orders_data = generate_sample_orders(num_orders)
        
        # Insert data
        master_orders, order_items = insert_sample_data(orders_data)
        
        # Verify insertion
        verification_success = verify_data_insertion()
        
        if verification_success:
            logger.info("🎉 Sample data loading completed successfully!")
            logger.info(f"📈 Summary: {master_orders} orders with {order_items} items loaded")
        else:
            logger.warning("⚠️ Data loading completed but verification failed")
        
        return True
        
    except KeyboardInterrupt:
        logger.info("Sample data loading interrupted by user")
        return False
    except Exception as e:
        logger.error(f"❌ Sample data loading failed: {str(e)}")
        logger.error("Please check the logs for more details")
        return False

if __name__ == "__main__":
    # You can customize these parameters
    NUM_ORDERS = int(input(">> How many records should we populate in the database? "))  # Number of sample orders to create (increased for better hourly distribution)
    CLEAR_EXISTING = True  # Whether to clear existing data first
    
    success = load_sample_data(num_orders=NUM_ORDERS, clear_existing=CLEAR_EXISTING)
    
    if success:
        logger.info("Sample data loader finished successfully")
    else:
        logger.error("Sample data loader failed")
        exit(1)