"""
Example program demonstrating routines and channels for database processing.

This program:
1. Reads JSON data from a SQLite database (reader routine)
2. Flattens the JSON data (processor routines)
3. Writes flattened data to new tables (writer routine)

Architecture:
    [Reader] -> read_channel -> [Processors] -> write_channel -> [Writer]
"""
import sqlite3
import json
import time
from routine import routine, Channel


def flatten_json(data, parent_key='', sep='_'):
    """
    Flatten a nested JSON object into a flat dictionary.
    
    Example: 
        {'a': {'b': 1, 'c': 2}} -> {'a_b': 1, 'a_c': 2}
    """
    items = []
    for k, v in data.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_json(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            # Convert lists to JSON strings for simplicity
            items.append((new_key, json.dumps(v)))
        else:
            items.append((new_key, v))
    return dict(items)


def reader_routine(db_path, read_channel):
    """
    Read records from the database and send them to the read channel.
    Sends None (sentinel) when done.
    """
    print("[Reader] Starting...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute('SELECT table_name, id, content FROM json_source')
    
    count = 0
    for table_name, record_id, content in cursor:
        # Parse JSON and send to channel
        data = json.loads(content)
        read_channel.send({
            'table_name': table_name,
            'id': record_id,
            'data': data
        })
        count += 1
        if count % 50 == 0:
            print(f"[Reader] Sent {count} records...")
    
    # Send sentinel value to signal completion
    print(f"[Reader] Sending sentinel after {count} records")
    read_channel.send(None)
    
    conn.close()
    print(f"[Reader] Finished reading {count} records")


def processor_routine(worker_id, read_channel, write_channel):
    """
    Process records: flatten JSON and send to write channel.
    Stops when it receives None (sentinel).
    """
    print(f"[Processor {worker_id}] Starting...")
    count = 0
    
    while True:
        # Get a record to process (blocking)
        record = read_channel.recv()
        
        # Check for sentinel (end of data)
        if record is None:
            # Pass sentinel to next processor
            read_channel.send(None)
            print(f"[Processor {worker_id}] Received sentinel after {count} records, stopping...")
            break
        
        # Flatten the JSON data
        flattened = flatten_json(record['data'])
        
        # Send to writer
        write_channel.send({
            'table_name': record['table_name'],
            'id': record['id'],
            'flattened_data': flattened
        })
        count += 1
    
    # Send sentinel to writer to signal we're done
    write_channel.send(None)
    
    print(f"[Processor {worker_id}] Processed {count} records, sent sentinel to writer")


def writer_routine(db_path, write_channel, num_processors):
    """
    Write flattened data to new tables in the database.
    Stops when it receives None (sentinel) from all processors.
    """
    print(f"[Writer] Starting, expecting {num_processors} sentinels...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Track which tables we've created
    created_tables = set()
    count = 0
    sentinel_count = 0
    
    while True:
        # Get a record to write (blocking)
        record = write_channel.recv()
        
        # Check for sentinel
        if record is None:
            sentinel_count += 1
            print(f"[Writer] Received sentinel {sentinel_count}/{num_processors}")
            if sentinel_count >= num_processors:
                print(f"[Writer] All sentinels received, stopping...")
                break
            else:
                continue
        
        table_name = f"{record['table_name']}_flattened"
        record_id = record['id']
        flattened_data = record['flattened_data']
        
        # Create table if it doesn't exist
        if table_name not in created_tables:
            cursor.execute(f'''
                CREATE TABLE IF NOT EXISTS {table_name} (
                    id TEXT PRIMARY KEY,
                    data TEXT NOT NULL
                )
            ''')
            created_tables.add(table_name)
        
        # Insert flattened data as JSON
        cursor.execute(
            f'INSERT OR REPLACE INTO {table_name} (id, data) VALUES (?, ?)',
            (record_id, json.dumps(flattened_data))
        )
        count += 1
        
        # Commit every 10 records
        if count % 10 == 0:
            conn.commit()
    
    conn.commit()
    conn.close()
    print(f"[Writer] Wrote {count} records to {len(created_tables)} tables")


def main():
    """Main program demonstrating concurrent database processing"""
    print("Starting main()...")
    db_path = 'examples/sample_data.db'
    
    print("Starting JSON data processing pipeline...")
    print("=" * 60)
    
    # Create channels for communication
    print("Creating channels...")
    read_channel = Channel(buffer=None)   # Unlimited buffer
    write_channel = Channel(buffer=None)  # Unlimited buffer
    print(f"Channels created with unlimited buffer")
    
    # Start routines
    start_time = time.time()
    
    # Start reader
    print("Starting reader routine...")
    reader = routine(reader_routine, db_path, read_channel)
    print("Reader routine started")
    
    # Start multiple processors (parallel processing!)
    num_processors = 4
    processors = [
        routine(processor_routine, i, read_channel, write_channel)
        for i in range(num_processors)
    ]
    
    # Start writer
    writer = routine(writer_routine, db_path, write_channel, num_processors)
    
    print(f"Started pipeline with {num_processors} processor routines")
    print()
    
    # Wait for all routines to finish
    # They will auto-stop when they detect no more data
    reader.result()
    
    for p in processors:
        p.result()
    
    writer.result()
    
    elapsed = time.time() - start_time
    
    print()
    print("=" * 60)
    print(f"Processing complete in {elapsed:.2f} seconds")
    
    # Show results
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%_flattened'"
    )
    tables = cursor.fetchall()
    
    print(f"\nCreated {len(tables)} flattened tables:")
    for (table_name,) in tables:
        cursor.execute(f'SELECT COUNT(*) FROM {table_name}')
        count = cursor.fetchone()[0]
        print(f"  {table_name}: {count} records")
    
    conn.close()


if __name__ == '__main__':
    main()
