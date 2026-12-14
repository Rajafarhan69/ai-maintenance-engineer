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
    attached = False
    try:
        import importlib

        import server.api as _api

        if not hasattr(_api, "attach_to_streamlit"):  # code updated in a running process: reload it
            _api = importlib.reload(_api)
        attached = bool(_api.attach_to_streamlit())
    except Exception:  # never let the web app stop the classic page from loading
        pass
    # Visitors of the main link go straight to the new interface. "?classic=1" keeps the old page.
    if attached and "classic" not in st.query_params:
        import streamlit.components.v1 as components

        components.html(
            """<script>
            try {
              // Run in the Streamlit page itself (same origin), so the sandboxed iframe can't block it, and move
              // the whole tab: Streamlit Cloud keeps its own frame hidden until the Streamlit page says it's
              // ready, so going there inside that frame would leave visitors looking at a spinner.
              // Streamlit Cloud's frame may not move the tab itself (sandbox), so the outer page runs the move.
              window.parent.eval(
                "var u = new URL('ui/', location.href).href;" +
                "try { window.top.eval('location.replace(' + JSON.stringify(u) + ')'); }" +
                "catch (e) { location.replace(u); }");
            } catch (e) {}
            </script>""",
            height=0,
        )
        st.markdown(
            '<div style="text-align:center;margin-top:20vh;font-size:1.2rem">Opening the AI Maintenance '
            'Engineer…<br><br><a href="ui/" target="_top" style="background:#004D4D;color:#34DCC7;'
            'border-radius:99px;padding:12px 22px;font-weight:700;text-decoration:none">✨ Open the app</a>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.stop()
    runpy.run_path(str(Path(__file__).with_name("classic_app.py")), run_name="__main__")
else:
    # Imported by `streamlit run` as an ASGI app: web interface + API + classic UI.
    import threading

    from server.api import routes, warm_up

    threading.Thread(target=warm_up, daemon=True).start()
    app = st.App("classic_app.py", routes=routes)
