import asyncio
import time
import argparse
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, DataTable, Label
from textual_plotext import PlotextPlot
from monitor import PostgresDataCollector

class ErrorDisplay(Static):
    pass

class HeaderStats(Static):
    def update_stats(self, connections: int, size: str):
        self.update(f"Active Connections: [bold green]{connections}[/] | DB Size: [bold blue]{size}[/]")

class RAMPlot(PlotextPlot):
    def on_mount(self) -> None:
        self.plt.title("Postgres Processes total RAM (MB)")
        self.plt.ylabel("MB")
        self.plt.xlabel("Time (s)")
        self.plt.theme("dark")
        self.y_data = [0] * 60
        self.x_data = list(range(-60, 0))
        self.refresh_plot()

    def update_data(self, new_ram_mb: float):
        self.y_data.pop(0)
        self.y_data.append(new_ram_mb)
        self.refresh_plot()
        
    def refresh_plot(self):
        self.plt.clear_data()
        self.plt.plot(self.x_data, self.y_data, color="cyan")
        self.refresh()

class PgOpsDashboardApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }
    HeaderStats {
        content-align: center middle;
        height: 3;
        background: $boost;
        border: solid $accent;
        margin: 1;
    }
    .top-panel {
        height: 1fr;
        min-height: 15;
    }
    .bottom-panel {
        height: 2fr;
        min-height: 15;
    }
    DataTable {
        height: 1fr;
        border: solid $primary;
        margin: 1;
    }
    ErrorDisplay {
        display: none;
        color: red;
        border: solid red;
        margin: 1;
        padding: 1;
        background: $error;
        content-align: center middle;
        height: 3;
    }
    RAMPlot {
        border: solid $secondary;
        margin: 1;
    }
    """

    def __init__(self, dsn="postgresql://localhost:5432/postgres", aws_rds_instance_id=None, aws_region="us-east-1"):
        super().__init__()
        self.collector = PostgresDataCollector(dsn, aws_rds_instance_id, aws_region)
        self.table_initialized = False
        self.current_metric_title = ""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield ErrorDisplay()
        yield HeaderStats()
        with Container(classes="top-panel"):
            yield RAMPlot()
        with Container(classes="bottom-panel"):
            yield DataTable(id="queries-table")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("PID", "User", "State", "Duration (s)", "Query")
        table.cursor_type = "row"
        table.zebra_stripes = True
        self.table_initialized = True
        
        # Setup polling
        self.set_interval(1.0, self.update_dashboard)

    async def update_dashboard(self) -> None:
        # Fetch data asynchronously using thread to avoid blocking TUI event loop
        metric_val, metric_title = await asyncio.to_thread(self.collector.get_system_metric)
        db_stats = await asyncio.to_thread(self.collector.get_db_stats)

        # Handle UI errors
        error_display = self.query_one(ErrorDisplay)
        if db_stats["error"]:
            error_display.update(f"Database Error: {db_stats['error']}")
            error_display.styles.display = "block"
        else:
            error_display.styles.display = "none"
            
            # Update Header Stats
            header = self.query_one(HeaderStats)
            header.update_stats(db_stats["active_connections"], db_stats["db_size"])

            # Update Table
            table = self.query_one(DataTable)
            table.clear()
            for row in db_stats["active_queries"]:
                duration = round(row["duration_seconds"], 2) if row["duration_seconds"] is not None else 0.0
                state_color = "green" if row["state"] == "active" else "yellow"
                query_text = row["query"]
                if len(query_text) > 200:
                    query_text = query_text[:197] + "..."
                table.add_row(
                    str(row["pid"]),
                    str(row["usename"]),
                    f"[{state_color}]{row['state']}[/]",
                    f"{duration:.2f}s",
                    query_text
                )

        # Update Plot
        ram_plot = self.query_one(RAMPlot)
        if self.current_metric_title != metric_title:
            self.current_metric_title = metric_title
            ram_plot.plt.title(metric_title)
            if "%" in metric_title:
                ram_plot.plt.ylabel("%")
            else:
                ram_plot.plt.ylabel("MB")
        ram_plot.update_data(metric_val)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PgOps-Dashboard TUI")
    parser.add_argument("--dsn", type=str, default="postgresql://localhost:5432/postgres", help="Postgres connection string")
    parser.add_argument("--aws-rds-instance-id", type=str, help="AWS RDS Instance Identifier for CloudWatch metrics")
    parser.add_argument("--aws-region", type=str, default="us-east-1", help="AWS Region for CloudWatch")
    args = parser.parse_args()

    app = PgOpsDashboardApp(args.dsn, args.aws_rds_instance_id, args.aws_region)
    app.run()
