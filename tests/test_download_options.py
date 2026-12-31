"""A tool that downloads does nothing when it is asked for its options, or given one it does not know."""
import os
import sys
import urllib.request

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "state"))
import fetch  # noqa: E402
import fetch_cited  # noqa: E402
import fetch_held  # noqa: E402
import vigenza  # noqa: E402
from actref import ActId  # noqa: E402


@pytest.mark.parametrize("option", ["--help", "--lst", "--ref", "--li"])  # a shortened option is not the option
@pytest.mark.parametrize("tool", [fetch, fetch_cited, fetch_held, vigenza], ids=lambda t: t.__name__)
def test_no_request_is_made_for_an_option_the_tool_does_not_know(tool, option, monkeypatch, capsys):
    def request(*_, **__):
        pytest.fail("a request was made")
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", request)
    # the acts it wants are in a model that is not in the repository
    monkeypatch.setattr(fetch_cited, "wanted", lambda: [ActId(kind="legge", date="1990-01-01", year=1990, number=1)])
    monkeypatch.setattr("sys.argv", ["tool", option])
    with pytest.raises(SystemExit) as end:
        tool.main([option]) if tool is not vigenza else tool.main()
    assert end.value.code == (0 if option == "--help" else 2)
    printed = capsys.readouterr()
    assert "usage" in (printed.out if option == "--help" else printed.err)
