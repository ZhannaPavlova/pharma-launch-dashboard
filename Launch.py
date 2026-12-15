
import streamlit as st
import pandas as pd
import numpy_financial as npf
import plotly.graph_objects as go

st.set_page_config(page_title="Pharma Commercial & M&A Valuation", layout="wide")

st.markdown("""
<style>
    .stApp {background-color: #FFFFFF; color: #051C2C; font-family: 'Segoe UI', Arial, sans-serif;}
    div[data-testid="stMetric"] {background-color: #F8FAFC; border-top: 3px solid #051C2C; padding: 12px 14px;}
    div[data-testid="stMetricLabel"] {font-size: 11px; font-weight: 600; text-transform: uppercase; color: #475467 !important;}
    div[data-testid="stMetricValue"] {font-size: 21px; font-weight: 700; color: #051C2C !important;}
    .action-title {font-size: 20px; font-weight: 700; color: #051C2C; border-bottom: 2px solid #051C2C; padding-bottom: 10px; margin-bottom: 20px;}
    section[data-testid="stSidebar"] {background-color: #F8FAFC; border-right: 1px solid #E4E7EC;}
    section[data-testid="stSidebar"] * {color: #051C2C !important;}
    section[data-testid="stSidebar"] input {background-color: #FFFFFF !important; color: #051C2C !important; border: 1px solid #D0D5DD !important;}
</style>
""", unsafe_allow_html=True)


with st.sidebar:
    st.markdown("### ПАРАМЕТРЫ АКТИВА И СДЕЛКИ")
    calc_mode = st.radio(
        "База расчета выручки (Top-Line)",
        ["От объема рынка (в рублях)", "От количества пациентов (воронкой)"]
    )
    is_edl = st.checkbox("Входит в перечень ЖНВЛП", value=False, help="Ограничивает индексацию цены и снижает базовый уровень скидок.")
    is_import = st.checkbox("Импорт / Контрактное пр-во (валютный риск)", value=True, help="Включает ежегодную валютную эскалацию COGS.")

    st.divider()
    st.markdown("#### 1. Инвестиции (CAPEX)")
    capex_deal = st.number_input("Покупка прав / R&D, млн ₽", min_value=0.0, value=1000.0, step=50.0)
    capex_reg = st.number_input("Регистрация / трансфер (Год 0–1), млн ₽", min_value=0.0, value=50.0, step=10.0)
    wacc = st.slider("Ставка дисконтирования (WACC), %", 5.0, 35.0, 18.0, 0.5) / 100

    st.divider()
    st.markdown("#### 2. Рынок, пациенты и выручка")
    market_rub = st.number_input("Объем рынка МНН / продажи бренда, млн ₽", min_value=0.0, value=1200.0, step=50.0, help="Используется при расчете от объема рынка (AlphaRM, DSM, ЕИС).")
    patients = st.number_input("Количество пациентов в РФ, чел.", min_value=0, value=50000, step=1000, help="Используется при расчете от пациентов (Минздрав РФ, МКБ-10).")
    packs_per_year = st.number_input("Упаковок на 1 пациента в год, шт.", min_value=1, value=12, step=1)
    pack_price = st.number_input("Цена 1 упаковки (Ex-Factory), ₽", min_value=10.0, value=2500.0, step=50.0)

    target_share = st.slider("Целевая доля (рынка или пациентов), %", 1.0, 150.0, 100.0 if "рынка" in calc_mode else 12.0, 1.0) / 100
    y1_destock = st.slider("Корректировка 1-го года (стоки / раскачка), %", 0, 80, 20, 5) / 100
    growth_rate = st.slider("Ежегодный темп роста (CAGR), %", -10.0, 30.0, 8.0, 1.0) / 100
    gtn_pct = st.slider("Gross-to-Net (скидки, ретро-бонусы), %", 0, 60, 15 if is_edl else 35, 1) / 100

    st.divider()
    st.markdown("#### 3. Затраты (OPEX)")
    cogs_pct = st.slider("COGS (себестоимость, % от Net Sales)", 5, 70, 30, 1) / 100
    fx_inflation = st.slider("Валютная эскалация COGS в год, %", 0.0, 20.0, 5.0, 0.5) / 100 if is_import else 0.0
    opex_pct = st.slider("Маркетинг и полевые силы (% от Net Sales)", 5, 60, 25, 1) / 100

    with st.expander("⚙️ Расширенные допущения"):
        tax_rate = st.slider("Налог на прибыль, %", 0, 35, 25, 1) / 100
        amort_years = st.number_input("Срок амортизации НМА, лет", min_value=1, max_value=15, value=5, step=1)
        promo_y1_mult = st.slider("Коэффициент промо-бюджета в 1-й год", 1.0, 2.0, 1.2, 0.05)
        price_index_cap = st.slider("Индексация цены (для пациентской модели), %", 0.0, 15.0, 4.5 if is_edl else 7.0, 0.5) / 100

years = [0, 1, 2, 3, 4, 5]
uptake_curve = [0.0, 0.25, 0.55, 0.85, 1.00, 1.00]
data = []
prev_gross = 0.0

for y in years:
    if y == 0:
        gross_sales = gtn = net_sales = cogs = opex = ebitda = taxes = 0.0
        capex = -(capex_deal + capex_reg * 0.7)
        fcf = capex
    else:
        if "рынка" in calc_mode:
            gross_sales = market_rub * target_share * (1 - y1_destock) if y == 1 else prev_gross * (1 + growth_rate)
        else:
            current_price = pack_price * ((1 + price_index_cap) ** (y - 1))
            active_patients = patients * target_share * uptake_curve[y] * (1 - y1_destock if y == 1 else 1.0)
            gross_sales = (active_patients * packs_per_year * current_price) / 1_000_000

        prev_gross = gross_sales
        gtn = gross_sales * gtn_pct
        net_sales = gross_sales - gtn
        cogs = net_sales * cogs_pct * ((1 + fx_inflation) ** (y - 1))
        opex = net_sales * opex_pct * (promo_y1_mult if y == 1 else 1.0)
        ebitda = net_sales - cogs - opex
        capex = -(capex_reg * 0.3) if y == 1 else 0.0
        amortization = (capex_deal / amort_years) if y <= amort_years else 0.0
        taxes = max(0.0, (ebitda - amortization) * tax_rate)
        fcf = ebitda - taxes + capex

    dcf = fcf / ((1 + wacc) ** y)
    data.append({
        "Год": f"Год {y}", "Gross Sales": round(gross_sales, 1), "Gross-to-Net": round(-gtn, 1),
        "Net Sales": round(net_sales, 1), "COGS": round(-cogs, 1), "OPEX (SFE+Mkt)": round(-opex, 1),
        "EBITDA": round(ebitda, 1), "CAPEX": round(capex, 1), "Налог": round(-taxes, 1),
        "FCF": round(fcf, 1), "DCF": round(dcf, 1)
    })

df = pd.DataFrame(data)
df["Накопительный DCF"] = df["DCF"].cumsum().round(1)

total_capex = abs(df["CAPEX"].sum())
npv = df["DCF"].sum()
irr = npf.irr(df["FCF"])
irr_display = f"{irr * 100:.1f}%" if pd.notna(irr) else "Н/Д"
roi = (df["FCF"].sum() / total_capex * 100) if total_capex > 0 else 0
ebitda_margin_y5 = (df.loc[5, "EBITDA"] / df.loc[5, "Net Sales"] * 100) if df.loc[5, "Net Sales"] > 0 else 0

payback_str = "> 5 лет"
for i in range(1, len(df)):
    if df.loc[i, "Накопительный DCF"] >= 0:
        exact_year = (i - 1) + abs(df.loc[i - 1, "Накопительный DCF"]) / df.loc[i, "DCF"]
        payback_str = f"{exact_year:.1f} года"
        break

st.caption("ИНВЕСТИЦИОННЫЙ МЕМОРАНДУМ | ОЦЕНКА КОММЕРЧЕСКОЙ ЭФФЕКТИВНОСТИ АКТИВА")
verdict = f"Проект создает стоимость: чистый NPV {npv:,.0f} млн ₽ (IRR {irr_display}), окупаемость {payback_str}" if npv > 0 else f"Проект убыточен (NPV {npv:,.0f} млн ₽): требуется пересмотр цены или Gross-to-Net"
st.markdown(f'<div class="action-title">{verdict}</div>', unsafe_allow_html=True)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("NPV (5 лет)", f"{npv:,.0f} млн ₽", delta="Создает стоимость" if npv > 0 else "Разрушает стоимость", delta_color="normal" if npv > 0 else "inverse")
c2.metric("IRR (Доходность)", irr_display, delta=f"WACC {wacc*100:.1f}%", delta_color="off")
c3.metric("ROI (Возврат инв.)", f"{roi:.0f}%")
c4.metric("Окупаемость (DPP)", payback_str)
c5.metric("CAPEX / EBITDA Год 5", f"{total_capex:,.0f} / {df.loc[5, 'EBITDA']:,.0f}")

col_left, col_right = st.columns([1.35, 1])

with col_left:
    st.markdown("**Динамика чистой выручки, EBITDA и окупаемости (млн ₽)**")
    fig_main = go.Figure()
    fig_main.add_trace(go.Bar(x=df["Год"], y=df["Net Sales"], name="Net Sales", marker_color="#051C2C", text=df["Net Sales"].apply(lambda x: f"{x:.0f}" if x > 0 else ""), textposition="outside"))
    fig_main.add_trace(go.Bar(x=df["Год"], y=df["EBITDA"], name="EBITDA", marker_color="#8C9BA5", text=df["EBITDA"].apply(lambda x: f"{x:.0f}" if x != 0 else ""), textposition="outside"))
    fig_main.add_trace(go.Scatter(x=df["Год"], y=df["Накопительный DCF"], name="Накопительный DCF", mode="lines+markers+text", line=dict(color="#2251FF", width=3), text=df["Накопительный DCF"].apply(lambda x: f"{x:.0f}"), textposition="top center"))
    y_max = max(df["Net Sales"].max(), df["Накопительный DCF"].max()) * 1.25
    y_min = min(df["Накопительный DCF"].min(), 0) * 1.25
    fig_main.update_layout(plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF", barmode="group", height=370, margin=dict(l=5, r=5, t=25, b=10), xaxis=dict(showgrid=False, linecolor="#051C2C"), yaxis=dict(showgrid=False, showticklabels=False, zeroline=True, zerolinecolor="#D0D5DD", range=[y_min, y_max]), legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0))
    st.plotly_chart(fig_main, use_container_width=True)

with col_right:
    st.markdown(f"**Мост формирования EBITDA в Год 5 (маржа {ebitda_margin_y5:.1f}%)**")
    y5 = df.loc[5]
    fig_wf = go.Figure(go.Waterfall(
        orientation="v", measure=["absolute", "relative", "total", "relative", "relative", "total"],
        x=["Gross Sales", "GtN скидки", "Net Sales", "COGS", "OPEX", "EBITDA"],
        y=[y5["Gross Sales"], y5["Gross-to-Net"], 0, y5["COGS"], y5["OPEX (SFE+Mkt)"], 0],
        text=[f"{y5['Gross Sales']:.0f}", f"{y5['Gross-to-Net']:.0f}", f"{y5['Net Sales']:.0f}", f"{y5['COGS']:.0f}", f"{y5['OPEX (SFE+Mkt)']:.0f}", f"{y5['EBITDA']:.0f}"],
        textposition="outside", decreasing=dict(marker=dict(color="#D92D20")), increasing=dict(marker=dict(color="#051C2C")), totals=dict(marker=dict(color="#051C2C"))
    ))
    wf_max = y5["Gross Sales"] * 1.25 if y5["Gross Sales"] > 0 else 100
    fig_wf.update_layout(plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF", height=370, margin=dict(l=5, r=5, t=25, b=10), xaxis=dict(showgrid=False, linecolor="#051C2C"), yaxis=dict(showgrid=False, showticklabels=False, zeroline=True, zerolinecolor="#D0D5DD", range=[0, wf_max]), showlegend=False)
    st.plotly_chart(fig_wf, use_container_width=True)

st.markdown("**Сводный отчет о прибылях и убытках и денежных потоках (P&L / Cash Flow), млн ₽**")
cols = ["Год", "Gross Sales", "Gross-to-Net", "Net Sales", "COGS", "OPEX (SFE+Mkt)", "EBITDA", "Налог", "CAPEX", "FCF", "Накопительный DCF"]
st.dataframe(df[cols].set_index("Год").T.style.format("{:,.1f}"), use_container_width=True)
