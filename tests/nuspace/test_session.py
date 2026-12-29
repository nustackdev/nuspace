"""The session pipe by itself: a server with windows, and programs elsewhere that draw on them."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from contextlib import suppress
from types import SimpleNamespace

import pytest
import pytest_asyncio
from window import Window, free_port, until

import nu
import nustd.ui as ui
from nuspace.session import ConnectedSession, SessionPipeRef, served_sessions
from nustd.ui.core import WsSession
from nustd.ws_server import SessionId, listen, run_once, session_for, sessions_fold


pytestmark = pytest.mark.timeout(60)

PLACE = [("box", "Box", {}), ("inner", "Box", {})]


@pytest_asyncio.fixture
async def served():
    """A window that shows its id and the address of the pipe, and the streams that come in there."""
    port, streams = free_port(), {}

    @nu.host
    def Streams(pipe):  # noqa: N802
        streams["all"] = pipe._workers
        return pipe.address

    shows = ui.TextRef("sid").set(SessionId.sid) >> ui.TextRef("at").set(Streams(SessionPipeRef()))
    program = nu.With(
        listen(session_cls=WsSession, port=port, open_browser=False),
        served_sessions("127.0.0.1:0"),
        body=sessions_fold(lambda sid: session_for(sid, run_once(shows >> nu.Park()))),
    )
    task = asyncio.create_task(nu.arun(program))
    window = Window(port)

    async def opened():
        while True:
            assert not task.done()
            with suppress(OSError):
                return await window.__aenter__()
            await asyncio.sleep(0.05)

    await opened()
    await until(lambda: "at" in window.drawn(()), "the address")
    said = window.drawn(())
    yield SimpleNamespace(window=window, streams=streams, address=said["at"], sid=said["sid"])
    await window.__aexit__()
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


async def test_what_draws_inside_another_shares_its_stream(served):
    window, given = served.window, (served.address, served.sid)
    one, two = ui.TextRef("one"), ui.TextRef("two")
    inside = ConnectedSession(*given, PLACE, body=ui.boot(two) >> two.set("2") >> nu.Park())
    both = one.set("1") >> nu.ParallelAsync(inside, nu.Park())
    task = asyncio.create_task(nu.arun(ConnectedSession(*given, body=both)))
    await until(lambda: window.tree.get(("box", "inner", "two"), {}).get("value") == "2")
    # What clears all there is clears its own place only.
    assert window.tree[("one",)]["value"] == "1"
    assert len(served.streams["all"]) == 1
    # One that is not inside has its own.
    other = asyncio.create_task(nu.arun(ConnectedSession(*given, body=one.set("3") >> nu.Park())))
    await until(lambda: window.tree[("one",)]["value"] == "3")
    assert len(served.streams["all"]) == 2
    for each in (task, other):
        each.cancel()
    await asyncio.wait([task, other])
    await until(lambda: not served.streams["all"])


async def test_an_event_reaches_who_draws(served):
    text, said = ui.InputRef("text"), ui.TextRef("said")
    program = text.set("a") >> nu.ReactEvery(text.on_change(), lambda _: said.set(text))
    connected = ConnectedSession(served.address, served.sid, PLACE, body=program)
    task = asyncio.create_task(nu.arun(connected))
    at = ("box", "inner", "text")
    await until(lambda: at in served.window.tree)
    await served.window.says(at, "change", value="b")
    await until(lambda: served.window.drawn(at[:-1]).get("said") == "b")
    task.cancel()
    await asyncio.wait([task])
    # The browser is told that nobody listens any more.
    await until(lambda: any(frame.op == "unwatch" for frame in served.window.frames))


async def test_a_window_that_has_gone_is_waited_out_and_a_failure_is_raised(served):
    given = served.address, served.sid
    with pytest.raises(ValueError, match="mine"):
        await nu.arun(ConnectedSession(*given, body=nu.raise_(ValueError, "mine")))
    count = ui.TextRef("count")
    draws = asyncio.create_task(
        nu.arun(ConnectedSession(*given, body=nu.ForeverDo(count.set("on"))))
    )
    await until(lambda: "count" in served.window.drawn(()))
    await served.window._socket.close()
    late = asyncio.create_task(nu.arun(ConnectedSession(*given, body=count.set("late"))))
    done, waiting = await asyncio.wait([draws, late], timeout=1)
    assert not done
    for each in waiting:
        each.cancel()
    await asyncio.wait(waiting)


async def test_where_nothing_is_served_it_says_so():
    address = f"127.0.0.1:{free_port()}"
    with pytest.raises(ConnectionError, match="No windows are served"):
        await nu.arun(ConnectedSession(address, "x", body=nu.Noop()))
    assert (await nu.arun(ConnectedSession(address, "x", given=False, body=nu.Int(5))))[0] == 5


def test_it_loads_no_web_server_and_nothing_of_a_space():
    # Without the package around it, which imports the Pages.
    code = """
import sys, types
from importlib.util import find_spec
around = types.ModuleType("nuspace")
around.__path__ = find_spec("nuspace").submodule_search_locations
sys.modules["nuspace"] = around
import nuspace.session
print(*sorted({name.split(".")[0] for name in sys.modules}))
print(*(name for name in sys.modules if name.startswith("nuspace.")))
"""
    ran = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)  # noqa: S603
    loaded, ours = map(str.split, ran.stdout.splitlines())
    assert not {"starlette", "uvicorn", "nucell", "nucell_std"} & set(loaded)
    assert all(name.startswith("nuspace.session") for name in ours)
