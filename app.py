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

    st.markdown(f"## ⛽ {sigun_name} {prod_name} 최저가")
    st.caption(f"{sigun_name} ({sigun_code}) · {prod_name} · 최저가순 {len(df)}곳")

    if df.empty:
        st.warning(f"{sigun_name}({sigun_code}) 조건으로 조회된 주유소 데이터가 없습니다.")
        st.stop()

    c1, c2, c3 = st.columns(3)
    c1.metric("🏆 최저가 주유소", str(df.iloc[0]["주유소명"]))
    c2.metric("💰 최저 가격", f"{int(df['가격(원/L)'].min()):,}원")
    c3.metric("📊 평균 가격", f"{df['가격(원/L)'].mean():,.1f}원")

    st.divider()

    for idx, row in df.iterrows():
        rank = idx + 1
        medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"**{rank}위**")
        price_str = f"{int(row['가격(원/L)']):,}원" + (" / L" if rank == 1 else "")

        with st.container(border=True):
            left, right = st.columns([2.3, 1])
            with left:
                st.markdown(f"{medal} **{row['주유소명']}**")
                st.caption(f"🏷️ {row['상표']}")
            with right:
                st.markdown(f"**{price_str}**")
                st.link_button("📍 구글지도 보기", row["구글지도"], use_container_width=True)

    if st.button("🔄 정보 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")
