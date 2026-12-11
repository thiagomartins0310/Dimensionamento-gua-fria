"""Levantamento de materiais e orçamento para alvenaria e reboco."""
from datetime import date

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Orçamento de Alvenaria e Reboco", page_icon="🧱", layout="wide")

# Dimensões em cm: (largura/espessura da parede, altura, comprimento), preço unitário padrão em R$
BLOCOS = {
    "Cerâmico 8 furos (9x19x19)": ((9, 19, 19), 0.90),
    "Cerâmico estrutural (14x19x39)": ((14, 19, 39), 3.80),
    "Concreto de vedação (14x19x39)": ((14, 19, 39), 4.20),
    "Maciço comum, a cutelo (5x10x20)": ((5, 10, 20), 0.80),
    "Maciço comum, meia-vez (10x5x20)": ((10, 5, 20), 0.80),
}
REVESTIMENTOS = {"Sem reboco": 0, "1 lado": 1, "2 lados": 2}

# Premissas dos traços em volume
FATOR_SECO = 1.45       # m³ de materiais soltos por m³ de argamassa pronta
DENS_CIMENTO = 1200     # kg/m³ (massa unitária)
DENS_CAL = 600          # kg/m³ (massa unitária)
ESP_CHAPISCO = 0.005    # m


def consumo_traco(cimento, cal, areia):
    """Consumo por m³ de argamassa: (kg de cimento, kg de cal, m³ de areia)."""
    unidade = FATOR_SECO / (cimento + cal + areia)
    return (unidade * cimento * DENS_CIMENTO, unidade * cal * DENS_CAL, unidade * areia)


def num(valor, casas=2):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl(valor):
    return f"R$ {num(valor)}"


def teto(valor):
    return int(np.ceil(round(float(valor), 6)))


def areas(p):
    bruta = p["comprimento"] * p["altura"]
    vaos = (p["portas"] * p["porta_l"] * p["porta_a"]
            + p["janelas"] * p["janela_l"] * p["janela_a"])
    liquida = max(bruta - vaos, 0.0)
    return bruta, vaos, liquida, liquida * REVESTIMENTOS[p["revestimento"]]


def parede(nome, comp, alt, portas, janelas, rev, porta_l=0.8, porta_a=2.1, janela_l=1.2, janela_a=1.0):
    return dict(nome=nome, comprimento=comp, altura=alt, portas=portas, janelas=janelas,
                revestimento=rev, porta_l=porta_l, porta_a=porta_a,
                janela_l=janela_l, janela_a=janela_a)


def carregar_exemplo():
    st.session_state.paredes = [
        parede("Parede Sala", 5.0, 2.8, 0, 1, "2 lados"),
        parede("Parede Quarto", 4.0, 2.8, 1, 1, "2 lados"),
        parede("Muro Externo", 10.0, 2.0, 0, 0, "1 lado"),
    ]


def limpar():
    st.session_state.paredes = []


def excluir():
    i = st.session_state.get("excluir_idx")
    if i is not None and i < len(st.session_state.paredes):
        st.session_state.paredes.pop(i)


st.session_state.setdefault("paredes", [])

st.title("🧱 Alvenaria e Reboco")
st.caption("Levantamento de materiais e orçamento estimado (não inclui mão de obra).")
st.button("Carregar Exemplo de Obra", type="primary", on_click=carregar_exemplo, width="stretch")
resumo = st.container()

aba1, aba2, aba3 = st.tabs(["1. Paredes e Medidas", "2. Lista de Compras e Custos",
                            "3. Gráficos e Exportação"])

# ---------------- Aba 1: entrada de dados ----------------
with aba1:
    st.subheader("Bloco e juntas")
    nome_bloco = st.selectbox("Tipo de bloco (largura x altura x comprimento, cm)", list(BLOCOS))
    c1, c2 = st.columns(2)
    junta = c1.number_input("Junta de assentamento (cm)", 0.5, 3.0, 1.5, 0.1) / 100
    esp_reboco = c2.number_input("Espessura do reboco (cm)", 0.5, 5.0, 2.0, 0.5) / 100

    st.subheader("Adicionar parede")
    with st.form("nova_parede", clear_on_submit=True):
        nome = st.text_input("Identificação da parede", placeholder="Ex.: Parede da cozinha")
        c1, c2 = st.columns(2)
        comp = c1.number_input("Comprimento (m)", 0.1, 500.0, 4.0, 0.1)
        alt = c2.number_input("Altura (m)", 0.1, 20.0, 2.8, 0.1)
        portas = c1.number_input("Quantidade de portas", 0, 50, 0, 1)
        janelas = c2.number_input("Quantidade de janelas", 0, 50, 0, 1)
        with st.expander("Medidas das portas e janelas"):
            e1, e2 = st.columns(2)
            porta_l = e1.number_input("Largura da porta (m)", 0.4, 6.0, 0.80, 0.05)
            porta_a = e2.number_input("Altura da porta (m)", 0.5, 5.0, 2.10, 0.05)
            janela_l = e1.number_input("Largura da janela (m)", 0.2, 8.0, 1.20, 0.05)
            janela_a = e2.number_input("Altura da janela (m)", 0.2, 5.0, 1.00, 0.05)
        rev = st.radio("Revestimento", list(REVESTIMENTOS), index=2, horizontal=True)
        enviar = st.form_submit_button("Adicionar parede", width="stretch")

    if enviar:
        nova = parede(nome.strip() or f"Parede {len(st.session_state.paredes) + 1}",
                      comp, alt, int(portas), int(janelas), rev,
                      porta_l, porta_a, janela_l, janela_a)
        bruta, vaos, _, _ = areas(nova)
        if (portas and porta_a > alt) or (janelas and janela_a > alt):
            st.error("Há um vão mais alto que a parede. Ajuste as medidas.")
        elif (portas and porta_l > comp) or (janelas and janela_l > comp):
            st.error("Há um vão mais largo que a parede. Ajuste as medidas.")
        elif vaos >= bruta:
            st.error("A área dos vãos é maior ou igual à área da parede. Ajuste as medidas.")
        else:
            st.session_state.paredes.append(nova)
            st.success(f"{nova['nome']} adicionada.")

paredes = st.session_state.paredes
linhas = []
for p in paredes:
    bruta, vaos, liquida, revest = areas(p)
    linhas.append({"Parede": p["nome"], "Comp. (m)": p["comprimento"], "Altura (m)": p["altura"],
                   "Portas": p["portas"], "Janelas": p["janelas"],
                   "Revestimento": p["revestimento"], "Área bruta (m²)": bruta,
                   "Vãos (m²)": vaos, "Alvenaria líquida (m²)": liquida,
                   "Revestimento (m²)": revest})
df_paredes = pd.DataFrame(linhas)

with aba1:
    st.subheader("Paredes cadastradas")
    if paredes:
        st.dataframe(df_paredes.round(2), hide_index=True)
        st.selectbox("Parede para excluir", range(len(paredes)), key="excluir_idx",
                     format_func=lambda i: f"{i + 1}. {paredes[i]['nome']}")
        c1, c2 = st.columns(2)
        c1.button("Excluir parede", on_click=excluir, width="stretch")
        c2.button("Limpar todas", on_click=limpar, width="stretch")
    else:
        st.info("Adicione uma parede ou toque em Carregar Exemplo de Obra.")

# ---------------- Aba 2: perdas, preços e cálculo ----------------
(larg, h_bloco, c_bloco), preco_padrao = BLOCOS[nome_bloco]
L, H, e = c_bloco / 100, h_bloco / 100, larg / 100
blocos_m2 = 1 / ((L + junta) * (H + junta))
arg_m2 = (1 - blocos_m2 * L * H) * e

with aba2:
    st.subheader("Perdas")
    c1, c2 = st.columns(2)
    perda_bloco = c1.slider("Perda/quebra de blocos (%)", 0, 30, 10) / 100
    perda_arg = c2.slider("Desperdício de argamassa (%)", 0, 50, 15) / 100

    st.subheader("Preços unitários")
    st.caption("Valores de referência. Substitua pelas cotações da sua região.")
    c1, c2 = st.columns(2)
    p_bloco = c1.number_input("Bloco (R$/unidade)", 0.0, value=preco_padrao, step=0.05,
                              key=f"preco_{nome_bloco}")
    c1.caption(f"Milheiro: {brl(p_bloco * 1000)}")
    p_cimento = c2.number_input("Cimento CP-II, saco 50 kg (R$)", 0.0, value=40.0, step=1.0)
    p_cal = c1.number_input("Cal CH-III, saco 20 kg (R$)", 0.0, value=18.0, step=0.5)
    p_areia = c2.number_input("Areia média lavada (R$/m³)", 0.0, value=160.0, step=5.0)

area_liq = float(df_paredes["Alvenaria líquida (m²)"].sum()) if paredes else 0.0
area_rev = float(df_paredes["Revestimento (m²)"].sum()) if paredes else 0.0

v_assent = area_liq * arg_m2
v_chapisco = area_rev * ESP_CHAPISCO
v_reboco = area_rev * esp_reboco

cim_128, cal_128, areia_128 = consumo_traco(1, 2, 8)
cim_13, _, areia_13 = consumo_traco(1, 0, 3)
v_128 = v_assent + v_reboco
blocos_liq = area_liq * blocos_m2
cimento_kg = v_128 * cim_128 + v_chapisco * cim_13
cal_kg = v_128 * cal_128
areia_m3 = v_128 * areia_128 + v_chapisco * areia_13

fb, fa = 1 + perda_bloco, 1 + perda_arg
areia_perda = areia_m3 * fa
carrinhos = teto(areia_perda / 0.060)

# (insumo, unidade, líquido, com perda, quantidade a comprar, preço, observação)
insumos = [
    (nome_bloco, "un", blocos_liq, blocos_liq * fb, teto(blocos_liq * fb), p_bloco,
     f"{num(blocos_m2)} blocos/m²"),
    ("Cimento CP-II", "saco 50 kg", cimento_kg / 50, cimento_kg * fa / 50,
     teto(cimento_kg * fa / 50), p_cimento, f"{num(cimento_kg * fa, 1)} kg com perda"),
    ("Cal hidratada CH-III", "saco 20 kg", cal_kg / 20, cal_kg * fa / 20,
     teto(cal_kg * fa / 20), p_cal, f"{num(cal_kg * fa, 1)} kg com perda"),
    ("Areia média lavada", "m³", areia_m3, areia_perda, teto(areia_perda * 10) / 10, p_areia,
     f"{carrinhos} carrinhos de 60 L"),
]
df_compras = pd.DataFrame(insumos, columns=["Insumo", "Unidade", "Líquido", "Com perda",
                                            "Comprar", "Preço (R$)", "Observação"])
df_compras["Subtotal (R$)"] = df_compras["Comprar"] * df_compras["Preço (R$)"]
total = float(df_compras["Subtotal (R$)"].sum())
custo_m2 = total / area_liq if area_liq else 0.0
total_blocos = int(df_compras.at[0, "Comprar"])
sacos_cimento = int(df_compras.at[1, "Comprar"])

with resumo:
    m = st.columns(4)
    m[0].metric("Área líquida", f"{num(area_liq)} m²")
    m[1].metric("Total de blocos", f"{num(total_blocos, 0)} un")
    m[2].metric("Cimento (50 kg)", f"{sacos_cimento} sacos")
    m[3].metric("Custo estimado", brl(total))

with aba2:
    st.subheader("Lista de compras fechada")
    if paredes:
        tabela = df_compras.copy()
        for col in ["Líquido", "Com perda", "Comprar"]:
            tabela[col] = [num(v, 2 if u != "un" or col != "Comprar" else 0)
                           for v, u in zip(df_compras[col], df_compras["Unidade"])]
        for col in ["Preço (R$)", "Subtotal (R$)"]:
            tabela[col] = df_compras[col].map(brl)
        st.dataframe(tabela, hide_index=True)
        c1, c2 = st.columns(2)
        c1.metric("Custo total dos materiais", brl(total))
        c2.metric("Custo por m² de parede", brl(custo_m2))
        with st.expander("Memória de cálculo"):
            st.latex(r"N = \frac{1}{(L+j)(H+j)} \qquad V_{arg} = [1 - N \cdot (L \cdot H)] \cdot e")
            st.markdown(
                f"- Blocos: **{num(blocos_m2)} un/m²**; argamassa: **{num(arg_m2, 4)} m³/m²**\n"
                f"- Assentamento: **{num(v_assent, 3)} m³**; chapisco: **{num(v_chapisco, 3)} m³**; "
                f"reboco: **{num(v_reboco, 3)} m³**\n"
                f"- Traço 1:2:8 por m³: {num(cim_128, 0)} kg de cimento, {num(cal_128, 0)} kg de cal, "
                f"{num(areia_128)} m³ de areia\n"
                f"- Traço 1:3 por m³: {num(cim_13, 0)} kg de cimento, {num(areia_13)} m³ de areia\n"
                f"- Premissas: fator de volume seco {num(FATOR_SECO)}; cimento {DENS_CIMENTO} kg/m³; "
                f"cal {DENS_CAL} kg/m³. São coeficientes estimativos, não uma composição oficial "
                "SINAPI/TCPO.")
    else:
        st.info("Cadastre paredes na aba 1 para gerar a lista.")

# ---------------- Aba 3: gráficos e exportação ----------------
with aba3:
    if not paredes:
        st.info("Cadastre paredes na aba 1 para ver gráficos e baixar arquivos.")
    else:
        nomes = ["Blocos", "Cimento", "Cal", "Areia"]
        config = {"displayModeBar": False}
        legenda = dict(orientation="h", y=-0.15)

        st.subheader("Distribuição dos custos")
        rosca = px.pie(names=nomes, values=df_compras["Subtotal (R$)"], hole=0.55)
        rosca.update_traces(textinfo="percent")
        rosca.update_layout(legend=legenda, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(rosca, config=config)

        st.subheader("Material líquido e acréscimos (R$)")
        preco = df_compras["Preço (R$)"]
        barras = go.Figure([
            go.Bar(name="Líquido", x=nomes, y=df_compras["Líquido"] * preco),
            go.Bar(name="Perda/desperdício", x=nomes,
                   y=(df_compras["Com perda"] - df_compras["Líquido"]) * preco),
            go.Bar(name="Arredondamento da compra", x=nomes,
                   y=(df_compras["Comprar"] - df_compras["Com perda"]) * preco),
        ])
        barras.update_layout(barmode="stack", legend=legenda, yaxis_title="R$",
                             separators=",.", margin=dict(l=10, r=10, t=10, b=10))
        barras.update_traces(hovertemplate="%{x}: R$ %{y:,.2f}")
        st.plotly_chart(barras, config=config)

        # CSV no padrão do Excel brasileiro: ";" e vírgula decimal
        formato = dict(index=False, sep=";", decimal=",", float_format="%.2f")
        csv = "\n".join([
            "PAREDES", df_paredes.to_csv(**formato),
            "LISTA DE COMPRAS", df_compras.to_csv(**formato),
            f"CUSTO TOTAL (R$);{total:.2f}".replace(".", ","),
            f"CUSTO POR M2 (R$);{custo_m2:.2f}".replace(".", ","),
        ])

        itens = [
            f"• {total_blocos} un de {nome_bloco}",
            f"• {sacos_cimento} sacos de cimento CP-II (50 kg)",
            f"• {int(df_compras.at[2, 'Comprar'])} sacos de cal CH-III (20 kg)",
            f"• {num(df_compras.at[3, 'Comprar'], 1)} m³ de areia média lavada "
            f"(aprox. {carrinhos} carrinhos de 60 L)",
        ]
        txt = "\n".join([
            "*LISTA DE COMPRAS - ALVENARIA E REBOCO*",
            f"Data: {date.today():%d/%m/%Y}", "", *itens, "",
            f"Área de alvenaria: {num(area_liq)} m²",
            f"*Total estimado: {brl(total)}* (somente materiais)",
        ])

        st.subheader("Exportar")
        c1, c2 = st.columns(2)
        c1.download_button("Baixar planilha (.csv)", csv.encode("utf-8-sig"),
                           "orcamento_alvenaria.csv", "text/csv", width="stretch")
        c2.download_button("Baixar lista (.txt)", txt.encode("utf-8"),
                           "lista_de_compras.txt", "text/plain", width="stretch")
        st.caption("Ou copie o texto abaixo pelo ícone no canto e cole no WhatsApp.")
        st.code(txt, language=None)
