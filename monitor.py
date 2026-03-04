import psutil
import psycopg2
from psycopg2.extras import RealDictCursor
import time
import datetime
import boto3

class PostgresDataCollector:
    def __init__(self, dsn="postgresql://localhost:5432/postgres", aws_rds_instance_id=None, aws_region="us-east-1"):
        self.dsn = dsn
        self.aws_rds_instance_id = aws_rds_instance_id
        self.aws_region = aws_region
        self.conn = None
        self.cloudwatch = None
        if self.aws_rds_instance_id:
            try:
                self.cloudwatch = boto3.client('cloudwatch', region_name=self.aws_region)
            except Exception:
                pass
        
    def _get_connection(self):
        try:
            if not self.conn or self.conn.closed:
                self.conn = psycopg2.connect(self.dsn)
                self.conn.autocommit = True
            return self.conn
        except Exception as e:
            return None

    def get_system_metric(self):
        """Returns the CPU Utilization if AWS RDS is configured, else total Resident Set Size of local postgres in MB."""
        if self.aws_rds_instance_id and self.cloudwatch:
            try:
                now = datetime.datetime.utcnow()
                response = self.cloudwatch.get_metric_statistics(
                    Namespace='AWS/RDS',
                    MetricName='CPUUtilization',
                    Dimensions=[
                        {
                            'Name': 'DBInstanceIdentifier',
                            'Value': self.aws_rds_instance_id
                        },
                    ],
                    StartTime=now - datetime.timedelta(minutes=5),
                    EndTime=now,
                    Period=60,
                    Statistics=['Average']
                )
                if response['Datapoints']:
                    latest = sorted(response['Datapoints'], key=lambda x: x['Timestamp'])[-1]
                    return latest['Average'], "AWS RDS CPU Utilization (%)"
                return 0.0, "AWS RDS CPU Utilization (%)"
            except Exception as e:
                return 0.0, f"AWS RDS CPU Error"
        else:
            total_rss = 0
            try:
                for proc in psutil.process_iter(['name', 'memory_info']):
                    if proc.info['name'] and 'postgres' in proc.info['name'].lower():
                        # RSS in bytes
                        rss = proc.info.get('memory_info', getattr(proc, 'memory_info', lambda: None)())
                        if rss:
                            total_rss += rss.rss
                return total_rss / (1024 * 1024), "Local Postgres RAM (MB)"
            except Exception as e:
                return 0.0, "Local Postgres RAM (MB)"

    def get_db_stats(self):
        """Returns connection count, size, and active queries."""
        conn = self._get_connection()
        if not conn:
            return {
                "active_connections": 0,
                "db_size": "N/A",
                "active_queries": [],
                "error": "Failed to connect to database."
            }
            
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get connection count
                cur.execute("SELECT count(*) FROM pg_stat_activity WHERE state IS NOT NULL;")
                res = cur.fetchone()
                active_connections = res['count'] if res else 0
                
                # Get DB Size (current database)
                cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()));")
                db_size = cur.fetchone()['pg_size_pretty']
                
                # Get Active Queries sorted by duration
                query = """
                    SELECT 
                        pid, 
                        usename, 
                        state, 
                        extract(epoch from (now() - query_start)) as duration_seconds,
                        query
                    FROM pg_stat_activity
                    WHERE state IN ('active', 'idle in transaction') 
                      AND pid <> pg_backend_pid()
                    ORDER BY duration_seconds DESC NULLS LAST
                    LIMIT 20;
                """
                cur.execute(query)
                active_queries = cur.fetchall()
                
                return {
                    "active_connections": active_connections,
                    "db_size": db_size,
                    "active_queries": active_queries,
                    "error": None
                }
        except Exception as e:
            if self.conn:
                try:
                    self.conn.close()
                except:
                    pass
                self.conn = None
            return {
                "active_connections": 0,
                "db_size": "N/A",
                "active_queries": [],
                "error": str(e)
            }
