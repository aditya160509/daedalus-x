"""The helper process returns results and errors faithfully, and gives its memory back."""

import os
import time

import pytest

from daedalus.offload import Helper


def test_work_runs_elsewhere_and_the_process_exits_when_idle() -> None:
    helper = Helper(idle_s=0.3)
    first = helper.call("os:getpid")
    assert first != os.getpid()
    assert helper.call("os:getpid") == first  # warm for a burst of requests
    deadline = time.monotonic() + 10
    while helper.running and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not helper.running
    with pytest.raises(ProcessLookupError):
        os.kill(first, 0)
    assert helper.call("os:getpid") != first


def test_errors_come_back_unchanged(tmp_path) -> None:
    with pytest.raises(FileNotFoundError, match="missing"):
        Helper(idle_s=0.1).call("os:stat", str(tmp_path / "missing"))
