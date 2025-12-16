import time
import operator
from typing import List

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.ingestion import TickBuffer, BinanceWSIngestor
from core.resample import ticks_to_ohlc
from core.analytics import basic_stats, returns, hedge_ratio_ols, spread, zscore, rolling_corr, adf_test
from core.alerts import AlertEngine, Rule
from core.storage import persist_ticks, persist_resampled

st.set_page_config(page_title="Quant Analytical App", layout="wide")

if "buffer" not in st.session_state:
    st.session_state.buffer = TickBuffer(["BTCUSDT", "ETHUSDT"]) 
if "ingestor" not in st.session_state:
    st.session_state.ingestor = BinanceWSIngestor(["BTCUSDT", "ETHUSDT"], st.session_state.buffer)
    st.session_state.ingestor.start()
if "alerts" not in st.session_state:
    st.session_state.alerts = AlertEngine()

st.title("Real-time Statistical Arbitrage Dashboard")

with st.sidebar:
    st.header("Controls")
    symbols = st.multiselect("Symbols", ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"], default=["BTCUSDT", "ETHUSDT"]) 
    timeframe = st.selectbox("Timeframe", ["1s", "1m", "5m"], index=0)
    window = st.number_input("Rolling Window", min_value=20, max_value=1000, value=120, step=10)
    reg_type = st.selectbox("Regression", ["OLS"], index=0)
    adf_trigger = st.button("Run ADF Test")
    z_thresh = st.number_input("Alert threshold (|z|)", min_value=0.5, max_value=5.0, value=2.0, step=0.5)
    st.session_state.alerts.rules = [Rule("Z-Score Threshold", "z_abs", operator.gt, z_thresh)]

buf = st.session_state.buffer.get_copy()
if not buf.empty:
    buf = buf[buf["symbol"].isin([s.upper() for s in symbols])]

left, right = st.columns([2,1])
with left:
    st.subheader("Prices (tick)")
    if buf.empty:
        st.info("Waiting for live ticks...")
    else:
        lastN = buf.sort_values("timestamp").groupby("symbol").tail(2000)
        fig = px.line(lastN, x="timestamp", y="price", color="symbol")
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Summary Stats")
    if buf.empty:
        st.write("-")
    else:
        latest = buf.sort_values("timestamp").groupby("symbol").tail(1000)
        stats = latest.groupby("symbol")["price"].apply(basic_stats).apply(pd.Series)
        st.dataframe(stats)

st.divider()

if buf.empty or len(symbols) < 2:
    st.info("Select two symbols and wait for data.")
    st.stop()

s1, s2 = symbols[0].upper(), symbols[1].upper()
series1 = (
    buf[buf.symbol == s1]
    .set_index("timestamp")["price"]
    .sort_index()
    .groupby(level=0)
    .last()
)
series2 = (
    buf[buf.symbol == s2]
    .set_index("timestamp")["price"]
    .sort_index()
    .groupby(level=0)
    .last()
)

beta = hedge_ratio_ols(series1, series2)
sp = spread(series1, series2, beta)
z = zscore(sp, window)
rc = rolling_corr(series1, series2, window)
rc = rc.rename("corr")

metrics_panel = {
    "beta": float(beta) if beta == beta else None,
    "z": float(z.dropna().iloc[-1]) if len(z.dropna()) else None,
    "z_abs": abs(float(z.dropna().iloc[-1])) if len(z.dropna()) else None,
    "corr": float(rc.dropna().iloc[-1]) if len(rc.dropna()) else None,
}

c1, c2, c3 = st.columns(3)
with c1:
    st.metric("Hedge Ratio (beta)", f"{metrics_panel['beta']:.4f}" if metrics_panel["beta"] is not None else "-")
with c2:
    st.metric("Spread Z-Score", f"{metrics_panel['z']:.2f}" if metrics_panel["z"] is not None else "-")
with c3:
    st.metric("Rolling Corr", f"{metrics_panel['corr']:.3f}" if metrics_panel["corr"] is not None else "-")

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Spread & Z-Score")
    if len(sp.dropna()) > 0:
        df_sp = pd.DataFrame({"timestamp": sp.index, "spread": sp.values}).merge(
            pd.DataFrame({"timestamp": z.index, "z": z.values}), on="timestamp", how="left")
        fig2 = px.line(df_sp, x="timestamp", y=["spread", "z"], labels={"value":""})
        st.plotly_chart(fig2, use_container_width=True)

with col_b:
    st.subheader("Rolling Correlation")
    if len(rc.dropna()) > 0:
        df_rc = rc.dropna().reset_index()
        fig3 = px.line(df_rc, x="timestamp", y="corr")
        st.plotly_chart(fig3, use_container_width=True)

if adf_trigger and len(sp.dropna()) > 50:
    res = adf_test(sp)
    st.success(f"ADF p-value: {res['pvalue']:.4f}, stat: {res['stat']:.2f}")

persist_ticks(buf.tail(1000))

ohlc = ticks_to_ohlc(buf, timeframe)
if not ohlc.empty:
    persist_resampled(ohlc, timeframe)

st.subheader("Resampled OHLC")
if not ohlc.empty:
    for sym in [s1, s2]:
        df_sym = ohlc[ohlc["symbol"] == sym].reset_index()
        if not df_sym.empty:
            fig4 = go.Figure(data=[go.Candlestick(x=df_sym["timestamp"],
                                                 open=df_sym["open"],
                                                 high=df_sym["high"],
                                                 low=df_sym["low"],
                                                 close=df_sym["close"]
                                                )])
            fig4.update_layout(title=f"{sym} {timeframe} OHLC")
            st.plotly_chart(fig4, use_container_width=True)

st.subheader("Alerts")
alerts = st.session_state.alerts.evaluate(metrics_panel)
if alerts:
    for a in alerts:
        st.warning(f"{a['name']}: {a['metric']}={a['value']:.2f} threshold {a['threshold']}")
else:
    st.write("No alerts.")

st.subheader("Data Export")
if not ohlc.empty:
    csv = ohlc.reset_index().to_csv(index=False).encode()
    st.download_button("Download OHLC CSV", csv, file_name=f"ohlc_{timeframe}.csv", mime="text/csv")
if len(sp.dropna()) > 0:
    csv_sp = pd.DataFrame({"timestamp": sp.index, "spread": sp.values}).to_csv(index=False).encode()
    st.download_button("Download Spread CSV", csv_sp, file_name="spread.csv", mime="text/csv")
if len(z.dropna()) > 0:
    csv_z = pd.DataFrame({"timestamp": z.index, "z": z.values}).to_csv(index=False).encode()
    st.download_button("Download Z-Score CSV", csv_z, file_name="zscore.csv", mime="text/csv")
