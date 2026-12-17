import os
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="부천시 유가 대시보드",
    page_icon="⛽",
    layout="wide",
    initial_sidebar_state="collapsed",  # 모바일에서 첫 화면을 넓게 쓰기 위해 접힘으로 시작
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


# 모바일 가독성 개선 CSS
st.markdown(
    """
    <style>
        .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
        div[data-testid="stMetricValue"] { font-size: 1.6rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

saved_key = get_saved_api_key()

with st.sidebar:
    st.header("조회 설정")
    api_key = st.text_input(
        "오피넷 API 키",
        value=saved_key,
        type="password",
        help=".streamlit/secrets.toml에 OPINET_API_KEY를 설정하면 자동 입력됩니다.",
    ).strip()

    prodcd = st.selectbox(
        "유종",
        options=list(PROD_MAP.keys()),
        format_func=lambda x: PROD_MAP[x],
        index=0,  # 기본: 고급휘발유
    )
    cnt = st.slider("표시할 주유소 수(최저가순)", min_value=5, max_value=20, value=15)

st.title(f"⛽ 부천시 {PROD_MAP[prodcd]} 최저가")

if not api_key:
    st.info("왼쪽 사이드바(`>>`)에서 오피넷 API 키를 입력하거나 `.streamlit/secrets.toml`에 저장해 주세요.")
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
    df.index = df.index + 1
    df.index.name = "순위"
    return df[["주유소명", "상표", "가격(원/L)"]]


try:
    sigun_code, sigun_name = find_bucheon_sigun_code(api_key)
    df = fetch_stations(api_key, sigun_code, prodcd, cnt)

    if df.empty:
        st.warning(f"{sigun_name}({sigun_code}) 조건으로 조회된 주유소 데이터가 없습니다.")
        st.stop()

    col1, col2, col3 = st.columns(3)
    col1.metric("최저가 주유소", df.iloc[0]["주유소명"])
    col2.metric("최저가", f"{int(df['가격(원/L)'].min()):,}원")
    col3.metric("평균가", f"{df['가격(원/L)'].mean():,.1f}원")

    st.subheader("주유소별 가격 비교")
    chart_df = df.set_index("주유소명")[["가격(원/L)"]]
    st.bar_chart(chart_df, height=280)

    st.subheader("최저가 목록")
    st.dataframe(
        df,
        use_container_width=True,
        column_config={
            "가격(원/L)": st.column_config.NumberColumn(format="%d원"),
        },
    )

    if st.button("🔄 지금 새로고침", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")