"""Build the synthetic system tables in a local Spark session, run the audit and write examples/.

    pip install -e ".[dev]"
    python scripts/generate_example_report.py
"""

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyspark.sql import SparkSession  # noqa: E402

from cost_audit import AuditConfig, run_audit, synthetic  # noqa: E402
from cost_audit.report import write_report  # noqa: E402


def main() -> None:
    wh = tempfile.mkdtemp(prefix="cost-audit-wh-")
    spark = (SparkSession.builder.master("local[2]").appName("cost-audit-example")
             .config("spark.ui.enabled", "false")
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "4")
             .config("spark.sql.warehouse.dir", wh)
             .config("spark.driver.extraJavaOptions", f"-Dderby.system.home={wh}")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        synthetic.create_tables(spark)
        cfg = AuditConfig(catalog="spark_catalog", end_date=synthetic.WINDOW_END,
                          lookback_days=synthetic.LOOKBACK_DAYS)
        result = run_audit(spark, cfg)
        paths = write_report(result, str(ROOT / "examples"), basename="example_report")
        print(paths)
    finally:
        spark.stop()
        shutil.rmtree(wh, ignore_errors=True)


if __name__ == "__main__":
    main()
