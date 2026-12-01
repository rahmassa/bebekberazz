import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os
import re
import glob
import json
import base64
import urllib.request
import logging
import hashlib
import html
import math

try:
    import pydeck as pdk
except ImportError:
    pdk = None

# -----------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="BebekBerazz Analytics",
    page_icon="🦆",
    layout="wide",
    initial_sidebar_state="expanded",
)

CATALOG_PATH = "databases/shared_catalog.ducklake"
COLOR_PALETTE = ['#F6C445', '#4299E1', '#F56565', '#48BB78', '#9F7AEA', '#ED8936']

# ---- Link sumber data -------------------------------------------------------
BPS_URL = "https://www.bps.go.id/id/statistics-table/2/Mjk1IzI=/rata-rata-harga-beras-di-tingkat-perdagangan-besar--grosir--indonesia.html"
PIHPS_URL = "https://www.bi.go.id/hargapangan/TabelHarga/ProdusenDaerah"
SP2KP_URL = "https://sp2kp.kemendag.go.id/statistik/area"
BDSP_URL = "https://bdsp2.pertanian.go.id/bdsp/id/bulanan"
LOGGER = logging.getLogger(__name__)

# ---- Pengaturan kartu sidebar (silakan diubah) ------------------------------
TEAM_NAME = "by calon pahlawan"
IMG_PATTERN = "assets/padi.*"
OVERLAY_A = 0.72
CARD_GRADIENT = "linear-gradient(135deg, #FFE08A 0%, #F6C445 45%, #D69E2E 100%)"

# ---- Pengaturan peta --------------------------------------------------------
# File lokal dicari lebih dulu: assets/indonesia_prov.geojson (atau .json)
GEOJSON_URLS = [
    "https://raw.githubusercontent.com/ans-4175/peta-indonesia-geojson/master/indonesia-prov.geojson",
    "https://raw.githubusercontent.com/superpikar/indonesia-geojson/master/indonesia-province-simple.json",
]
PRICE_SCALE = ["#FEF3C7", "#F6C445", "#ED8936", "#E53E3E", "#9B2C2C"]
CHANGE_SCALE = [[0, "#48BB78"], [0.5, "#4A5568"], [1, "#F56565"]]
PRICE_STOPS = PRICE_SCALE
CHANGE_STOPS = ["#48BB78", "#4A5568", "#F56565"]
CAT_COLORS = ["#48BB78", "#F6C445", "#E53E3E"]     # rendah, sedang, tinggi
ALL_JENIS = "Semua jenis"
MAP_BG = "#0B1623"
MAX_ELEV = 450000                                   # tinggi balok 3D maksimum (meter)

# -----------------------------------------------------------------------------
# 2. CSS GLOBAL
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    .stApp { background-color: #0E1117; }
    .block-container { padding-top: 3.5rem; max-width: 1450px; padding-left: 2rem; padding-right: 2rem; }
    .main-title { font-size: 2.2rem; font-weight: 800; color: #F6C445; margin-bottom: 0; line-height: 1.3; }
    .sub-title { font-size: 0.95rem; color: #A0AAB8; margin-bottom: 20px; }

    .metric-card {
        background: linear-gradient(135deg, #1E232A 0%, #161A1E 100%);
        border: 1px solid #2D3748;
        border-left: 4px solid #F6C445;
        border-radius: 12px;
        padding: 16px 20px;
        box-shadow: 0 4px 10px rgba(0,0,0,.35);
        height: 100%;
        min-height: 118px;
    }
    .metric-label { font-size: .75rem; color: #A0AAB8; font-weight: 600;
                    text-transform: uppercase; letter-spacing: .05em; }
    .metric-value { font-size: 1.7rem; font-weight: 700; color: #FFF; margin-top: 4px; }
    .metric-value.small { font-size: 1.15rem; line-height: 1.5; padding: 4px 0; }
    .metric-sub   { font-size: .8rem; margin-top: 2px; }
    .up   { color: #FC8181; }
    .down { color: #68D391; }
    .flat { color: #A0AAB8; }

    .insight-box {
        background: #1A202C; border: 1px dashed #F6C445; border-radius: 10px;
        padding: 12px 16px; color: #E2E8F0; font-size: .92rem; margin: 10px 0 18px 0;
    }
    .section-note { color: #A0AAB8; font-size: .85rem; margin: -6px 0 10px 0; }

    /* ---------- Legenda peta ---------- */
    .legend { display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
              background: #111A27; border: 1px solid #1F2A3A; border-radius: 10px;
              padding: 10px 14px; margin-top: 8px; color: #CBD5E0; font-size: .8rem; }
    .legend .bar { height: 12px; width: 220px; border-radius: 6px; }
    .legend .chip { display: inline-flex; align-items: center; gap: 6px; }
    .legend .dot { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }

    /* ---------- Footer sumber data ---------- */
    .src-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 8px; }
    .src-row .lbl { color: #718096; font-size: .8rem; margin-right: 4px; }
    a.src-chip {
        background: #1A202C; border: 1px solid #2D3748; color: #F6C445 !important;
        border-radius: 999px; padding: 6px 14px; font-size: .8rem; font-weight: 600;
        text-decoration: none !important; transition: all .15s ease;
    }
    a.src-chip:hover { background: #F6C445; color: #1A1200 !important; border-color: #F6C445; }

    /* ---------- SIDEBAR ---------- */
    [data-testid="stSidebar"] { background-color: #12161C; border-right: 1px solid #1F2630; }

    .nav-label {
        font-size: .72rem; color: #718096; font-weight: 600;
        margin: 18px 0 4px 8px; letter-spacing: .04em;
    }
    .src-list { font-size: .85rem; line-height: 1.8; margin-left: 8px; color: #A0AAB8; }
    .src-list a { color: #CBD5E0 !important; text-decoration: none !important; }
    .src-list a:hover { color: #F6C445 !important; text-decoration: underline !important; }

    [data-testid="stSidebar"] .stButton > button {
        justify-content: flex-start;
        background: transparent;
        border: 1px solid transparent;
        color: #CBD5E0;
        border-radius: 10px;
        padding: .55rem .8rem;
        font-weight: 600;
        transition: all .15s ease;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background: rgba(246,196,69,.10);
        border-color: rgba(246,196,69,.25);
        color: #F6C445;
    }
    [data-testid="stSidebar"] .stButton > button[kind="primary"],
    [data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] {
        background: rgba(246,196,69,.16);
        border: 1px solid rgba(246,196,69,.45);
        color: #F6C445;
    }

    /* Kartu bawah sidebar */
    .side-card {
        position: relative; overflow: hidden;
        border-radius: 18px; padding: 16px;
        color: #2B1D00;
        box-shadow: 0 6px 18px rgba(0,0,0,.35);
    }
    .side-card .top { display: flex; align-items: center; gap: 10px; }
    .side-card .circle {
        width: 42px; height: 42px; border-radius: 50%;
        border: 1.5px solid rgba(43,29,0,.45);
        background: rgba(255,255,255,.35);
        display: flex; align-items: center; justify-content: center;
        font-size: 20px; flex-shrink: 0;
    }
    .side-card .by   { font-size: .68rem; font-weight: 600; opacity: .85; line-height: 1.1; }
    .side-card .name { font-size: 1.15rem; font-weight: 800; line-height: 1.2; }
    .side-card .desc { font-size: .78rem; margin: 10px 0 10px 0; line-height: 1.35; font-weight: 500; }
    .side-card .hint { font-size: .66rem; font-weight: 600; opacity: .75; margin-bottom: 6px; }
    .side-card .pills { display: grid; grid-template-columns: 1fr; gap: 5px; }
    .side-card a.source-link { display:flex; justify-content:space-between; gap:6px;
        color:#2B1D00 !important; font-size:.78rem; text-decoration:none !important;
        padding:6px 8px; background:rgba(255,255,255,.65); border-radius:7px; }
    .side-card a.source-link:hover { background:white; }
    .side-card a.source-link span { text-align:right; }
    @media(max-width: 760px) {
       .block-container {padding-left:1rem;padding-right:1rem;} }

    .side-card a.pill {
        flex: 1; background: #FFFFFF; color: #2B1D00 !important;
        border-radius: 999px; text-align: center; padding: 8px 2px;
        font-weight: 800; font-size: .72rem; text-decoration: none !important;
        transition: transform .15s ease, box-shadow .15s ease, background .15s ease;
    }
    .side-card a.pill:hover {
        transform: translateY(-2px); box-shadow: 0 5px 12px rgba(0,0,0,.30);
        background: #2B1D00; color: #FFE08A !important;
    }
    .side-card.mini { padding: 8px; display: flex; justify-content: center; }
    .side-card.mini .circle { width: 38px; height: 38px; }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 3. HELPER DATA & GRAFIK
# -----------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Memuat data...")
def load_data(query: str) -> pd.DataFrame:
    if not os.path.exists(CATALOG_PATH) or os.path.getsize(CATALOG_PATH) == 0:
        raise FileNotFoundError("Catalog belum siap. Jalankan `python src/transform.py` dulu.")
    conn = duckdb.connect(CATALOG_PATH, read_only=True)
    try:
        if os.path.exists("databases/bebek_grosir.duckdb"):
            conn.execute("ATTACH IF NOT EXISTS 'databases/bebek_grosir.duckdb' AS db_grosir (READ_ONLY);")
        if os.path.exists("databases/bebek_produksi.duckdb"):
            conn.execute("ATTACH IF NOT EXISTS 'databases/bebek_produksi.duckdb' AS db_produksi (READ_ONLY);")
        return conn.execute(query).df()
    finally:
        conn.close()


def safe_load(query: str) -> pd.DataFrame:
    try:
        return load_data(query)
    except Exception as e:
        st.error(f"⚠️ Gagal membaca data: {e}")
        st.stop()


def style_fig(fig, height=400, legend_bottom=True):
    fig.update_layout(
        template="plotly_dark", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0"),
        margin=dict(l=10, r=10, t=50, b=10),
        hovermode="x unified",
        title=dict(x=0, font=dict(size=16)), separators=",.",
    )
    if legend_bottom:
        fig.update_layout(legend=dict(orientation="h", y=-0.2, x=0, title=None))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#2D3748", tickformat=",")

    # Format seluruh sumbu harga tanpa desimal
    for axis in (*fig.select_xaxes(), *fig.select_yaxes()):
        title = axis.title.text or ""
        if "rp/kg" in title.lower():
            axis.update(
                tickformat=",.0f",
                hoverformat=",.0f"
            )
    return fig


def fmt_number(x, decimals=0):
    if pd.isna(x):
        return "—"
    return f"{x:,.{decimals}f}".translate(str.maketrans({",": ".", ".": ","}))


def rp(x):
    if pd.isna(x):
        return "—"
    return ("−" if x < 0 else "") + "Rp" + fmt_number(abs(x))


def kpi(label, value, delta=None, note="", small=False, delta_kind="harga"):
    note = html.escape(str(note))
    if delta is None or pd.isna(delta):
        sub = f'<span class="flat">{note}</span>'
    else:
        cls = "up" if delta > 0.05 else "down" if delta < -0.05 else "flat"
        if delta_kind != "harga":
            cls = "flat"
        arrow = "▲" if delta > 0.05 else "▼" if delta < -0.05 else "■"
        sub = f'<span class="{cls}">{arrow} {fmt_number(abs(delta), 1)}% vs bulan lalu</span>'
        if note:
            sub += f'<br><span class="flat">{note}</span>'
    size_cls = "metric-value small" if small else "metric-value"
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">{html.escape(str(label))}</div>
            <div class="{size_cls}">{html.escape(str(value))}</div>
            <div class="metric-sub">{sub}</div>
        </div>""", unsafe_allow_html=True)


def insight(text):
    st.markdown(f'<div class="insight-box">💡 {text}</div>', unsafe_allow_html=True)


def pct_change(series, periods=None):
    if len(series) < 2 or series.iloc[-2] == 0:
        return None
    if periods is not None:
        if periods.iloc[-1] - pd.DateOffset(months=1) != periods.iloc[-2]:
            return None
    if pd.isna(series.iloc[-2]) or pd.isna(series.iloc[-1]):
        return None
    return (series.iloc[-1] - series.iloc[-2]) / series.iloc[-2] * 100


MONTH_NAMES = dict(enumerate([
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember"
], 1))


def with_period(df):
    """Tambahkan periode tanpa mengubah tahun dan bulan sumber."""
    d = df.copy()
    d['periode'] = pd.to_datetime(dict(year=d['tahun'], month=d['bulan_num'], day=1))
    d['periode_label'] = d['periode'].dt.month.map(MONTH_NAMES) + ' ' + d['periode'].dt.year.astype(str)
    return d.sort_values('periode').reset_index(drop=True)


def month_order(df):
    return df.sort_values('periode').drop_duplicates('periode')['periode_label'].tolist()


def month_map(df):
    return df.drop_duplicates('periode').set_index('periode_label')['periode'].to_dict()


MONTH_SHORT = dict(enumerate(["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"], 1))


def period_label(period):
    t = pd.Timestamp(period)
    return f"{MONTH_NAMES[t.month]} {t.year}"


def short_period(period):
    t = pd.Timestamp(period)
    return f"{MONTH_SHORT[t.month]} {t.year}"


def style_period_fig(fig, periods, height=445, legend_bottom=True):
    """Batas dan tick mengikuti periode observasi; tidak menambah bulan fiktif."""
    fig = style_fig(fig, height, legend_bottom)
    dates = pd.DatetimeIndex(pd.to_datetime(pd.Series(list(periods)).dropna())).unique().sort_values()
    if len(dates):
        first, last = dates[0], dates[-1]
        timeline = pd.date_range(first, last, freq="MS")
        stride = max(1, math.ceil((len(timeline)-1)/6)) if len(timeline)>12 else 1
        ticks = list(timeline[::stride])
        if ticks[-1] != last:
            # Hindari dua label yang terlalu berdekatan di ujung grafik.
            if len(ticks)>1 and (last-ticks[-1]).days < stride*15:
                ticks[-1] = last
            else:
                ticks.append(last)
        # Margin kecil untuk marker; hanya bulan dalam rentang data diberi label.
        pad = pd.Timedelta(days=16 if first == last else 3)
        fig.update_xaxes(type="date", range=[first-pad, last+pad], tickmode="array",
                         tickvals=ticks, ticktext=[short_period(t) for t in ticks],
                         tickangle=-35 if len(ticks)>8 else 0, tickfont=dict(size=10),
                         hoverformat="%m/%Y")
    fig.update_layout(xaxis_title="Periode", margin=dict(l=10,r=15,t=50,b=85))
    if legend_bottom:
        fig.update_layout(legend=dict(orientation="h", y=-0.25,x=0,title=None))
    return fig


RICE_COLORS = {
    "beras kualitas bawah i": "#F56565", "beras kualitas bawah ii": "#ED8936",
    "beras kualitas medium i": "#F6C445", "beras kualitas medium ii": "#9F7AEA",
    "beras kualitas super i": "#4299E1", "beras kualitas super ii": "#48BB78",
    "beras medium": "#F6C445", "beras premium": "#F56565", "beras sphp bulog": "#4299E1",
}


def stable_color(name):
    key = str(name).strip().casefold()
    return RICE_COLORS.get(key, COLOR_PALETTE[int(hashlib.sha256(key.encode()).hexdigest(),16) % len(COLOR_PALETTE)])


def clean_data(df, value):
    """Harga/produksi kosong tetap kosong, bukan nol. Satu periode kalender."""
    d = df.copy()
    d[value] = pd.to_numeric(d[value], errors="coerce").replace([float("inf"), -float("inf")], float("nan"))
    d["tahun"] = pd.to_numeric(d["tahun"], errors="coerce")
    d["bulan_num"] = pd.to_numeric(d["bulan_num"], errors="coerce")
    d = d[d["bulan_num"].between(1,12) & d["tahun"].between(1900,2200)]
    d = d.dropna(subset=[value, "tahun", "bulan_num"])
    d = d[(d["tahun"] % 1 == 0) & (d["bulan_num"] % 1 == 0)]
    d = d.astype({"tahun":int, "bulan_num":int})
    if value in ("harga", "avg_harga"):
        d = d[d[value] > 0]
    elif value == "produksi_ton":
        d = d[d[value] >= 0]
    return with_period(d)


def optional_data(query, value):
    try:
        return clean_data(load_data(query), value)
    except Exception:
        LOGGER.exception("Gagal membaca sumber: %s", query)
        return pd.DataFrame()


def monthly_series(d, value):
    return d.groupby("periode", as_index=False)[value].mean().sort_values("periode")


def national_retail(d):
    # Satu bobot per provinsi, setelah merata-ratakan jenis yang tersedia.
    return monthly_series(d.groupby(["periode", "provinsi"], as_index=False)["avg_harga"].mean(), "avg_harga")


def plot_series(fig, d, value, name, color, dash=None, axis=None):
    """Bulan hilang di tengah seri menjadi NaN, sehingga garis tidak menyambung."""
    ds = monthly_series(d, value)
    if ds.empty:
        return
    dates = pd.date_range(ds["periode"].min(), ds["periode"].max(), freq="MS")
    series = ds.set_index("periode")[value].reindex(dates)
    fig.add_trace(go.Scatter(x=dates, y=series, name=str(name), mode="lines+markers",
                             line=dict(color=color, width=2.5, dash=dash),
                             yaxis=axis, connectgaps=False, cliponaxis=False,
                             customdata=[period_label(t) for t in dates],
                             hovertemplate="%{customdata}<br>%{y:,.0f}<extra>%{fullData.name}</extra>"))


def grouped_lines(d, value, group, title, colors=None):
    fig = go.Figure()
    for name, part in d.groupby(group, sort=True):
        plot_series(fig, part, value, name, colors.get(name, stable_color(name)) if colors else stable_color(name))
    fig.update_layout(title=title, yaxis_title="Harga (Rp/kg)")
    return fig


def select_year(d, label, key):
    years = sorted(d["tahun"].unique().tolist())
    choice = st.selectbox(label, ["Semua tahun"] + years, key=key, format_func=str)
    return d if choice == "Semua tahun" else d[d["tahun"] == choice].copy()


def period_caption(d):
    dates = sorted(d["periode"].dropna().unique())
    if dates:
        return f"{period_label(dates[0])} – {period_label(dates[-1])} · {len(dates)} bulan terdata"
    return "Data tidak tersedia"


def csv_table(tbl, filename, key):
    price_cols = [
        c for c in tbl.columns
        if "rp/kg" in str(c).lower()
        or (
            key in ("market_single_download", "market_cmp_download")
            and pd.api.types.is_numeric_dtype(tbl[c])
        )
    ]

    display = tbl.style.format(
        {c: lambda v: fmt_number(v, 0) for c in price_cols}
    ) if price_cols else tbl

    st.dataframe(display, use_container_width=True)
    st.download_button("⬇️ Unduh CSV", tbl.to_csv().encode("utf-8-sig"), file_name=filename,
                       mime="text/csv", key=key)


def source_footer():
    st.markdown("<br>", unsafe_allow_html=True)
    st.divider()
    st.markdown(f"""
        <div class="src-row">
            <span class="lbl">📚 Sumber data:</span>
            <a class="src-chip" href="{BPS_URL}" target="_blank" rel="noopener">🏭 BPS · Grosir ↗</a>
            <a class="src-chip" href="{PIHPS_URL}" target="_blank" rel="noopener">🏬 PIHPS · Provinsi ↗</a>
            <a class="src-chip" href="{SP2KP_URL}" target="_blank" rel="noopener">🛒 SP2KP · Pasar ↗</a>
            <a class="src-chip" href="{BDSP_URL}" target="_blank" rel="noopener">🌾 BDSP · Produksi ↗</a>
        </div>""", unsafe_allow_html=True)


@st.cache_data
def load_card_image(pattern: str) -> str:
    files = sorted(glob.glob(pattern))
    if not files:
        return ""
    path = files[0]
    ext = os.path.splitext(path)[1].lower().strip(".")
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}.get(ext)
    if mime is None:
        return ""
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f"data:image/{mime};base64,{b64}"


def card_background() -> str:
    img = load_card_image(IMG_PATTERN)
    if img:
        overlay = (f"linear-gradient(135deg, rgba(255,224,138,{OVERLAY_A}), "
                   f"rgba(214,158,46,{min(OVERLAY_A + .1, 1)}))")
        return f"{overlay}, url('{img}') center/cover no-repeat"
    return CARD_GRADIENT

# -----------------------------------------------------------------------------
# 3b. HELPER PETA 3D (pydeck)
# -----------------------------------------------------------------------------
ALIAS = {
    "DI ACEH": "ACEH", "NANGGROE ACEH DARUSSALAM": "ACEH", "NAD": "ACEH",
    "YOGYAKARTA": "DI YOGYAKARTA", "DIY": "DI YOGYAKARTA",
    "BANGKA BELITUNG": "KEPULAUAN BANGKA BELITUNG",
    "JAKARTA": "DKI JAKARTA", "JAKARTA RAYA": "DKI JAKARTA",
    "IRIAN JAYA BARAT": "PAPUA BARAT", "IRIAN JAYA": "PAPUA",
    "NTB": "NUSA TENGGARA BARAT", "NTT": "NUSA TENGGARA TIMUR",
    "NUSATENGGARA BARAT": "NUSA TENGGARA BARAT", "NUSATENGGARA TIMUR": "NUSA TENGGARA TIMUR",
}

# Titik tengah provinsi (dipakai kalau file batas wilayah gagal dimuat)
COORDS = {
    "ACEH": (4.7, 96.7), "SUMATERA UTARA": (2.1, 99.5), "SUMATERA BARAT": (-0.7, 100.8),
    "RIAU": (0.5, 101.5), "JAMBI": (-1.6, 103.6), "SUMATERA SELATAN": (-3.3, 104.0),
    "BENGKULU": (-3.8, 102.3), "LAMPUNG": (-4.9, 105.0),
    "KEPULAUAN BANGKA BELITUNG": (-2.7, 106.5), "KEPULAUAN RIAU": (3.9, 108.1),
    "DKI JAKARTA": (-6.2, 106.8), "JAWA BARAT": (-6.9, 107.6), "JAWA TENGAH": (-7.2, 110.0),
    "DI YOGYAKARTA": (-7.9, 110.4), "JAWA TIMUR": (-7.7, 112.8), "BANTEN": (-6.4, 106.1),
    "BALI": (-8.4, 115.2), "NUSA TENGGARA BARAT": (-8.6, 117.4),
    "NUSA TENGGARA TIMUR": (-9.6, 121.0), "KALIMANTAN BARAT": (0.0, 110.8),
    "KALIMANTAN TENGAH": (-1.7, 113.4), "KALIMANTAN SELATAN": (-3.1, 115.3),
    "KALIMANTAN TIMUR": (0.8, 116.5), "KALIMANTAN UTARA": (3.0, 116.5),
    "SULAWESI UTARA": (0.9, 124.5), "SULAWESI TENGAH": (-1.4, 121.4),
    "SULAWESI SELATAN": (-3.7, 120.0), "SULAWESI TENGGARA": (-4.1, 122.1),
    "GORONTALO": (0.6, 122.4), "SULAWESI BARAT": (-2.5, 119.4),
    "MALUKU": (-3.2, 129.5), "MALUKU UTARA": (1.6, 127.8),
    "PAPUA BARAT": (-1.3, 133.0), "PAPUA BARAT DAYA": (-1.1, 132.0), "PAPUA": (-4.0, 138.0),
    "PAPUA TENGAH": (-3.9, 136.0), "PAPUA PEGUNUNGAN": (-4.1, 139.0),
    "PAPUA SELATAN": (-7.5, 139.5),
}


def norm(name) -> str:
    """Samakan penulisan nama provinsi: 'DI. ACEH' -> 'ACEH', 'Kep. Riau' -> 'KEPULAUAN RIAU'."""
    s = str(name).upper()
    s = re.sub(r"\(.*?\)", " ", s)
    s = s.replace(".", " ").replace(",", " ").replace("-", " ")
    s = " ".join(s.split())
    for pre in ("PROVINSI ", "PROV "):
        if s.startswith(pre):
            s = s[len(pre):]
    s = s.replace("KEP ", "KEPULAUAN ").replace("DAERAH ISTIMEWA ", "DI ")
    return ALIAS.get(s, s)


def key_of(name) -> str:
    """Kunci pencocokan: huruf besar tanpa spasi/tanda baca."""
    return re.sub(r"[^A-Z0-9]", "", norm(name))


@st.cache_data(ttl=600, show_spinner="Memuat peta Indonesia...")
def load_geojson():
    """Cari file lokal dulu, kalau tidak ada baru unduh dari internet."""
    local = (sorted(glob.glob("assets/indonesia_prov*.geojson"))
             + sorted(glob.glob("assets/indonesia_prov*.json")))
    for p in local:
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    for url in GEOJSON_URLS:
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            continue
    return None


@st.cache_data(show_spinner=False)
def feature_centers(_geo):
    """Titik tengah (lon, lat) tiap wilayah, diambil dari daratan terbesarnya (untuk label nama)."""
    out = []
    for f in _geo.get("features", []):
        g = f.get("geometry") or {}
        polys = g.get("coordinates", [])
        if g.get("type") == "Polygon":
            polys = [polys]
        elif g.get("type") != "MultiPolygon":
            out.append((None, None))
            continue
        best, area = (None, None), -1
        for p in polys:
            try:
                ring = p[0]
                xs, ys = [c[0] for c in ring], [c[1] for c in ring]
                a = (max(xs) - min(xs)) * (max(ys) - min(ys))
                if a > area:
                    area = a
                    best = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
            except Exception:
                continue
        out.append(best)
    return out


def pick_geo(geo, provinces):
    """Pilih properti GeoJSON yang namanya paling cocok dengan data provinsi."""
    feats = geo.get("features", []) if geo else []
    if not feats:
        return None
    want = {key_of(p) for p in provinces}
    best, score = None, 0
    for k in feats[0].get("properties", {}):
        names = {key_of(f["properties"][k]) for f in feats
                 if isinstance(f.get("properties", {}).get(k), str)}
        s = len(want & names)
        if s > score:
            best, score = k, s
    return best


def hex_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def grad(stops, t):
    """Warna (r,g,b) pada posisi t (0..1) di sepanjang daftar warna hex."""
    t = min(max(t, 0.0), 1.0)
    n = len(stops) - 1
    i = min(int(t * n), n - 1)
    f = t * n - i
    a, b = hex_rgb(stops[i]), hex_rgb(stops[i + 1])
    return [round(a[k] + (b[k] - a[k]) * f) for k in range(3)]


def make_deck(dfv, label, fmt, midpoint, highlight, height, style, three_d, show_names):
    """Bangun peta 3D. Return (deck, unmatched, no_data, legend_html) atau (None, ...) kalau gagal."""
    geo = load_geojson()
    prop = pick_geo(geo, dfv["provinsi"]) if geo else None
    if not prop or pdk is None:
        return None, [], [], ""

    is_change = (midpoint == 0)
    d = dfv.dropna(subset=["nilai"]).copy()
    d["k"] = d["provinsi"].map(key_of)
    d = d.drop_duplicates("k")
    if d.empty:
        return None, [], [], ""

    val = dict(zip(d["k"], d["nilai"]))
    name_of = dict(zip(d["k"], d["provinsi"]))
    rank_of = dict(zip(d["k"], d["nilai"].rank(ascending=False, method="min").astype(int)))
    total = len(d)
    lo, hi = float(d["nilai"].min()), float(d["nilai"].max())
    mabs = max(abs(lo), abs(hi)) or 1.0

    # ---- kategori (opsional) ----
    cat_names, cat_cols, cuts = [], [], None
    if style == "kategori":
        if is_change:
            cuts = (-0.1, 0.1)
            cat_names = ["Turun (< -0.1%)", "Stabil (±0.1%)", "Naik (> +0.1%)"]
            cat_cols = ["#48BB78", "#718096", "#F56565"]
        else:
            q1, q2 = d["nilai"].quantile([1 / 3, 2 / 3])
            if q2 <= q1:
                q2 = q1 + 1e-9
            cuts = (q1, q2)
            cat_names = [f"Rendah (< {q1:,.0f})", f"Sedang ({q1:,.0f} – {q2:,.0f})",
                         f"Tinggi (> {q2:,.0f})"]
            cat_cols = CAT_COLORS

    hk = key_of(highlight) if highlight else None
    centers = feature_centers(geo)
    feats, texts, no_data, used = [], [], [], set()

    for f, (lon, lat) in zip(geo["features"], centers):
        raw = str(f["properties"].get(prop, ""))
        k = key_of(raw)
        v = val.get(k)
        nm = name_of.get(k, raw.title())

        if v is None:
            fill, elev, vtxt, rk = [45, 55, 72, 210], 0, "Tidak ada data", "-"
            no_data.append(raw.title())
        else:
            used.add(k)
            v = float(v)
            if style == "kategori":
                idx = 0 if v < cuts[0] else (1 if v <= cuts[1] else 2)
                rgb = hex_rgb(cat_cols[idx])
            elif is_change:
                rgb = grad(CHANGE_STOPS, 0.5 + 0.5 * v / mabs)
            else:
                rgb = grad(PRICE_STOPS, (v - lo) / (hi - lo) if hi > lo else 0.5)
            fill = rgb + [235]
            th = abs(v) / mabs if is_change else ((v - lo) / (hi - lo) if hi > lo else 0.5)
            elev = (0.12 + 0.88 * th) * MAX_ELEV if three_d else 0
            vtxt = (("+" if v > 0 else "") + fmt_number(v, 2) + "%") if is_change else f"{rp(v)}/kg"
            rk = f"{rank_of[k]} dari {total}"

        is_hl = (hk is not None and k == hk)

        feats.append({
            "type": "Feature",
            "geometry": f["geometry"],
            "properties": {
                "name": nm, "vtxt": vtxt, "rank": rk,
                "fill": fill, "elev": float(elev),
                "line": [255, 255, 255, 255] if is_hl else [11, 22, 35, 255],
                "lw": 4 if is_hl else 1,
            },
        })
        if lon is not None:
            texts.append({"name": nm, "lon": lon, "lat": lat, "z": float(elev) + 15000})

    unmatched = sorted(set(d.loc[~d["k"].isin(used), "provinsi"]))

    layers = [pdk.Layer(
        "GeoJsonLayer",
        data={"type": "FeatureCollection", "features": feats},
        pickable=True, stroked=True, filled=True,
        extruded=three_d, wireframe=False,
        get_fill_color="properties.fill",
        get_line_color="properties.line",
        get_line_width="properties.lw",
        line_width_units="pixels",
        get_elevation="properties.elev",
        auto_highlight=True, highlight_color=[255, 255, 255, 70],
    )]
    if show_names and texts:
        layers.append(pdk.Layer(
            "TextLayer",
            data=pd.DataFrame(texts),
            get_position="[lon, lat, z]",
            get_text="name", get_size=12,
            get_color=[255, 255, 255, 240],
            get_text_anchor="'middle'", get_alignment_baseline="'center'",
            billboard=True, pickable=False,
            parameters={"depthTest": False},
        ))

    view = pdk.ViewState(latitude=-2.3, longitude=118.0, zoom=3.0,
                         pitch=55 if three_d else 0, bearing=-8 if three_d else 0)
    tooltip = {
        "html": "<div style='font-family:sans-serif'><b style='font-size:14px'>{name}</b>"
                f"<br/>{label}: <b>{{vtxt}}</b><br/>Peringkat: {{rank}}</div>",
        "style": {"backgroundColor": "#111A27", "color": "#E2E8F0",
                  "border": "1px solid #F6C445", "borderRadius": "8px", "padding": "8px 10px"},
    }
    deck = pdk.Deck(layers=layers, initial_view_state=view, map_style="dark",
                    tooltip=tooltip, height=height)

    # ---- legenda ----
    if style == "kategori":
        chips = "".join(f'<span class="chip"><span class="dot" style="background:{c}"></span>{n}</span>'
                        for n, c in zip(cat_names, cat_cols))
        legend = f'<div class="legend"><b>{label}</b> {chips}' \
                 f'<span class="chip"><span class="dot" style="background:#2D3748"></span>Tidak ada data</span></div>'
    else:
        stops = CHANGE_STOPS if is_change else PRICE_STOPS
        lo_t = f"{-mabs:+.2f}%" if is_change else fmt_number(lo)
        hi_t = f"{mabs:+.2f}%" if is_change else fmt_number(hi)
        legend = (f'<div class="legend"><b>{label}</b> <span>{lo_t}</span>'
                  f'<div class="bar" style="background:linear-gradient(90deg,{",".join(stops)})"></div>'
                  f'<span>{hi_t}</span>'
                  f'<span class="chip"><span class="dot" style="background:#2D3748"></span>Tidak ada data</span></div>')
    return deck, unmatched, no_data, legend


def fallback_map(dfv, label, fmt, scale, midpoint, highlight, height):
    """Peta titik sederhana (tanpa GeoJSON/pydeck)."""
    d = dfv.dropna(subset=["nilai"]).copy()
    d["lat"] = d["provinsi"].map(lambda p: COORDS.get(norm(p), (None, None))[0])
    d["lon"] = d["provinsi"].map(lambda p: COORDS.get(norm(p), (None, None))[1])
    miss = d[d["lat"].isna()]["provinsi"].tolist()
    d = d.dropna(subset=["lat"])
    fig = px.scatter_geo(d, lat="lat", lon="lon", color="nilai", color_continuous_scale=scale,
                         color_continuous_midpoint=midpoint, hover_name="provinsi",
                         hover_data={"nilai": f":{fmt}", "lat": False, "lon": False},
                         labels={"nilai": label})
    fig.update_traces(marker=dict(size=17, line=dict(width=1, color=MAP_BG)))
    fig.update_geos(fitbounds="locations", projection_type="mercator", showland=True,
                    landcolor="#1A202C", showocean=True, oceancolor=MAP_BG,
                    showcountries=True, countrycolor="#2D3748", showframe=False, bgcolor=MAP_BG)
    fig.update_layout(template="plotly_dark", height=height, paper_bgcolor=MAP_BG,
                      margin=dict(l=0, r=0, t=10, b=0), font=dict(color="#E2E8F0"))
    return fig, miss


def show_map(dfv, label, fmt=",.0f", scale=PRICE_SCALE, midpoint=None, highlight=None, height=520):
    sk = "prov" if highlight else "home"          # supaya key widget tidak bentrok

    c1, c2 = st.columns([2, 1])
    with c1:
        pilih = st.selectbox("Gaya warna peta:", ["🌈 Gradasi", "🎯 Kategori"], key=f"{sk}_map_style")
    with c2:
        names = st.toggle("Nama provinsi", value=False, key=f"{sk}_map_names")
    three_d = True
    style = "kategori" if pilih.startswith("🎯") else "gradasi"

    if pdk is None:
        LOGGER.warning("pydeck tidak terpasang; gunakan peta titik.")
    deck, unmatched, no_data, legend = make_deck(dfv, label, fmt, midpoint, highlight,
                                                 height, style, three_d, names)
    if deck is not None:
        try:
            st.pydeck_chart(deck, use_container_width=True, height=height)
        except TypeError:
            st.pydeck_chart(deck, use_container_width=True)
        st.markdown(legend, unsafe_allow_html=True)
    else:
        fig, unmatched = fallback_map(dfv, label, fmt, scale, midpoint, highlight, height)
        st.plotly_chart(fig, use_container_width=True, theme=None)
        st.caption("Peta batas wilayah belum tersedia; sementara ditampilkan peta titik.")
        no_data = []

    if unmatched:
        LOGGER.warning("Provinsi dalam data tidak cocok dengan peta: %s", unmatched)
    if no_data:
        LOGGER.info("Wilayah peta tanpa data: %s", no_data)


def prov_values(df, jenis_list, periode):
    """Rata-rata harga per provinsi pada satu bulan -> kolom: provinsi, nilai."""
    d = df[df["periode"] == periode]
    if jenis_list:
        d = d[d["jenis_beras"].isin(jenis_list)]
    return (d.groupby("provinsi")["avg_harga"].mean().reset_index()
             .rename(columns={"avg_harga": "nilai"}))


def prov_change(df, jenis_list, periode):
    """Bandingkan dengan bulan kalender sebelumnya, termasuk lintas tahun."""
    prev = pd.Timestamp(periode) - pd.DateOffset(months=1)
    cur = prov_values(df, jenis_list, periode)
    old = prov_values(df, jenis_list, prev).rename(columns={"nilai": "lama"})
    if old.empty:
        return None
    m = cur.merge(old, on="provinsi")
    m = m[m["lama"] > 0]
    m["nilai"] = (m["nilai"] - m["lama"]) / m["lama"] * 100
    return m[["provinsi", "nilai"]]

# -----------------------------------------------------------------------------
# 4. SIDEBAR
# -----------------------------------------------------------------------------
PAGES = [
    ("home",   "Ringkasan Nasional", ":material/dashboard:"),
    ("prov",   "Analisis Provinsi",  ":material/map:"),
    ("market", "Jelajah Pasar",      ":material/storefront:"),
    ("gap",    "Selisih Harga",      ":material/compare_arrows:"),
    ("bencana", "Beras vs Bencana", ":material/warning:"),
]

if "page" not in st.session_state:
    st.session_state.page = "home"
if "compact" not in st.session_state:
    st.session_state.compact = False


# CATATAN: jangan beri nama fungsi "go" -> bentrok dengan plotly.graph_objects as go
def set_page(key):
    st.session_state.page = key


def toggle_compact():
    st.session_state.compact = not st.session_state.compact


compact = st.session_state.compact

if compact:
    st.markdown("""
    <style>
        [data-testid="stSidebar"] {
            width: 84px !important; min-width: 84px !important; max-width: 84px !important;
        }
        [data-testid="stSidebar"] .stButton > button { justify-content: center; padding: .55rem .4rem; }
        [data-testid="stSidebar"] .stButton > button [data-testid="stMarkdownContainer"] { display: none; }
        [data-testid="stSidebar"] .stButton > button span { margin: 0 !important; }
    </style>
    """, unsafe_allow_html=True)

with st.sidebar:
    if compact:
        st.image("https://img.icons8.com/emoji/96/duck-emoji.png", width=40)
        st.button("", icon=":material/chevron_right:", key="toggle",
                  on_click=toggle_compact, help="Lebarkan sidebar", use_container_width=True)
    else:
        h1, h2 = st.columns([5, 1])
        with h1:
            st.image("https://img.icons8.com/emoji/96/duck-emoji.png", width=56)
            st.markdown("### BebekBerazz")
            st.caption("Data Warehouse & Rice Price Intelligence")
        with h2:
            st.button("", icon=":material/chevron_left:", key="toggle",
                      on_click=toggle_compact, help="Ciutkan sidebar")

    if not compact:
        st.markdown('<div class="nav-label">Menu</div>', unsafe_allow_html=True)
    for key, label, icon in PAGES:
        st.button(
            label, icon=icon, key=f"nav_{key}",
            on_click=set_page, args=(key,),
            type="primary" if st.session_state.page == key else "secondary",
            use_container_width=True, help=label,
        )

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    bg = card_background()
    if compact:
        st.markdown(
            f'<div class="side-card mini" style="background:{bg}">'
            f'<div class="circle">🌾</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(f"""
        <div class="side-card" style="background:{bg}">
            <div class="top">
                <div class="circle">🌾</div>
                <div>
                    <div class="by">{TEAM_NAME}</div>
                    <div class="name">BebekBerazz</div>
                </div>
            </div>
            <div class="desc">Pantau harga dan produksi beras Indonesia dalam satu dashboard.</div>
            <div class="hint">Sumber data resmi ↗</div>
            <div class="pills">
                <a class="source-link" href="{BPS_URL}" target="_blank" rel="noopener"><b>BPS</b><span>Harga grosir ↗</span></a>
                <a class="source-link" href="{PIHPS_URL}" target="_blank" rel="noopener"><b>PIHPS</b><span>Harga provinsi ↗</span></a>
                <a class="source-link" href="{SP2KP_URL}" target="_blank" rel="noopener"><b>SP2KP</b><span>Harga pasar ↗</span></a>
                <a class="source-link" href="{BDSP_URL}" target="_blank" rel="noopener"><b>BDSP</b><span>Produksi beras ↗</span></a>
            </div>
        </div>
        """, unsafe_allow_html=True)

menu = st.session_state.page

# -----------------------------------------------------------------------------
# 5. HEADER HALAMAN
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# 5. HALAMAN DASHBOARD
# -----------------------------------------------------------------------------
PROV_QUERY = "SELECT * FROM province_summary ORDER BY tahun, bulan_num"
MARKET_QUERY = "SELECT * FROM market_summary ORDER BY tahun, bulan_num"
GROSIR_QUERY = "SELECT * FROM db_grosir.harga_nasional_bulanan ORDER BY tahun, bulan_num"
PROD_QUERY = "SELECT * FROM db_produksi.produksi_beras ORDER BY periode"
GAP_QUERY = "SELECT * FROM price_gap_summary ORDER BY tahun, bulan_num"


def province_data():
    d = optional_data(PROV_QUERY, "avg_harga")
    if d.empty:
        return d
    d = d.dropna(subset=["provinsi", "jenis_beras"])
    # Setiap provinsi-jenis-periode hanya satu observasi untuk agregasi.
    d = d.groupby(["tahun", "bulan_num", "provinsi", "jenis_beras"], as_index=False)["avg_harga"].mean()
    return with_period(d)


def market_data():
    d = optional_data(MARKET_QUERY, "harga")
    if d.empty:
        return d
    d = d.dropna(subset=["provinsi", "nama_pasar", "jenis_beras"])
    d = d.groupby(["tahun", "bulan_num", "provinsi", "nama_pasar", "jenis_beras"], as_index=False)["harga"].mean()
    return with_period(d)


def last_value(d, value):
    if d.empty:
        return None, None, None
    d = monthly_series(d, value)
    return d[value].iloc[-1], d["periode"].iloc[-1], pct_change(d[value], d["periode"])


def rank_bars(d, name, value, title, color, height=360, highlight=None, unit="Rp/kg"):
    if d.empty:
        st.info("Tidak ada data pada pilihan ini.")
        return
    d = d.sort_values(value, ascending=True)
    colors = ["#F6C445" if x == highlight else color for x in d[name]]
    fig = go.Figure(go.Bar(x=d[value], y=d[name], orientation="h", marker_color=colors,
                          text=[fmt_number(x, 1 if unit == "%" else 0) for x in d[value]],
                          textposition="auto", cliponaxis=False,
                          hovertemplate=f"%{{y}}<br>%{{x:,.{1 if unit == '%' else 0}f}} {unit}<extra></extra>"))
    fig.update_layout(title=title, xaxis_title=unit, yaxis_title=None)
    fig = style_fig(fig, height, False)
    fig.update_layout(hovermode="closest", margin=dict(l=10, r=45, t=50, b=30))
    fig.update_xaxes(rangemode="tozero", zeroline=True, zerolinecolor="#8A94A5")
    fig.update_yaxes(automargin=True, tickfont=dict(size=11), tickformat=None)
    st.plotly_chart(fig, use_container_width=True)


def map_change(d, kinds, period):
    # Bandingkan keranjang jenis yang sama pada kedua bulan di tiap provinsi.
    part = d if not kinds else d[d["jenis_beras"].isin(kinds)]
    now = part[part["periode"] == period]
    before = part[part["periode"] == pd.Timestamp(period)-pd.DateOffset(months=1)]
    pairs = now.merge(before, on=["provinsi", "jenis_beras"], suffixes=("_now", "_before"))
    if pairs.empty:
        return pd.DataFrame(columns=["provinsi", "nilai"])
    pairs = pairs.groupby("provinsi", as_index=False)[["avg_harga_now", "avg_harga_before"]].mean()
    pairs["nilai"] = (pairs["avg_harga_now"] / pairs["avg_harga_before"] - 1) * 100
    return pairs[["provinsi", "nilai"]]


def home_prices(df_prov, df_grosir):
    ritel = national_retail(df_prov) if not df_prov.empty else pd.DataFrame()
    grosir = monthly_series(df_grosir, "harga") if not df_grosir.empty else pd.DataFrame()
    gv, gp, gd = last_value(grosir, "harga")
    rv, rp_date, rd = last_value(ritel, "avg_harga")
    common = (ritel.merge(grosir, on="periode", how="inner").sort_values("periode")
              if not ritel.empty and not grosir.empty else pd.DataFrame())
    gap = None if common.empty else common["avg_harga"].iloc[-1] - common["harga"].iloc[-1]
    gap_note = "Tidak ada bulan yang cocok" if common.empty else period_label(common["periode"].iloc[-1])
    latest_prov = (prov_values(df_prov, None, rp_date).sort_values("nilai", ascending=False)
                   if rp_date is not None else pd.DataFrame())
    c1,c2,c3,c4 = st.columns(4)
    with c1:
        kpi("Harga grosir (Rp/kg)", rp(gv), gd, period_label(gp) if gp is not None else "Data tidak tersedia")
    with c2:
        kpi("Rata-rata ritel (Rp/kg)", rp(rv), rd, period_label(rp_date) if rp_date is not None else "Data tidak tersedia")
    with c3:
        kpi("Ritel − grosir (Rp/kg)", rp(gap), note=gap_note)
    with c4:
        kpi("Provinsi termahal", latest_prov.iloc[0]["provinsi"] if not latest_prov.empty else "—",
            note=f"{rp(latest_prov.iloc[0]['nilai'])}/kg · {period_label(rp_date)}" if not latest_prov.empty else "Data tidak tersedia", small=True)
    st.caption("Ritel: rata-rata sederhana antarprovinsi, dengan bobot sama per provinsi; jenis beras mengikuti data yang tersedia. Selisih bukan margin distribusi.")
    if len(ritel) >= 2:
        first, last = ritel.iloc[0], ritel.iloc[-1]
        change = (last["avg_harga"] / first["avg_harga"] - 1) * 100
        arah = "naik" if change > 0 else "turun" if change < 0 else "tetap"
        low = latest_prov.iloc[-1]
        insight(f"{period_label(first['periode'])} – {period_label(last['periode'])}: harga ritel rata-rata <b>{arah} {fmt_number(abs(change),1)}%</b>. "
                f"Provinsi termurah pada periode terbaru: <b>{html.escape(str(low['provinsi']))}</b> ({rp(low['nilai'])}/kg).")
    if not ritel.empty or not grosir.empty:
        fig = go.Figure()
        dates = []
        if not grosir.empty:
            plot_series(fig, grosir, "harga", "Grosir (BPS)", "#F6C445")
            dates.extend(grosir["periode"])
        if not ritel.empty:
            plot_series(fig, ritel, "avg_harga", "Ritel provinsi (PIHPS)", "#4299E1")
            dates.extend(ritel["periode"])
        fig.update_layout(title="Tren harga grosir vs ritel", yaxis_title="Harga (Rp/kg)")
        st.plotly_chart(style_period_fig(fig, dates), use_container_width=True)
        st.caption("Garis mengikuti cakupan masing-masing sumber; perbedaan kualitas dan cakupan dapat memengaruhi perbandingan.")
    if df_prov.empty:
        st.warning("Data ritel provinsi belum tersedia; peta dan peringkat tidak dapat ditampilkan.")
        return
    st.markdown("##### 🗺️ Peta harga beras nasional")
    c1,c2,c3 = st.columns(3)
    with c1:
        kind = st.selectbox("Jenis beras:", [ALL_JENIS] + sorted(df_prov["jenis_beras"].unique()), key="home_jenis")
    kinds = None if kind == ALL_JENIS else [kind]
    eligible = df_prov if kinds is None else df_prov[df_prov["jenis_beras"].isin(kinds)]
    options = month_order(eligible)
    with c2:
        selected = st.selectbox("Periode:", options, index=len(options)-1, key="home_bulan")
    with c3:
        mode = st.selectbox("Tampilkan:", ["Harga rata-rata (Rp/kg)", "Perubahan vs bulan lalu (%)"], key="home_mode")
    period = month_map(eligible)[selected]
    is_change = mode.startswith("Perubahan")
    vals = map_change(df_prov, kinds, period) if is_change else prov_values(df_prov, kinds, period)
    if vals.empty:
        st.info("Data untuk perbandingan bulan sebelumnya belum tersedia." if is_change else "Data tidak tersedia untuk pilihan ini.")
        return
    if is_change:
        st.caption("Merah = kenaikan, hijau = penurunan. Pada peta 3D, tinggi menunjukkan besarnya perubahan, bukan arahnya.")
        show_map(vals, "Perubahan (%)", fmt="+.2f", scale=CHANGE_SCALE, midpoint=0, height=465)
    else:
        show_map(vals, "Rp/kg", height=465)
    st.caption(f"{selected} · {kind} · {len(vals)} provinsi terdata")
    asc = vals.sort_values("nilai")
    c1,c2 = st.columns(2)
    with c1:
        rank_bars(asc.tail(5), "provinsi", "nilai", "5 perubahan tertinggi" if is_change else "5 provinsi termahal", "#F56565", 300, unit="%" if is_change else "Rp/kg")
    with c2:
        rank_bars(asc.head(5), "provinsi", "nilai", "5 perubahan terendah" if is_change else "5 provinsi termurah", "#48BB78", 300, unit="%" if is_change else "Rp/kg")


def home_production():
    prod = optional_data(PROD_QUERY, "produksi_ton")
    if prod.empty:
        st.warning("Data produksi beras belum tersedia.")
        return
    # Sumber sebelumnya menyimpan produksi nasional bulanan. Rata-rata baris
    # ganda mencegah penghitungan ganda nilai nasional; bukan menjumlah wilayah.
    prod = prod.groupby(["tahun", "bulan_num"], as_index=False)["produksi_ton"].mean()
    prod = with_period(prod)
    d = select_year(prod, "Tahun produksi dan harga:", "home_tahun_prod")
    st.caption(f"Produksi nasional (BDSP): {period_caption(d)}. Total hanya menjumlah bulan yang tersedia.")
    high, low = d.loc[d["produksi_ton"].idxmax()], d.loc[d["produksi_ton"].idxmin()]
    c1,c2,c3 = st.columns(3)
    with c1:
        kpi("Total produksi terdata", f"{fmt_number(d['produksi_ton'].sum())} ton", note=f"{len(d)} bulan · {fmt_number(d['produksi_ton'].mean())} ton/bulan", small=True)
    with c2:
        kpi("Produksi tertinggi", period_label(high["periode"]), note=f"{fmt_number(high['produksi_ton'])} ton", small=True)
    with c3:
        kpi("Produksi terendah", period_label(low["periode"]), note=f"{fmt_number(low['produksi_ton'])} ton", small=True)
    # Satu grafik untuk seluruh produksi dan harga yang cocok per bulan.
    # Left join menjaga data produksi meskipun harga belum tersedia.
    market = market_data()
    harga = pd.DataFrame({"periode": pd.Series(dtype="datetime64[ns]"),
                          "harga_pasar_rata": pd.Series(dtype=float),
                          "jumlah_pasar": pd.Series(dtype=int)})
    if not market.empty:
        med = market[market["jenis_beras"].str.contains("medium", case=False, na=False)]
        if not med.empty:
            # Satu pasar pada satu bulan mendapat satu bobot.
            med = med.groupby(["periode", "provinsi", "nama_pasar"], as_index=False)["harga"].mean()
            harga = med.groupby("periode", as_index=False).agg(
                harga_pasar_rata=("harga", "mean"), jumlah_pasar=("harga", "count"))
    combined = d.merge(harga, on="periode", how="left").sort_values("periode")
    matched = combined.dropna(subset=["produksi_ton", "harga_pasar_rata"])
    st.caption("Batang: produksi nasional (BDSP). Garis: rata-rata sederhana harga Beras Medium "
               "antar pasar terdata (SP2KP), dengan cakupan pasar yang dapat berubah. "
               f"{len(matched)} bulan memiliki kedua data.")
    fig = go.Figure(go.Bar(x=combined["periode"], y=combined["produksi_ton"], width=18*86400000,
                           name="Produksi (ton)", marker_color="#48BB78", opacity=.75,
                           customdata=combined["periode_label"],
                           hovertemplate="%{customdata}<br>%{y:,.0f} ton<extra>Produksi</extra>"))
    if not matched.empty:
        plot_series(fig, combined, "harga_pasar_rata", "Harga Medium (Rp/kg)", "#F6C445", axis="y2")
        fig.update_layout(yaxis2=dict(title="Harga (Rp/kg)", overlaying="y", side="right",
                                      showgrid=False, tickformat=","))
    else:
        st.info("Belum ada harga Beras Medium pada periode produksi yang dipilih. Grafik tetap menampilkan produksi.")
    fig.update_layout(title="Produksi beras nasional vs harga pasar Medium",
                      yaxis=dict(title="Produksi (ton)", rangemode="tozero"), hovermode="x unified")
    fig = style_period_fig(fig, combined["periode"], 445)
    fig.update_layout(margin=dict(l=15, r=65 if not matched.empty else 15, t=50, b=85))
    fig.update_xaxes(range=[combined["periode"].min()-pd.Timedelta(days=12),
                            combined["periode"].max()+pd.Timedelta(days=12)])
    st.plotly_chart(fig, use_container_width=True)
    n = len(matched)
    if n >= 3 and matched["produksi_ton"].nunique()>1 and matched["harga_pasar_rata"].nunique()>1:
        r = matched[["produksi_ton", "harga_pasar_rata"]].corr().iloc[0,1]
        direction = "negatif" if r < 0 else "positif" if r > 0 else "nol"
        insight(f"Korelasi Pearson: <b>{fmt_number(r,3)}</b> ({n} bulan). Hubungan linear {direction}; "
                "korelasi deskriptif ini bukan bukti sebab-akibat dan belum mengendalikan tren, musim, atau perubahan cakupan pasar.")
    else:
        st.caption("Korelasi tidak ditampilkan: perlu minimal tiga pasangan bulan dan variasi pada kedua variabel.")
    with st.expander("📋 Lihat dan unduh data produksi & harga"):
        table = combined.set_index("periode_label")[["produksi_ton", "harga_pasar_rata", "jumlah_pasar"]].rename(
            columns={"produksi_ton":"Produksi (ton)","harga_pasar_rata":"Harga Medium (Rp/kg)","jumlah_pasar":"Jumlah pasar"})
        table.index.name = "Periode"
        st.caption("Harga yang belum tersedia dibiarkan kosong, bukan nol.")
        csv_table(table.round(2), "produksi_vs_harga.csv", "prod_cmp_download")
        table_prod = d.set_index("periode_label")[["produksi_ton"]].rename(columns={"produksi_ton":"Produksi (ton)"})
        table_prod.index.name = "Periode"
        st.download_button("⬇️ Unduh CSV produksi saja", table_prod.to_csv().encode("utf-8-sig"),
                           file_name="produksi_beras.csv", mime="text/csv", key="prod_download")


def page_home():
    st.subheader("🏠 Ringkasan Nasional")
    tab_prices, tab_prod = st.tabs(["Harga Beras", "Produksi & Harga"])
    with tab_prices:
        home_prices(province_data(), optional_data(GROSIR_QUERY, "harga"))
    with tab_prod:
        home_production()


def page_province():
    st.subheader("🗺️ Analisis Provinsi")
    df = province_data()
    if df.empty:
        st.warning("Data provinsi belum tersedia.")
        return
    c1,c2 = st.columns([1,1])
    with c1:
        dyear = select_year(df, "Tahun:", "prov_year")
    with c2:
        prov = st.selectbox("Pilih provinsi:", sorted(dyear["provinsi"].unique()), key="prov_select")
    kinds_all = sorted(dyear.loc[dyear["provinsi"] == prov,"jenis_beras"].unique())
    kinds = st.multiselect("Jenis beras:", kinds_all, default=kinds_all, key=f"prov_kinds_{prov}_{dyear['tahun'].min()}_{dyear['tahun'].max()}")
    if not kinds:
        st.info("Pilih minimal satu jenis beras.")
        return
    comparison = dyear[dyear["jenis_beras"].isin(kinds)]
    d = comparison[comparison["provinsi"] == prov]
    if d.empty:
        st.info("Tidak ada data untuk pilihan ini.")
        return
    nat = national_retail(comparison)
    pm = monthly_series(d, "avg_harga")
    latest = pm.iloc[-1]
    last = latest["periode"]
    nat_match = nat.loc[nat["periode"] == last, "avg_harga"]
    gap = latest["avg_harga"] - nat_match.iloc[0] if len(nat_match) else None
    st.caption(period_caption(d) + " · Harga dalam Rp/kg")
    c1,c2,c3 = st.columns(3)
    with c1:
        kpi("Harga rata-rata terbaru", rp(latest["avg_harga"]), pct_change(pm["avg_harga"], pm["periode"]), period_label(last))
    with c2:
        label = "Tidak ada pembanding" if gap is None else "Lebih mahal dari nasional" if gap>0 else "Lebih murah dari nasional" if gap<0 else "Sama dengan nasional"
        kpi("Selisih vs nasional", ("+" if gap is not None and gap>0 else "")+rp(gap), note=label)
    with c3:
        kpi("Harga rata-rata terendah–tertinggi", f"{rp(pm['avg_harga'].min())} – {rp(pm['avg_harga'].max())}", note="Dalam periode terpilih", small=True)
    fig = grouped_lines(d, "avg_harga", "jenis_beras", f"Perkembangan harga di {prov}")
    plot_series(fig, nat, "avg_harga", "Rata-rata nasional (jenis terpilih)", "#FFFFFF", dash="dash")
    st.plotly_chart(style_period_fig(fig, pd.concat([d["periode"],nat["periode"]])), use_container_width=True)
    st.caption("Pembanding nasional: rata-rata sederhana antarprovinsi untuk jenis terpilih yang tersedia; bukan rata-rata tertimbang.")
    st.markdown("##### Posisi harga dibandingkan provinsi lain")
    opts = month_order(comparison)
    month = st.selectbox("Periode perbandingan:", opts, index=len(opts)-1, key="prov_bulan")
    vals = prov_values(comparison, kinds, month_map(comparison)[month]).dropna(subset=["nilai"])
    if vals.empty:
        st.info("Tidak ada data pada periode tersebut.")
        return
    vals["rank"] = vals["nilai"].rank(ascending=False, method="min").astype(int)
    pos = vals[vals["provinsi"] == prov]
    if not pos.empty:
        insight(f"{month}: <b>{html.escape(str(prov))}</b> berada di peringkat <b>{pos.iloc[0]['rank']} dari {len(vals)}</b> provinsi termahal ({rp(pos.iloc[0]['nilai'])}/kg).")
    else:
        st.info(f"{prov} tidak memiliki data pada {month}.")
    col_map, col_rank = st.columns([3, 2])
    height = max(465, len(vals)*23)
    with col_map:
        st.caption("Provinsi terpilih ditandai garis putih; warna peta mengikuti harga pada periode pilihan.")
        show_map(vals,"Rp/kg",highlight=prov,height=height)
    with col_rank:
        rank_bars(vals,"provinsi","nilai",f"Peringkat harga provinsi · {month}","#718096",height,highlight=prov)


def market_single(df, prov):
    markets = sorted(df["nama_pasar"].unique())
    selected = st.selectbox("Pilih pasar:", markets, key=f"market_single_{prov}")
    d = df[df["nama_pasar"]==selected]
    if d.empty:
        st.info("Tidak ada data pasar terpilih.")
        return
    last = d["periode"].max()
    st.caption(f"{period_caption(d)} · Harga terakhir: {period_label(last)} · Rp/kg")
    latest = d[d["periode"] == last].groupby("jenis_beras")["harga"].mean()
    cols = st.columns(len(latest))
    for col,(kind,value) in zip(cols, latest.items()):
        hist = monthly_series(d[d["jenis_beras"]==kind],"harga")
        with col:
            kpi(kind,rp(value),pct_change(hist["harga"],hist["periode"]),note=period_label(last))
    fig = grouped_lines(d,"harga","jenis_beras",f"Tren harga di {selected}")
    st.plotly_chart(style_period_fig(fig,d["periode"]),use_container_width=True)
    with st.expander("📋 Lihat dan unduh tabel data"):
        tbl = d.pivot_table(index="periode_label",columns="jenis_beras",values="harga").reindex(month_order(d))
        tbl.index.name="Periode"
        csv_table(tbl.round(2),f"harga_{selected}.csv","market_single_download")
    return selected


def market_compare(df, prov, colors, reference_market=None):
    if df["nama_pasar"].nunique()<2:
        st.info(f"Hanya satu pasar terdata di {prov} pada tahun pilihan. Perbandingan belum tersedia.")
        return
    kind = st.selectbox("Jenis beras:",sorted(df["jenis_beras"].unique()),key="cmp_jenis_pasar")
    base = df[df["jenis_beras"]==kind]
    markets = sorted(base["nama_pasar"].unique())
    if len(markets)<2:
        st.info("Hanya satu pasar memiliki data jenis beras ini.")
        return
    # Pilihan pasar berada di luar kedua tab visualisasi.
    selected = st.multiselect("Pilih pasar yang ingin dibandingkan:", markets,
                              default=([reference_market] + [m for m in markets if m != reference_market])[:5] if reference_market in markets else markets[:5],key=f"cmp_markets_{prov}_{kind}_{base['tahun'].min()}_{base['tahun'].max()}")
    if not selected:
        st.info("Pilih minimal satu pasar.")
        return
    d = base[base["nama_pasar"].isin(selected)]
    tr, tt = st.tabs(["Peringkat Harga", "Tren Antar Pasar"])
    with tr:
        opts = month_order(d)
        month = st.selectbox("Periode peringkat:",opts,index=len(opts)-1,key="cmp_bulan_pasar")
        dm = d[d["periode_label"]==month].groupby("nama_pasar",as_index=False)["harga"].mean().sort_values("harga")
        if not dm.empty:
            lo,hi = dm.iloc[0],dm.iloc[-1]
            c1,c2,c3=st.columns(3)
            with c1:
                kpi("Rata-rata pasar terpilih",rp(dm["harga"].mean()),note=f"{len(dm)} dari {len(selected)} pasar terpilih terdata")
            with c2:
                kpi("Pasar termahal",hi["nama_pasar"],note=f"{rp(hi['harga'])}/kg",small=True)
            with c3:
                kpi("Pasar termurah",lo["nama_pasar"],note=f"{rp(lo['harga'])}/kg",small=True)
            if reference_market in dm["nama_pasar"].values and len(dm)>1:
                reference_price = dm.loc[dm["nama_pasar"] == reference_market, "harga"].iloc[0]
                diff = reference_price - dm["harga"].mean()
                status = f"{rp(abs(diff))}/kg lebih mahal dari" if diff>0 else f"{rp(abs(diff))}/kg lebih murah dari" if diff<0 else "sama dengan"
                st.caption(f"{reference_market}: {status} rata-rata pasar terpilih.")
            if len(dm)<len(selected):
                st.caption("Pasar tanpa data pada bulan ini tidak dimasukkan ke peringkat atau rata-rata.")
            if len(dm)>1:
                st.caption(f"Rentang harga antar pasar terpilih: {rp(hi['harga']-lo['harga'])}/kg.")
            fig = go.Figure(go.Bar(x=dm["harga"],y=dm["nama_pasar"],orientation="h",
                marker_color=[colors[m] for m in dm["nama_pasar"]],text=dm["harga"].map(rp),textposition="auto",
                hovertemplate="%{y}<br>Rp%{x:,.0f}/kg<extra></extra>"))
            fig.update_layout(title=f"Peringkat {kind} · {month}",xaxis_title="Harga (Rp/kg)")
            fig=style_fig(fig,max(300,len(dm)*39),False)
            fig.update_layout(hovermode="closest",margin=dict(l=10,r=35,t=50,b=30))
            fig.update_xaxes(rangemode="tozero")
            fig.update_yaxes(automargin=True,tickformat=None)
            st.plotly_chart(fig,use_container_width=True)
    with tt:
        st.caption(period_caption(d)+f" · {len(selected)} pasar terpilih")
        fig=grouped_lines(d,"harga","nama_pasar",f"Tren {kind} antar pasar di {prov}", colors=colors)
        st.plotly_chart(style_period_fig(fig,d["periode"]),use_container_width=True)
    with st.expander("📋 Lihat dan unduh matriks perbandingan"):
        tbl=d.pivot_table(index="nama_pasar",columns="periode_label",values="harga").reindex(columns=month_order(d))
        tbl.index.name="Pasar"
        csv_table(tbl.round(2),f"perbandingan_pasar_{prov}.csv","market_cmp_download")


def page_market():
    st.subheader("🏪 Jelajah Pasar")
    df=market_data()
    if df.empty:
        st.warning("Data pasar belum tersedia.")
        return
    c1,c2=st.columns(2)
    with c1:
        dyear=select_year(df,"Tahun:","market_year")
    with c2:
        prov=st.selectbox("Pilih provinsi:",sorted(dyear["provinsi"].unique()),key="market_prov")
    d=dyear[dyear["provinsi"]==prov]
    t1,t2=st.tabs(["Detail Pasar","Perbandingan Antar Pasar"])
    # Warna tetap untuk satu pasar, di kedua grafik dan lintas filter tahun.
    all_markets=sorted(df.loc[df["provinsi"]==prov,"nama_pasar"].unique())
    market_palette=COLOR_PALETTE+["#22D3EE","#EC4899","#A3E635","#A78BFA","#FB7185","#2DD4BF","#CBD5E1","#F97316"]
    colors={m:market_palette[i % len(market_palette)] for i,m in enumerate(all_markets)}
    with t1:
        reference_market=market_single(d,prov)
    with t2:
        market_compare(d,prov,colors,reference_market)


def page_gap():
    st.subheader("🔍 Selisih Harga Provinsi vs Grosir Nasional")
    st.caption("Selisih = harga ritel provinsi − grosir nasional. Merah: positif; hijau: negatif. Perbandingan lintas sumber, bukan margin distribusi.")
    df=optional_data(GAP_QUERY,"gap_provinsi_grosir")
    if df.empty:
        st.warning("Belum ada data ritel dan grosir dengan periode yang cocok.")
        return
    df=df.dropna(subset=["jenis_beras"])
    if "provinsi" in df:
        df=df.dropna(subset=["provinsi"])
        df=df.groupby(["tahun","bulan_num","jenis_beras","provinsi"],as_index=False)["gap_provinsi_grosir"].mean()
        df=with_period(df)
    if df.empty:
        st.info("Belum ada observasi selisih yang valid.")
        return
    c1,c2,c3=st.columns(3)
    with c1:
        dy=select_year(df,"Tahun:","gap_year")
    with c2:
        kind=st.selectbox("Jenis beras:",sorted(dy["jenis_beras"].unique()),key="gap_jenis")
    d=dy[dy["jenis_beras"]==kind]
    opts=month_order(d)
    with c3:
        month=st.selectbox("Periode peringkat:",opts,index=len(opts)-1,key="gap_periode")
    st.caption(period_caption(d)+" · Peringkat dan KPI mengikuti periode pilihan.")
    if "provinsi" in d:
        dm=d[d["periode_label"]==month].groupby("provinsi",as_index=False)["gap_provinsi_grosir"].mean().sort_values("gap_provinsi_grosir")
        if not dm.empty:
            lo,hi=dm.iloc[0],dm.iloc[-1]
            c1,c2,c3=st.columns(3)
            with c1:
                kpi("Rata-rata selisih (Rp/kg)",rp(dm["gap_provinsi_grosir"].mean()),note=f"{month} · {len(dm)} provinsi")
            with c2:
                kpi("Selisih tertinggi",hi["provinsi"],note=f"{rp(hi['gap_provinsi_grosir'])}/kg",small=True)
            with c3:
                kpi("Selisih terendah",lo["provinsi"],note=f"{rp(lo['gap_provinsi_grosir'])}/kg",small=True)
            value=dm["gap_provinsi_grosir"]
            dm["warna"]=value.map(lambda v:"Lebih mahal" if v>0 else "Lebih murah" if v<0 else "Sama")
            fig=px.bar(dm,x="gap_provinsi_grosir",y="provinsi",orientation="h",color="warna",
                       color_discrete_map={"Lebih mahal":"#F56565","Lebih murah":"#48BB78","Sama":"#718096"},
                       title=f"Selisih per provinsi — {kind} ({month})",labels={"gap_provinsi_grosir":"Selisih (Rp/kg)","provinsi":""},
                       category_orders={"provinsi":dm["provinsi"].tolist()})
            fig.update_layout(legend_title=None)
            fig=style_fig(fig,max(420,len(dm)*23))
            fig.update_layout(hovermode="closest")
            fig.update_xaxes(rangemode="tozero",zeroline=True,zerolinecolor="#A0AAB8")
            fig.update_yaxes(automargin=True)
            st.plotly_chart(fig,use_container_width=True)
    with st.expander("📦 Lihat sebaran selisih sepanjang waktu (box plot)"):
        st.caption("Kotak: 50% data di tengah. Garis tengah: median. Titik: observasi provinsi.")
        fig=px.box(d,x="periode",y="gap_provinsi_grosir",points="all",labels={"periode":"Periode","gap_provinsi_grosir":"Selisih (Rp/kg)"},color_discrete_sequence=["#F6C445"])
        fig.add_hline(y=0,line_dash="dash",line_color="#FFFFFF")
        st.plotly_chart(style_period_fig(fig,d["periode"],500,False),use_container_width=True)


# -----------------------------------------------------------------------------
# 6. HALAMAN 5: BERAS VS BENCANA (database kelompok lain)
# -----------------------------------------------------------------------------
BENCANA_PATH = "databases/bencana.duckdb"


@st.cache_data(ttl=600, show_spinner="Memuat data bencana...")
def load_bencana(path, modified):
    # modified dipakai sebagai bagian cache key agar perubahan file terbaca.
    conn = duckdb.connect(path, read_only=True)
    try:
        return conn.execute('''
            SELECT b.bulan AS periode, p.provinsi, j.jenis_bencana,
                   f.jumlah_kejadian
            FROM main.fact_bencana f
            JOIN main.dim_bulan b ON f.bulan = b.bulan
            JOIN main.dim_provinsi p ON f.provinsi_id = p.provinsi_id
            JOIN main.dim_jenis_bencana j ON f.jenis_bencana_id = j.jenis_bencana_id
            ORDER BY b.bulan, p.provinsi, j.jenis_bencana
        ''').df()
    finally:
        conn.close()


def disaster_pairs(events, prices):
    """Agregasi pada granularitas provinsi-bulan sebelum join satu-ke-satu."""
    e = events.groupby(["prov_key", "periode"], as_index=False).agg(
        provinsi=("provinsi", "first"), kejadian=("jumlah_kejadian", "sum"))
    # Satu harga per pasar per bulan, lalu bobot sama untuk setiap pasar.
    p = prices.groupby(["prov_key", "periode", "nama_pasar"], as_index=False)["harga"].mean()
    p = p.groupby(["prov_key", "periode"], as_index=False).agg(
        harga=("harga", "mean"), jumlah_pasar=("nama_pasar", "nunique"))
    paired = e.merge(p, on=["prov_key", "periode"], how="inner", validate="one_to_one")
    return e, paired.sort_values(["periode", "provinsi"])


def page_bencana():
    st.subheader("🌧️ Beras vs Bencana")
    st.caption("Analisis keterkaitan jumlah kejadian bencana tercatat dengan harga beras pasar (SP2KP).")
    if not os.path.isfile(BENCANA_PATH):
        st.warning(f"Database belum ditemukan: {BENCANA_PATH}. Pastikan file sudah tersedia di folder databases.")
        return
    try:
        ev = load_bencana(BENCANA_PATH, os.stat(BENCANA_PATH).st_mtime_ns).copy()
    except Exception:
        LOGGER.exception("Gagal membaca database bencana")
        st.error("Database bencana tidak dapat dibaca. Periksa nama tabel dan kolomnya.")
        return
    ev["periode"] = pd.to_datetime(ev["periode"], errors="coerce").dt.to_period("M").dt.to_timestamp()
    ev["jumlah_kejadian"] = pd.to_numeric(ev["jumlah_kejadian"], errors="coerce")
    ev = ev.dropna(subset=["periode", "jumlah_kejadian", "provinsi", "jenis_bencana"])
    ev = ev[ev["jumlah_kejadian"].ge(0) & ev["jumlah_kejadian"].lt(float("inf"))].copy()
    ev["prov_key"] = ev["provinsi"].map(key_of)
    ev = ev[ev["prov_key"].ne("")]
    if ev.empty:
        st.info("Belum ada catatan bencana yang valid.")
        return
    ev["tahun"] = ev["periode"].dt.year
    prices = market_data()
    if prices.empty:
        st.warning("Data harga pasar belum tersedia untuk dibandingkan.")
        return
    prices = prices.copy()
    prices["prov_key"] = prices["provinsi"].map(key_of)
    prices = prices[prices["prov_key"].ne("")]
    years = sorted(set(ev["tahun"]) & set(prices["tahun"]))
    if not years:
        st.info("Tidak ada tahun yang beririsan antara database bencana dan harga pasar.")
        return
    c1,c2,c3,c4 = st.columns([1,2,2,2])
    with c1:
        year = st.selectbox("Tahun:", years, index=len(years)-1, key="disaster_year")
    ey = ev[ev["tahun"] == year]
    py = prices[prices["tahun"] == year]
    provinces = ey.drop_duplicates("prov_key").set_index("prov_key")["provinsi"].to_dict()
    with c2:
        province = st.selectbox("Provinsi:", [""] + sorted(provinces, key=lambda k: provinces[k]),
                                format_func=lambda k: provinces[k] if k else "Semua provinsi", key="disaster_province")
    with c3:
        kinds = sorted(ey["jenis_bencana"].unique())
        disaster = st.selectbox("Jenis bencana:", ["Semua jenis"] + kinds, key="disaster_kind")
    with c4:
        rice_kinds = sorted(py["jenis_beras"].unique())
        medium = next((i for i,k in enumerate(rice_kinds) if str(k).strip().casefold() == "beras medium"), 0)
        rice = st.selectbox("Jenis beras:", rice_kinds, index=medium, key="disaster_rice")
    e = ey if disaster == "Semua jenis" else ey[ey["jenis_bencana"] == disaster]
    p = py[py["jenis_beras"] == rice]
    if province:
        e = e[e["prov_key"] == province]
        p = p[p["prov_key"] == province]
    if e.empty:
        st.info("Tidak ada catatan bencana pada pilihan ini; bukan berarti tidak terjadi bencana.")
        return
    recorded, matched = disaster_pairs(e, p)
    c1,c2,c3,c4 = st.columns(4)
    with c1:
        kpi("Kejadian tercatat", fmt_number(recorded["kejadian"].sum()), note=f"{year} · semua catatan sesuai filter")
    with c2:
        kpi("Provinsi tercatat", fmt_number(recorded["prov_key"].nunique()), note="Sesuai filter bencana")
    with c3:
        kpi("Pasangan data cocok", f"{len(matched)}/{len(recorded)}", note="Pasangan provinsi–bulan")
    with c4:
        kpi("Rata-rata harga cocok", rp(matched["harga"].mean()) if not matched.empty else "—", note="Rp/kg · bobot sama per pasangan")
    if matched.empty:
        st.info("Belum ada pasangan provinsi dan bulan yang cocok untuk jenis beras ini. Coba filter lainnya.")
        return
    st.caption("Grafik perbandingan hanya memakai pasangan provinsi–bulan yang memiliki kedua data. Catatan yang hilang tidak dianggap nol; cakupan provinsi dapat berubah tiap bulan.")
    monthly = matched.groupby("periode", as_index=False).agg(kejadian=("kejadian", "sum"),
                harga=("harga", "mean"), provinsi_terdata=("prov_key", "nunique"))
    timeline = pd.date_range(monthly["periode"].min(), monthly["periode"].max(), freq="MS")
    monthly = monthly.set_index("periode").reindex(timeline).rename_axis("periode").reset_index()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=monthly["periode"], y=monthly["kejadian"], name="Kejadian bencana",
                        marker_color="#F56565", opacity=.8, width=20*86400000,
                        customdata=monthly["provinsi_terdata"],
                        hovertemplate="%{y:,.0f} kejadian<br>%{customdata:.0f} provinsi cocok<extra></extra>"))
    fig.add_trace(go.Scatter(x=monthly["periode"], y=monthly["harga"], name=f"Harga {rice}",
                             mode="lines+markers", line=dict(color="#F6C445", width=3), yaxis="y2",
                             connectgaps=False, hovertemplate="Rp%{y:,.0f}/kg<extra></extra>"))
    fig.update_layout(title="Tren kejadian bencana dan harga beras", yaxis=dict(title="Jumlah kejadian", rangemode="tozero"),
                      yaxis2=dict(title="Harga (Rp/kg)", overlaying="y", side="right", showgrid=False))
    fig = style_period_fig(fig, monthly["periode"], height=465)
    fig.update_layout(margin=dict(l=15,r=75,t=55,b=85))
    fig.update_yaxes(showgrid=False, selector=dict(overlaying="y"))
    fig.update_layout(
        yaxis2=dict(tickformat=",.0f", hoverformat=",.0f"),
        separators=",."
    )
    fig.update_xaxes(range=[timeline[0]-pd.Timedelta(days=16),timeline[-1]+pd.Timedelta(days=16)])
    st.plotly_chart(fig, use_container_width=True)
    st.markdown("##### Keterkaitan jumlah kejadian dan harga")
    scatter = px.scatter(matched, x="kejadian", y="harga", hover_name="provinsi",
                         hover_data={"periode": "|%b %Y", "jumlah_pasar": True, "harga": ":,.0f"},
                         labels={"kejadian":"Jumlah kejadian", "harga":"Harga (Rp/kg)", "periode":"Periode", "jumlah_pasar":"Pasar terdata"},
                         color_discrete_sequence=["#F6C445"], title="Sebaran harga dan bencana per provinsi–bulan")
    scatter.update_traces(marker=dict(size=9, opacity=.7))
    scatter = style_fig(scatter, 380, False)
    scatter.update_layout(hovermode="closest")
    scatter.update_xaxes(rangemode="tozero")
    scatter.update_yaxes(tickformat=",.0f", hoverformat=",.0f")
    scatter.update_layout(separators=",.")
    st.plotly_chart(scatter, use_container_width=True)
    if len(matched) >= 3 and matched["kejadian"].nunique() > 1 and matched["harga"].nunique() > 1:
        r = matched["kejadian"].corr(matched["harga"])
        if pd.notna(r):
            direction = "positif" if r > 0 else "negatif" if r < 0 else "nol"
            insight(f"Korelasi Pearson: <b>{fmt_number(r, 3)}</b> ({direction}; {len(matched)} pasangan provinsi–bulan). Ini hubungan deskriptif, bukan bukti bahwa bencana menyebabkan perubahan harga. Perbedaan harga antarwilayah, musim, dan faktor lain belum dikendalikan.")
    else:
        st.caption("Korelasi tidak ditampilkan: diperlukan minimal tiga pasangan dan variasi pada kedua variabel.")
    with st.expander("📋 Lihat dan unduh data hasil pencocokan"):
        table = matched.assign(periode=matched["periode"].dt.strftime("%Y-%m"))[["provinsi","periode","kejadian","harga","jumlah_pasar"]]
        table = table.rename(columns={"provinsi":"Provinsi","periode":"Periode","kejadian":"Jumlah kejadian","harga":"Harga rata-rata (Rp/kg)","jumlah_pasar":"Jumlah pasar"})
        csv_table(table.round(2).reset_index(drop=True), f"beras_bencana_{year}.csv", "disaster_download")
    st.caption("Sumber khusus menu: SP2KP (harga pasar) dan bencana.duckdb (dataset kelompok lain; sumber primer dan kelengkapan pencatatan belum terverifikasi).")


# Navigasi lima menu. Footer tampil sekali di setiap menu.
PAGES_RENDER={"home":page_home,"prov":page_province,"market":page_market,"gap":page_gap,"bencana":page_bencana}
PAGES_RENDER.get(menu,page_home)()
source_footer()
