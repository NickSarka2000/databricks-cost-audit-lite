import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cost_audit import AuditConfig, run_audit, synthetic  # noqa: E402


@pytest.fixture(scope="session")
def spark():
    from pyspark.sql import SparkSession

    wh = tempfile.mkdtemp(prefix="cost-audit-test-")
    session = (SparkSession.builder.master("local[2]").appName("cost-audit-tests")
               .config("spark.ui.enabled", "false")
               .config("spark.sql.session.timeZone", "UTC")
               .config("spark.sql.shuffle.partitions", "4")
               .config("spark.sql.warehouse.dir", wh)
               .config("spark.driver.extraJavaOptions", f"-Dderby.system.home={wh}")
               .getOrCreate())
    session.sparkContext.setLogLevel("ERROR")
    synthetic.create_tables(session)
    yield session
    session.stop()
    shutil.rmtree(wh, ignore_errors=True)


@pytest.fixture(scope="session")
def config():
    return AuditConfig(catalog="spark_catalog", end_date=synthetic.WINDOW_END,
                       lookback_days=synthetic.LOOKBACK_DAYS)


@pytest.fixture(scope="session")
def result(spark, config):
    return run_audit(spark, config)
