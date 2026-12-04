"""Test settings, applied before api.main is imported."""
import os
import tempfile

os.environ.setdefault("QUOMMS_TEST_TOOLS", "1")
os.environ.setdefault("QUOMMS_RUNS_DIR", tempfile.mkdtemp(prefix="quomms-runs-"))
os.environ.setdefault("QUOMMS_SELFTEST_CAP", "1.5")
os.environ.setdefault("QUOMMS_MAX_QUEUED_PER_CLIENT", "50")
# the engine tests start many jobs in a row; the security tests lower these themselves
os.environ.setdefault("QUOMMS_JOB_RATE_PER_MIN", "100000")
os.environ.setdefault("QUOMMS_RATE_PER_MIN", "1000000")
