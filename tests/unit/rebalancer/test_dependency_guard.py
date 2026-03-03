from importlib.util import find_spec


def test_ib_async_is_installed():
    assert find_spec("ib_async") is not None
