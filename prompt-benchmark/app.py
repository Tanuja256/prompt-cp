"""
app.py - Streamlit app.   Run:  streamlit run app.py

Pages (in views/):
  Overview   headline numbers, findings, how the experiment works
  Compare    one question through all 4 techniques, from saved results or live
  Results    interactive charts, cost, significance tests, parse failures, downloads
  Questions  browse all benchmark questions and see where techniques disagree
  Errors     wrong answers with auto tags; add your own tags and save them
"""
import streamlit as st

from ui.components import sidebar

st.set_page_config(page_title="Prompt Technique Benchmark", page_icon=":material/calculate:", layout="wide")

pages = [
    st.Page("views/overview.py", title="Overview", icon=":material/home:", default=True),
    st.Page("views/compare.py", title="Compare techniques", icon=":material/compare_arrows:"),
    st.Page("views/results.py", title="Results", icon=":material/bar_chart:"),
    st.Page("views/questions.py", title="Questions", icon=":material/list_alt:"),
    st.Page("views/errors.py", title="Error analysis", icon=":material/bug_report:"),
]
nav = st.navigation(pages)
sidebar()
nav.run()
