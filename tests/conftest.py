import pytest
import streamlit as st


@pytest.fixture(autouse=True, scope="function")
def setup_streamlit_session_state():
    class MockSessionState:
        def __init__(self):
            self._state = {}

        def __contains__(self, key):
            return key in self._state

        def __setattr__(self, key, value):
            if key.startswith("_"):
                super().__setattr__(key, value)
            else:
                self._state[key] = value

        def __getattr__(self, key):
            return self._state.get(key)

    if not hasattr(st, "session_state") or st.session_state is None:
        st.session_state = MockSessionState()

    required_keys = [
        "discovered_accounts",
        "linked_accounts",
        "selected_account_ids",
        "current_active_account",
        "temp_accounts",
        "live_account_warning_accepted",
        "pending_activation",
    ]
    for key in required_keys:
        if not hasattr(st.session_state, key):
            default_value = [] if key.endswith("_accounts") or key.endswith("_ids") else None
            setattr(st.session_state, key, default_value)

    yield st.session_state
