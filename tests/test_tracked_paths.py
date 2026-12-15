"""The tracked paths, as a disk that ignores case sees them (the default on macOS and Windows)."""
import collections
import os
import subprocess
import unicodedata

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_no_two_tracked_paths_differ_only_in_case():
    # Two such paths are one file, or one folder, on that disk: the checkout loses one and the build fails.
    if not os.path.exists(os.path.join(ROOT, ".git")):
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, check=True).stdout
    spelled = collections.defaultdict(set)
    for path in filter(None, out.decode().split("\0")):
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            spelled[unicodedata.normalize("NFC", prefix).casefold()].add(prefix)
    assert sorted(sorted(s) for s in spelled.values() if len(s) > 1) == []
