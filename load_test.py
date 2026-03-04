import asyncio
import psycopg2
import random
import time
import argparse

def init_db(dsn):
    print("Initializing test table...")
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS stress_test (
                id SERIAL PRIMARY KEY,
                data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
    conn.close()

async def worker(worker_id, dsn):
    """Worker task that simulates random database activity: inserts, heavy reads, and slow waits."""
    try:
        conn = psycopg2.connect(dsn)
        conn.autocommit = True
        
        operations = ["insert", "heavy_read", "slow_query"]
        
        while True:
            op = random.choice(operations)
            with conn.cursor() as cur:
                if op == "insert":
                    # Simple insert to build some table data
                    data = "A" * random.randint(100, 1000)
                    cur.execute("INSERT INTO stress_test (data) VALUES (%s)", (data,))
                    await asyncio.sleep(random.uniform(0.1, 0.5))
                    
                elif op == "heavy_read":
                    # A cross-join query that uses high RAM/CPU on larger tables
                    try:
                        cur.execute("""
                            SELECT count(*) 
                            FROM stress_test a 
                            CROSS JOIN stress_test b 
                            LIMIT 10000;
                        """)
                    except Exception as e:
                        pass
                    await asyncio.sleep(random.uniform(0.5, 2.0))
                    
                elif op == "slow_query":
                    # Uses pg_sleep to simulate a long-running transaction block
                    sleep_time = random.uniform(1.0, 5.0)
                    cur.execute("SELECT pg_sleep(%s);", (sleep_time,))
                    
            await asyncio.sleep(random.uniform(0.1, 1.0))
    except Exception as e:
        print(f"Worker {worker_id} failed: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()

async def main(num_workers, dsn):
    init_db(dsn)
    print(f"Starting {num_workers} async workers against {dsn}...")
    
    tasks = []
    for i in range(num_workers):
        tasks.append(asyncio.create_task(worker(i, dsn)))
        
    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        print("Test stopped.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=15, help="Number of concurrent workers")
    parser.add_argument("--dsn", type=str, default="postgresql://localhost:5432/demo_db", help="Postgres Connection String")
    args = parser.parse_args()
    
    try:
        asyncio.run(main(args.workers, args.dsn))
    except KeyboardInterrupt:
        print("\nStress test stopped by user.")
