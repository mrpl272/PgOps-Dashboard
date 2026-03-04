# PgOps-Dashboard

PgOps-Dashboard is a terminal-based user interface (TUI) for monitoring PostgreSQL database performance. Built with Textual, it provides a real-time, sleek dashboard of active queries, database size, and system resource utilization right in your terminal.

## Features

- **Real-time Query Monitoring**: Inspect active connections, database connection states, and long-running queries sorted by duration.
- **Dynamic Resource Plotting**:
  - **Local Databases**: Automatically monitors the RAM usage (Resident Set Size) of all local PostgreSQL processes utilizing `psutil`.
  - **AWS RDS Integration**: Connect to an AWS RDS instance and monitor its `CPUUtilization` seamlessly relying on CloudWatch metrics via `boto3`.
- **Built-in Load Tester**: Includes an asynchronous stress testing script (`load_test.py`) to simulate database traffic (inserts, heavy reads, and slow queries) so you can watch the TUI react in real time.

## Installation

1. Clone the repository and navigate to the project directory:
   ```bash
   git clone <your-repo-url>
   cd PgOps-Dashboard
   ```

2. Create a virtual environment and install the required dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

## Usage

### Monitoring a Local Database

By default, running the application connects to a standard local Postgres instance (`postgresql://localhost:5432/postgres`) and plots its active memory footprint:

```bash
python main.py
```

### Monitoring an AWS RDS Database

You can point the monitor to an external RDS instance. Providing the `--aws-rds-instance-id` argument dynamically alters the application to fetch and display AWS CloudWatch CPU metrics instead of local RAM statistics.

*Note: Ensure your AWS credentials are properly configured in your environment (e.g., via `aws configure`).*

```bash
python main.py \
  --dsn "postgresql://user:pass@my-aws-db.us-east-1.rds.amazonaws.com:5432/mydb" \
  --aws-rds-instance-id my-aws-db \
  --aws-region us-east-1
```

### Running the Load Tester

To test the resilience of your database or just watch the monitoring UI light up, run the `load_test.py` script. It initializes a temporary `stress_test` table and spawns asynchronous workers.

**Testing a local database:**
```bash
python load_test.py --workers 20
```

**Testing an external/AWS database:**
```bash
python load_test.py \
  --dsn "postgresql://user:pass@mydb.rds.amazonaws.com:5432/mydb" \
  --workers 50
```

## Requirements

- `textual` >= 0.52.1
- `textual-plotext` >= 0.2.1
- `psycopg2-binary` >= 2.9.9
- `psutil` >= 5.9.8
- `boto3` >= 1.34.0
