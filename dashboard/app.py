"""The CustomerIQ dashboard.

Start the API first:  uvicorn api.main:app
Then run from the project folder:  streamlit run dashboard/app.py
"""

import streamlit as st

st.set_page_config(page_title="CustomerIQ", page_icon="📊", layout="wide")

page = st.navigation([
    st.Page("views/overview.py", title="Overview", icon=":material/monitoring:", default=True),
    st.Page("views/customer_risk.py", title="Customer risk", icon=":material/person_search:"),
    st.Page("views/retention_planner.py", title="Retention planner", icon=":material/campaign:"),
    st.Page("views/assistant.py", title="Assistant", icon=":material/forum:"),
])

with st.sidebar:
    st.caption("All figures are **as of 31 August 2011**, the model's scoring date.")
    st.caption(
        "Data: Chen, D. (2012). [Online Retail II](https://doi.org/10.24432/C5CG6D). "
        "UCI Machine Learning Repository. CC BY 4.0. Cleaned and restructured for this project."
    )

page.run()
