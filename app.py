"""AI Maintenance Engineer for Pakistani Factories.

Run:  streamlit run app.py

The web interface (web/) and its JSON API live under /ui/. The original Streamlit interface is
classic_app.py.

- `streamlit run app.py` finds the st.App below: / goes to the web app, /classic is the classic page.
- Hosts that run this file as a plain Streamlit script (Streamlit Community Cloud) skip st.App: there
  the classic page is at the root and the web app is added at /ui/ (attach_to_streamlit).
"""
import runpy
from pathlib import Path

import streamlit as st

if __name__ == "__main__":
    # Plain script run (Streamlit Cloud): add the web app at /ui/ to the running server, then show the
    # original Streamlit interface here. If adding fails, the classic interface still works.
    try:
        import importlib

        import server.api as _api

        if not hasattr(_api, "attach_to_streamlit"):  # code updated in a running process: reload it
            _api = importlib.reload(_api)
        _api.attach_to_streamlit()
    except Exception:  # never let the web app stop the classic page from loading
        pass
    runpy.run_path(str(Path(__file__).with_name("classic_app.py")), run_name="__main__")
else:
    # Imported by `streamlit run` as an ASGI app: web interface + API + classic UI.
    import threading

    from server.api import routes, warm_up

    threading.Thread(target=warm_up, daemon=True).start()
    app = st.App("classic_app.py", routes=routes)
