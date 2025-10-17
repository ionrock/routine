"""
Create a sample SQLite database with JSON data for the example program.

Schema: (table TEXT, id TEXT, content TEXT)
where content is JSON data
"""
import sqlite3
import json
import random
from datetime import datetime, timedelta


def create_sample_data():
    """Generate sample JSON data for different entity types"""
    
    # Sample users
    users = []
    for i in range(50):
        users.append({
            'table': 'users',
            'id': f'user_{i}',
            'content': json.dumps({
                'name': f'User {i}',
                'email': f'user{i}@example.com',
                'age': random.randint(18, 80),
                'city': random.choice(['New York', 'London', 'Tokyo', 'Paris', 'Sydney']),
                'signup_date': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
                'preferences': {
                    'newsletter': random.choice([True, False]),
                    'theme': random.choice(['light', 'dark', 'auto'])
                }
            })
        })
    
    # Sample orders
    orders = []
    for i in range(100):
        orders.append({
            'table': 'orders',
            'id': f'order_{i}',
            'content': json.dumps({
                'user_id': f'user_{random.randint(0, 49)}',
                'order_date': (datetime.now() - timedelta(days=random.randint(1, 180))).isoformat(),
                'total_amount': round(random.uniform(10.0, 500.0), 2),
                'status': random.choice(['pending', 'shipped', 'delivered', 'cancelled']),
                'items': [
                    {
                        'product_id': f'prod_{random.randint(1, 20)}',
                        'quantity': random.randint(1, 5),
                        'price': round(random.uniform(5.0, 100.0), 2)
                    }
                    for _ in range(random.randint(1, 4))
                ],
                'shipping_address': {
                    'street': f'{random.randint(1, 999)} Main St',
                    'city': random.choice(['New York', 'London', 'Tokyo', 'Paris', 'Sydney']),
                    'postal_code': f'{random.randint(10000, 99999)}'
                }
            })
        })
    
    # Sample products
    products = []
    categories = ['Electronics', 'Clothing', 'Books', 'Home & Garden', 'Sports']
    for i in range(30):
        products.append({
            'table': 'products',
            'id': f'prod_{i}',
            'content': json.dumps({
                'name': f'Product {i}',
                'category': random.choice(categories),
                'price': round(random.uniform(5.0, 200.0), 2),
                'in_stock': random.choice([True, False]),
                'stock_quantity': random.randint(0, 100),
                'specifications': {
                    'weight': round(random.uniform(0.1, 10.0), 2),
                    'dimensions': {
                        'length': random.randint(5, 50),
                        'width': random.randint(5, 50),
                        'height': random.randint(5, 50)
                    }
                },
                'ratings': {
                    'average': round(random.uniform(1.0, 5.0), 1),
                    'count': random.randint(0, 500)
                }
            })
        })
    
    return users + orders + products


def create_database(db_path='examples/sample_data.db'):
    """Create the SQLite database with sample data"""
    
    # Remove existing database if it exists
    import os
    if os.path.exists(db_path):
        os.remove(db_path)
    
    # Create connection
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create source table
    cursor.execute('''
        CREATE TABLE json_source (
            table_name TEXT NOT NULL,
            id TEXT NOT NULL,
            content TEXT NOT NULL,
            PRIMARY KEY (table_name, id)
        )
    ''')
    
    # Insert sample data
    sample_data = create_sample_data()
    for row in sample_data:
        cursor.execute(
            'INSERT INTO json_source (table_name, id, content) VALUES (?, ?, ?)',
            (row['table'], row['id'], row['content'])
        )
    
    conn.commit()
    
    # Print statistics
    cursor.execute('SELECT table_name, COUNT(*) as count FROM json_source GROUP BY table_name')
    stats = cursor.fetchall()
    
    print(f"Created database: {db_path}")
    print("\nData statistics:")
    for table_name, count in stats:
        print(f"  {table_name}: {count} records")
    
    conn.close()


if __name__ == '__main__':
    create_database()
