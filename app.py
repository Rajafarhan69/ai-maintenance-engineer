"""AI Maintenance Engineer for Pakistani Factories.

Run:  streamlit run app.py

Locally, `streamlit run app.py` finds the st.App below and serves the new web interface (web/) at the
site root, its JSON API under /api, and the original Streamlit interface (classic_app.py) at /classic.

Hosts that run this file as a plain Streamlit script (Streamlit Community Cloud) skip st.App; there
this file simply runs the original Streamlit interface, so the app always works.
"""
import runpy
from pathlib import Path

import streamlit as st

if __name__ == "__main__":
    # Plain script run: show the original Streamlit interface.
    runpy.run_path(str(Path(__file__).with_name("classic_app.py")), run_name="__main__")
else:
    # Imported by `streamlit run` as an ASGI app: web interface + API + classic UI.
    import threading

    from server.api import routes, warm_up

    threading.Thread(target=warm_up, daemon=True).start()
    app = st.App("classic_app.py", routes=routes)
