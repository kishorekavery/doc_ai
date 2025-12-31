import streamlit as st
import pandas as pd
import os

LOG_FILE = "logs/app.log"

st.set_page_config(page_title="Log Viewer", layout="wide")
st.title("📊 Application Log Viewer")

@st.cache_data
def load_logs():
    if not os.path.exists(LOG_FILE):
        return pd.DataFrame()

    data = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                parts = line.strip().split(" | ", 5)
                if len(parts) == 6:
                    ts, level, logger, source, func, msg = parts
                    data.append({
                        "timestamp": ts,
                        "level": level,
                        "logger": logger,
                        "source": source,
                        "function": func,
                        "message": msg
                    })
                elif len(parts) == 4: # Fallback for old logs
                     ts, level, logger, msg = parts
                     data.append({
                        "timestamp": ts,
                        "level": level,
                        "logger": logger,
                        "source": "N/A",
                        "function": "N/A",
                        "message": msg
                    })
            except:
                continue

    return pd.DataFrame(data)

df = load_logs()

if df.empty:
    st.warning("No logs found")
    st.stop()

# -------- Filters --------
col1, col2, col3 = st.columns(3)

with col1:
    level_filter = st.multiselect(
        "Log Level",
        options=df["level"].unique(),
        default=df["level"].unique()
    )

with col2:
    logger_filter = st.multiselect(
        "Logger Name",
        options=df["logger"].unique(),
        default=df["logger"].unique()
    )

with col3:
    search_text = st.text_input("Search Message")

# -------- Apply Filters --------
filtered_df = df[
    df["level"].isin(level_filter) &
    df["logger"].isin(logger_filter)
]

if search_text:
    filtered_df = filtered_df[
        filtered_df["message"].str.contains(search_text, case=False, na=False)
    ]

st.dataframe(
    filtered_df.sort_values("timestamp", ascending=False),
    use_container_width=True
)
