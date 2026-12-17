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

BRAND_BADGE = {
    "S-OIL": ("#FFF2C6", "#8A6800", "#EED482"),
    "GS칼텍스": ("#DFF5F2", "#146861", "#A8DFD9"),
    "HD현대오일뱅크": ("#FBE8DE", "#9E4627", "#EDC3AE"),
    "SK에너지": ("#FCE6E6", "#9E2828", "#F0BABA"),
    "자영알뜰": ("#EBF3E4", "#3B611F", "#C5DBA8"),
    "농협알뜰": ("#EBF3E4", "#3B611F", "#C5DBA8"),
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


saved_key = get_saved_api_key()

with st.sidebar:
    st.header("조회 설정")
    api_key = st.text_input(
        "오피넷 API 키",
        value=saved_key,
        type="password",
    ).strip()

    prodcd = st.selectbox(
        "유종",
        options=list(PROD_MAP.keys()),
        format_func=lambda x: PROD_MAP[x],
        index=0,
    )
    cnt = st.slider("표시할 주유소 수(최저가순)", min_value=5, max_value=20, value=15)

if not api_key:
    st.info("왼쪽 사이드바(`>>`)에서 오피넷 API 키를 입력해 주세요.")
    st.stop()


@st.cache_data(ttl=600)
def fetch_area_items(api_code: str, area: str | None = None) -> dict:
    params = {"out": "json", "code": api_code}
    if area:
        params["area"] = area
    res = requests.get(f"{BASE_URL}/areaCode.do", params=params, timeout=10)
    res.raise_for_status()
    return res.json()


def find_bucheon_sigun_code(api_code: str) -> tuple[str, str]:
    try:
        sigun_data = fetch_area_items(api_code, area="02")
        for item in sigun_data.get("RESULT", {}).get("OIL", []):
            area_cd = str(item.get("AREA_CD", "")).strip()
            area_nm = str(item.get("AREA_NM", "")).strip()
            if DEFAULT_CITY_NAME in area_nm and area_cd:
                return area_cd, area_nm
    except Exception:
        pass
    return FALLBACK_BUCHEON_CODE, "부천시"


@st.cache_data(ttl=600)
def fetch_stations(api_code: str, area_code: str, product_code: str, limit: int) -> pd.DataFrame:
    res = requests.get(
        f"{BASE_URL}/lowTop10.do",
        params={
            "out": "json",
            "code": api_code,
            "area": area_code,
            "prodcd": product_code,
            "cnt": limit,
        },
        timeout=10,
    )
    res.raise_for_status()
    items = res.json().get("RESULT", {}).get("OIL", [])
    if not items:
        return pd.DataFrame()

    df = pd.DataFrame(items)
    df["PRICE"] = pd.to_numeric(df["PRICE"], errors="coerce")
    df["상표"] = df["POLL_DIV_CD"].map(BRAND_MAP).fillna(df["POLL_DIV_CD"])
    df = df.rename(columns={"OS_NM": "주유소명", "PRICE": "가격(원/L)"})
    df = df.sort_values("가격(원/L)", ascending=True).reset_index(drop=True)
    df["구글지도"] = df["주유소명"].apply(
        lambda name: f"https://www.google.com/maps/search/?api=1&query=부천+{urllib.parse.quote(str(name))}"
    )
    return df[["주유소명", "상표", "가격(원/L)", "구글지도"]]


try:
    sigun_code, sigun_name = find_bucheon_sigun_code(api_key)
    df = fetch_stations(api_key, sigun_code, prodcd, cnt)
    prod_name = PROD_MAP[prodcd]

    if df.empty:
        st.warning(f"{sigun_name}({sigun_code}) 조건으로 조회된 주유소 데이터가 없습니다.")
        st.stop()

    hero_title = html.escape(f"⛽ {sigun_name} {prod_name} 최저가")
    hero_sub = html.escape(f"{sigun_name} ({sigun_code}) · {prod_name} · 최저가순 {len(df)}곳")
    min_name = html.escape(str(df.iloc[0]["주유소명"]))
    min_price = html.escape(f"{int(df['가격(원/L)'].min()):,}원")
    avg_price = html.escape(f"{df['가격(원/L)'].mean():,.1f}원")

    cards_parts = []
    for idx, row in df.iterrows():
        rank = idx + 1
        rank_html = {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"<span>{rank}</span>")
        name = html.escape(str(row["주유소명"]))
        brand = str(row["상표"])
        brand_esc = html.escape(brand)
        bg, fg, bd = BRAND_BADGE.get(brand, ("#F2ECE2", "#594D40", "#DFD4C3"))
        price_num = html.escape(f"{int(row['가격(원/L)']):,}원")
        unit_html = '<span class="unit"> / L</span>' if rank == 1 else ""
        map_url = html.escape(str(row["구글지도"]), quote=True)

        cards_parts.append(
            f'<div class="card">'
            f'<div class="rank">{rank_html}</div>'
            f'<div class="info">'
            f'<div class="name">{name}</div>'
            f'<span class="badge" style="background:{bg};color:{fg};border-color:{bd};">{brand_esc}</span>'
            f'</div>'
            f'<div class="right">'
            f'<div class="price">{price_num}{unit_html}</div>'
            f'<a class="map-link" href="{map_url}" target="_blank" rel="noopener noreferrer">📍 구글지도 보기</a>'
            f'</div>'
            f'</div>'
        )

    full_ui_html = (
        '<style>'
        'body { margin: 0; padding: 4px 2px 12px 2px; background: transparent; '
        'font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif; color: #2D2620; }'
        '.hero { background: linear-gradient(135deg, #FCEAD2 0%, #F7DFC0 100%); '
        'border: 1px solid #EED4B2; border-radius: 20px; padding: 16px 18px; margin-bottom: 12px; '
        'box-shadow: 0 4px 12px rgba(120, 92, 58, 0.08); }'
        '.hero h1 { margin: 0 0 4px 0; font-size: 1.25rem; line-height: 1.3; color: #3A2E23; word-break: keep-all; }'
        '.hero p { margin: 0; font-size: 0.8rem; color: #786552; }'
        '.stats { display: grid; grid-template-columns: 1.2fr 0.9fr 0.9fr; gap: 8px; margin-bottom: 14px; }'
        '.stat { background: #FFFFFF; border: 1px solid #EDE5D8; border-radius: 16px; padding: 11px 8px; '
        'text-align: center; box-shadow: 0 3px 10px rgba(90, 72, 52, 0.05); }'
        '.stat-k { font-size: 0.7rem; color: #8A7A68; font-weight: 700; margin-bottom: 4px; }'
        '.stat-v { font-size: 0.92rem; font-weight: 800; color: #2D2620; line-height: 1.25; word-break: keep-all; }'
        '.stat-v.hot { color: #D96B43; }'
        '.card { background: #FFFFFF; border: 1px solid #EDE5D8; border-radius: 18px; padding: 13px 14px; '
        'margin-bottom: 10px; display: flex; align-items: center; gap: 10px; '
        'box-shadow: 0 4px 12px rgba(90, 72, 52, 0.05); }'
        '.rank { width: 30px; min-width: 30px; text-align: center; font-size: 1.2rem; font-weight: 800; color: #7C6D5C; }'
        '.info { flex: 1; min-width: 0; }'
        '.name { font-size: 0.95rem; font-weight: 800; color: #2D2620; margin-bottom: 5px; '
        'white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }'
        '.badge { display: inline-block; font-size: 0.7rem; font-weight: 700; padding: 2px 8px; '
        'border-radius: 999px; border: 1px solid transparent; }'
        '.right { text-align: right; display: flex; flex-direction: column; align-items: flex-end; gap: 6px; flex-shrink: 0; }'
        '.price { font-size: 1rem; font-weight: 800; color: #D96B43; }'
        '.unit { font-size: 0.72rem; font-weight: 600; color: #C4785B; }'
        '.map-link { display: inline-block; text-decoration: none; background: #F5EFE6; color: #483C2F; '
        'border: 1px solid #E2D6C3; border-radius: 999px; padding: 4px 9px; font-size: 0.72rem; font-weight: 700; }'
        '</style>'
        f'<div class="hero"><h1>{hero_title}</h1><p>{hero_sub}</p></div>'
        f'<div class="stats">'
        f'<div class="stat"><div class="stat-k">🏆 최저가 주유소</div><div class="stat-v">{min_name}</div></div>'
        f'<div class="stat"><div class="stat-k">💰 최저 가격</div><div class="stat-v hot">{min_price}</div></div>'
        f'<div class="stat"><div class="stat-k">📊 평균 가격</div><div class="stat-v">{avg_price}</div></div>'
        f'</div>'
        + "".join(cards_parts)
    )

    estimated_height = 240 + len(df) * 86
    st.components.v1.html(full_ui_html, height=estimated_height, scrolling=False)

    if st.button("🔄 정보 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")
