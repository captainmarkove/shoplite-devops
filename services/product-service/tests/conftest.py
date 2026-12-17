import os
import sys

# Unit tests run without a database: skip schema creation at import time.
os.environ["INIT_DB"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
