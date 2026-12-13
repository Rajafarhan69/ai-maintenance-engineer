"""AI Maintenance Engineer for Pakistani Factories.

Run:  streamlit run app.py

The new web interface (web/) is served at the site root, with its JSON API under /api.
The original Streamlit interface (classic_app.py) runs inside the same server.
"""
import threading

import streamlit as st

from server.api import routes, warm_up

threading.Thread(target=warm_up, daemon=True).start()

app = st.App("classic_app.py", routes=routes)
