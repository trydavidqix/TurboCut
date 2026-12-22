"""Offline tests: every test runs on made-up data in a throwaway folder. No network, no account, no video is touched."""
import os
import tempfile

os.environ["TURBOCUT_DATA"] = tempfile.mkdtemp(prefix="turbocut-tests-")
