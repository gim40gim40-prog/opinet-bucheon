import html
import os
import urllib.parse
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="부천시 유가 대시보드",
    page_icon="⛽",
    layout="centered",
    initial_sidebar_state="collapsed",
)

BASE_URL = "https://www.opinet.co.kr/api"
DEFAULT_CITY_NAME = "부천"
FALLBACK_BUCHEON_CODE = "0205"

BRAND_MAP = {
    "SKE": "SK에너지",
    "GSC": "GS칼텍스",
    "HDO": "HD현대오일뱅크",
    "SOL": "S-OIL",
    "RTE": "자영알뜰",
    "RTX": "고속도로알뜰",
    "NHO": "농협알뜰",
    "ETC": "자가상표",
    "E1G": "E1",
    "SKG": "SK가스",
}

BRAND_STYLE = {
    "S-OIL": ("#FFF4CC", "#8A6D00", "#F3DC8A"),
    "GS칼텍스": ("#E3F7F5", "#146C65", "#AEE4DF"),
    "HD현대오일뱅크": ("#FCECE4", "#A64B2A", "#F2CBB8"),
    "SK에너지": ("#FDEAEA", "#A82A2A", "#F5C2C2"),
    "자영알뜰": ("#EEF4E8", "#3D6620", "#CCE0BA"),
    "농협알뜰": ("#EEF4E8", "#3D6620", "#CCE0BA"),
}

PROD_MAP = {
    "B034": "고급휘발유",
    "B027": "보통휘발유",
    "D047": "자동차경유",
    "K015": "자동차부탄(LPG)",
}


def get_saved_api_key() -> str:
    try:
        if "OPINET_API_KEY" in st.secrets:
            return str(st.secrets["OPINET_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("OPINET_API_KEY", "").strip()


st.markdown(
    """
    <style>
        .stApp {
            background-color: #FAF7F2;
            color: #2D2620;
        }
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 520px;
        }
        .hero-card {
            background: linear-gradient(135deg, #FCEAD2 0%, #F8E1C4 100%);
            border-radius: 20px;
            padding: 18px 20px;
            margin-bottom: 14px;
            box-shadow: 0 4px 12px rgba(138, 108, 72, 0.08);
            border: 1px solid #F0D9BC;
        }
        .hero-title {
            font-size: 1.3rem;
            font-weight: 800;
            color: #3B2F24;
            margin: 0 0 4px 0;
        }
        .hero-sub {
            font-size: 0.85rem;
            color: #7A6754;
            margin: 0;
        }
        .summary-grid {
            display: grid;
            grid-template-columns: 1.15fr 0.95fr 0.95fr;
            gap: 10px;
            margin-bottom: 16px;
        }
        .summary-card {
            background: #FFFFFF;
            border-radius: 16px;
            padding: 12px 10px;
            box-shadow: 0 3px 10px rgba(90, 72, 52, 0.06);
            border: 1px solid #EFE9E0;
            text-align: center;
        }
        .summary-label {
            font-size: 0.72rem;
            color: #8C7D6B;
            margin-bottom: 5px;
            font-weight: 600;
        }
        .summary-val {
            font-size: 0.98rem;
            font-weight: 800;
            color: #2D2620;
            line-height: 1.25;
            word-break: keep-all;
        }
        .summary-val.accent {
            color: #D96B43;
        }
        .station-card {
            background: #FFFFFF;
            border-radius: 18px;
            padding: 14px 15px;
            margin-bottom: 11px;
            box-shadow: 0 4px 12px rgba(90, 72, 52, 0.06);
            border: 1px solid #EFE9E0;
            display: flex;
            align-items: center;
            gap: 12px;
        }
        .rank-badge {
            width: 34px;
            min-width: 34px;
            text-align: center;
            font-size: 1.35rem;
            font-weight: 800;
            color: #7D6E5D;
        }
        .station-info {
            flex: 1;
            min-width: 0;
        }
        .station-name {
            font-size: 0.98rem;
            font-weight