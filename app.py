"""Dashboard de ITBI de São Paulo. Como rodar:  streamlit run app.py"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from busca import IndiceOrdenado
from textos import texto_2019, texto_2026, texto_comparativo

ARQUIVO = Path(__file__).parent / "dados_tratados" / "itbi_dashboard.parquet"
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
COR = {2019: "#f47230", 2026: "#257de0"}  # cada ano tem sempre a mesma cor
TINTA, TINTA2, GRADE = "#191919", "#666666", "#e7e7e7"
MIN_VENDAS = 50  # mínimo de vendas para mostrar o m² de um bairro

st.set_page_config(page_title="ITBI São Paulo", page_icon="🏙️", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.2rem;padding-bottom:1rem;max-width:1500px}
header[data-testid="stHeader"]{display:none}
.faixa{background:#12355b;color:#fff;padding:14px 20px;border-radius:6px;margin-bottom:4px}
.faixa b{font-size:1.35rem}.faixa span{opacity:.85;font-size:.9rem;margin-left:12px}
.cartao{background:#fff;border:1px solid #e3e5e8;border-radius:6px;padding:12px 16px;height:100%}
.cartao .r{color:#666;font-size:.85rem}.cartao .v{color:#191919;font-size:1.75rem;font-weight:600;line-height:1.3}
.cartao .d{color:#666;font-size:.82rem}
.texto{background:#fff;border:1px solid #e3e5e8;border-left:4px solid #12355b;border-radius:6px;
padding:14px 18px;margin:12px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:8px 32px}
.texto h4{font-size:1rem;margin:0;padding:0 0 4px;color:#191919}.texto p{font-size:.92rem;line-height:1.5;margin:0;color:#333}
.texto small{grid-column:1/-1;color:#666}
div[data-testid="stPlotlyChart"]{background:#fff;border:1px solid #e3e5e8;border-radius:6px;padding:6px}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def carregar():
    df = pd.read_parquet(ARQUIVO)
    return df, IndiceOrdenado(df["bairro"])


df, indice_bairro = carregar()


# ------------------------------------------------------------ formatação
def br(x, casas=0):
    if pd.isna(x):
        return "–"
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def reais(x):
    if pd.isna(x):
        return "–"
    for limite, sufixo in ((1e9, " bi"), (1e6, " mi")):
        if abs(x) >= limite:
            return f"R$ {br(x / limite, 1)}{sufixo}"
    return f"R$ {br(x)}"


# a prefeitura grava os bairros sem acento; aqui eles voltam só na exibição
ACENTOS = {p.upper().translate(str.maketrans("ÁÂÃÀÉÊÍÓÔÕÚÇ", "AAAAEEIOOOUC")): p for p in """
Tatuapé Saúde Butantã São Conceição Olímpia Itaim América Higienópolis César Sônia Belém Brás Ré
Clementino Jaçanã Aclimação Consolação Indianópolis Ó Água Chácara Antônio Antônia Limão Brasilândia
Paraíso Paraisópolis República Sumaré Pompéia Guaianases Jaguaré Jaraguá Grajaú Cangaíba Carrão
Líder Mercês Nações Príncipes Glória Efigênia Cecília Tremembé Sacomã Itaguaçu Marajoara Petrópolis
Penha Califórnia Mirandópolis Eliseos Elísios Constança Nhocuné Jacuí Curuçá Esperança Galvão
Informado Não Vitória Taboão Patrícia Ipê Ipês Prudência Alcântara Anália Boaçava Cupecê Canindé
Capão Tietê Têxtil Japão Independência Félix Estéfano José João Climaco Luís Bárbara Industrial Leopoldina
Araribá Maringá Marabá Sabará Acácias Camélias Três Peri Lauzane Inglesa Piqueri Remédios Encontro
Império Uberabinha Joaniza Diva União Hamburguesa Ipojuca Anastácio Moinho Paranaguá Brasília""".split()}


def bonito(nome):
    nome = " ".join(ACENTOS.get(p, p.title()) for p in nome.split())
    for p in (" Do ", " Da ", " De ", " Dos ", " Das "):
        nome = nome.replace(p, p.lower())
    return re.sub(r"\b(Ii|Iv|Vii|Iii)\b", lambda m: m[0].upper(), nome)


def cartao(coluna, rotulo, valor, detalhe=""):
    coluna.markdown(f'<div class="cartao"><div class="r">{rotulo}</div><div class="v">{valor}</div>'
                    f'<div class="d">{detalhe}</div></div>', unsafe_allow_html=True)


@st.cache_data
def textos():
    """Sempre sobre a cidade toda, por isso é calculado uma vez só."""
    nomes_meses = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
                   "Setembro", "Outubro", "Novembro", "Dezembro"]
    return {nome: f(df, br, reais, nomes_meses) for nome, f in (
        (2019, texto_2019), (2026, texto_2026), ("comp", texto_comparativo))}


def explicar(pagina):
    momento, fatos = textos()[pagina]
    html = (f'<div class="texto"><div><h4>O momento</h4><p>{momento}</p></div>'
            f'<div><h4>O que aconteceu</h4><p>{fatos}</p></div>'
            '<small>Texto sobre a cidade toda. Os filtros mudam os cartões e os gráficos, não este texto.</small></div>')
    st.markdown(html.replace("$", "&#36;"), unsafe_allow_html=True)  # $ solto vira fórmula no Streamlit


# --------------------------------------------------------------- gráficos
def moldura(fig, titulo, altura, horizontal=False, legenda=False):
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=TINTA), x=0.01, y=0.97, yanchor="top"),
        height=altura, margin=dict(l=8, r=24, t=72 if legenda else 48, b=8), separators=",.",
        plot_bgcolor="#fff", paper_bgcolor="#fff", bargap=0.35, bargroupgap=0.06,
        font=dict(family="Segoe UI, system-ui, sans-serif", size=12, color=TINTA2),
        showlegend=legenda, legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom"),
        barcornerradius=4, hoverlabel=dict(bgcolor="#fff", font_color=TINTA))
    fig.update_xaxes(showgrid=horizontal, gridcolor=GRADE, zeroline=False, automargin=True)
    fig.update_yaxes(showgrid=not horizontal, gridcolor=GRADE, zeroline=False, automargin=True)
    if horizontal:
        fig.update_xaxes(showticklabels=False, showgrid=False)
        fig.update_yaxes(autorange="reversed", tickfont_color=TINTA)
    return fig


def colunas_mes(series, titulo, formato, altura=290):
    """series = {ano: Series indexada por mês}"""
    fig = go.Figure()
    for ano, s in series.items():
        fig.add_bar(x=[MESES[m - 1] for m in s.index], y=s.values, name=str(ano),
                    marker_color=COR[ano], customdata=[formato(v) for v in s.values],
                    hovertemplate="%{x} de " + str(ano) + ": %{customdata}<extra></extra>")
    fig.update_yaxes(tickformat=",~r")
    fig.update_xaxes(categoryorder="array", categoryarray=MESES)
    return moldura(fig, titulo, altura, legenda=len(series) > 1)


def barras(series, titulo, formato, altura=430):
    """series = {ano: Series indexada por nome}. Rótulo de valor na ponta."""
    fig = go.Figure()
    for ano, s in series.items():
        texto = [formato(v) for v in s.values]
        fig.add_bar(y=list(s.index), x=s.values, orientation="h", name=str(ano),
                    marker_color=COR[ano], text=texto, textposition="outside",
                    textfont_color=TINTA, cliponaxis=False,
                    hovertemplate="%{y}, " + str(ano) + ": %{text}<extra></extra>")
    maior = max((s.max() for s in series.values() if len(s)), default=1)
    fig.update_xaxes(range=[0, maior * 1.3])
    linhas = max((len(s) for s in series.values()), default=1)
    altura = min(altura, 90 + 45 * linhas * len(series))  # poucas barras não ficam gigantes
    return moldura(fig, titulo, altura, horizontal=True, legenda=len(series) > 1)


def mostrar(coluna, fig, chave):
    coluna.plotly_chart(fig, key=chave, width="stretch", config={"displayModeBar": False})


# ---------------------------------------------------------------- filtros
def filtrar(anos, chave):
    base = df["ano"].isin(anos)
    ultimo = min(df.loc[df["ano"] == a, "mes"].max() for a in anos)
    c1, c2, c3 = st.columns(3)
    meses = c1.multiselect("Mês", range(1, ultimo + 1), format_func=lambda m: MESES[m - 1],
                           placeholder="Todos", key=f"mes_{chave}")
    bairros = c2.multiselect("Bairro", sorted(df.loc[base, "bairro"].unique()), format_func=bonito,
                             placeholder="Todos", key=f"bairro_{chave}")
    tipos = c3.multiselect("Tipo de imóvel", sorted(df["tipo_imovel"].unique()),
                           placeholder="Todos", key=f"tipo_{chave}")
    if bairros:  # busca binária em vez de varrer a tabela inteira
        parte = df.iloc[np.sort(np.concatenate([indice_bairro.igual(b) for b in bairros]))]
    else:
        parte = df
    parte = parte[parte["ano"].isin(anos) & parte["mes"].le(ultimo)]
    if meses:
        parte = parte[parte["mes"].isin(meses)]
    if tipos:
        parte = parte[parte["tipo_imovel"].isin(tipos)]
    return parte


def m2_por_bairro(d):
    g = d[d["bairro"] != "NAO INFORMADO"].groupby("bairro")["preco_m2"].agg(["count", "median"])
    return g[g["count"] >= MIN_VENDAS]["median"]


def nomes(s):
    return s.rename(index=bonito)


# ---------------------------------------------------------------- páginas
def pagina_ano(ano):
    d = filtrar([ano], str(ano))
    if d.empty:
        st.info("Nenhuma transação com esses filtros.")
        return
    c = st.columns(4)
    cartao(c[0], "Transações", br(len(d)), "guias de ITBI pagas")
    cartao(c[1], "Valor movimentado", reais(d["valor_transacao"].sum()), "soma dos valores declarados")
    cartao(c[2], "Valor mediano", reais(d["valor_transacao"].median()), "por transação")
    cartao(c[3], "Preço mediano do m²", reais(d["preco_m2"].median()),
           f"{br(d['preco_m2'].count())} vendas de apartamentos e casas")
    explicar(ano)
    por_mes = d.groupby("mes")["valor_transacao"].agg(["size", "sum"])
    a, b = st.columns(2)
    mostrar(a, colunas_mes({ano: por_mes["size"]}, "Transações por mês", br), f"n{ano}")
    fig = colunas_mes({ano: por_mes["sum"] / 1e9}, "Valor movimentado por mês (R$ bilhões)",
                      lambda v: reais(v * 1e9))
    mostrar(b, fig, f"v{ano}")
    a, b, e = st.columns([1, 1, 0.9])
    com_nome = d[d["bairro"] != "NAO INFORMADO"]
    mostrar(a, barras({ano: nomes(com_nome["bairro"].value_counts().head(12))},
                      "Bairros com mais transações", br), f"b{ano}")
    m2 = m2_por_bairro(d).sort_values(ascending=False).head(12)
    if len(m2):
        mostrar(b, barras({ano: nomes(m2)}, "Preço mediano do m² por bairro (12 maiores)", reais), f"m{ano}")
    else:
        b.info(f"Preço do m² precisa de {MIN_VENDAS} vendas de apartamentos ou casas no bairro.")
    mostrar(e, barras({ano: d["tipo_imovel"].value_counts()}, "Transações por tipo de imóvel", br), f"t{ano}")
    with st.expander("Ver os números em tabela"):
        t = d.groupby("bairro").agg(transacoes=("mes", "size"), valor=("valor_transacao", "sum"),
                                    m2=("preco_m2", "median"), vendas_m2=("preco_m2", "count")).reset_index()
        st.dataframe(t.assign(bairro=t["bairro"].map(bonito)).sort_values("transacoes", ascending=False),
                     hide_index=True, width="stretch")


def pagina_comparativo():
    d = filtrar([2019, 2026], "comp")
    p = {a: d[d["ano"] == a] for a in (2019, 2026)}
    if any(x.empty for x in p.values()):
        st.info("Falta transação em um dos anos com esses filtros.")
        return
    c = st.columns(4)

    def comparar(coluna, rotulo, conta, formato):
        antes, depois = conta(p[2019]), conta(p[2026])
        var = (depois / antes - 1) * 100
        seta = "▲" if var >= 0 else "▼"
        detalhe = f"em 2026, contra {formato(antes)} em 2019<br>{seta} {br(abs(var), 1)}%"
        cartao(coluna, rotulo, formato(depois), detalhe if pd.notna(var) else "sem dados suficientes")

    comparar(c[0], "Transações", len, br)
    comparar(c[1], "Valor movimentado", lambda x: x["valor_transacao"].sum(), reais)
    comparar(c[2], "Valor mediano", lambda x: x["valor_transacao"].median(), reais)
    comparar(c[3], "Preço mediano do m²", lambda x: x["preco_m2"].median(), reais)
    explicar("comp")
    a, b = st.columns(2)
    mostrar(a, colunas_mes({k: x.groupby("mes").size() for k, x in p.items()},
                           "Transações por mês", br, 310), "cn")
    mostrar(b, colunas_mes({k: x.groupby("mes")["valor_transacao"].sum() / 1e9 for k, x in p.items()},
                           "Valor movimentado por mês (R$ bilhões)", lambda v: reais(v * 1e9), 310), "cv")
    m2 = pd.DataFrame({k: m2_por_bairro(x) for k, x in p.items()}).dropna()
    vendas = d["bairro"].value_counts()
    a, b = st.columns(2)
    if len(m2):
        maiores = m2.loc[vendas.reindex(m2.index).sort_values(ascending=False).index[:10]]
        maiores = maiores.sort_values(2026, ascending=False)
        mostrar(a, barras({k: nomes(maiores[k]) for k in p},
                          "Preço mediano do m² nos 10 bairros com mais transações", reais, 470), "cm")
    else:
        a.info("Poucas vendas para comparar o m² por bairro.")
    tipos = d["tipo_imovel"].value_counts().index
    mostrar(b, barras({k: x["tipo_imovel"].value_counts().reindex(tipos, fill_value=0) for k, x in p.items()},
                      "Transações por tipo de imóvel", br, 470), "ct")
    sem = {k: int(x["tipo_imovel"].ne("Imóvel na planta").sum()) for k, x in p.items()}
    if all(sem.values()) and sum(map(len, p.values())) != sum(sem.values()):
        st.info(f"Sem contar os imóveis na planta, as transações foram de {br(sem[2019])} em 2019 para "
                f"{br(sem[2026])} em 2026 ({'+' if sem[2026] >= sem[2019] else '-'}"
                f"{br(abs(sem[2026] / sem[2019] - 1) * 100, 1)}%).")
    with st.expander("Ver a variação do m² de todos os bairros"):
        t = m2.assign(variacao=(m2[2026] / m2[2019] - 1) * 100).round(1).sort_values("variacao", ascending=False)
        t.columns = ["2019 (R$/m²)", "2026 (R$/m²)", "Variação (%)"]
        st.dataframe(nomes(t), width="stretch")


st.markdown('<div class="faixa"><b>Transações imobiliárias em São Paulo</b>'
            '<span>Guias de ITBI pagas, dados da Prefeitura de São Paulo</span></div>', unsafe_allow_html=True)
pagina = st.segmented_control("Página", ["2019", "2026", "Comparativo"], default="2019",
                              label_visibility="collapsed", key="pagina") or "2019"
if pagina == "Comparativo":
    pagina_comparativo()
    st.caption("Janeiro a outubro nos dois anos, porque 2026 ainda não tem novembro e dezembro. "
               "Cartões e gráficos sem desconto da inflação.")
else:
    pagina_ano(int(pagina))
    if pagina == "2026":
        st.caption("Dados de janeiro a outubro de 2026.")
st.caption(f"Preço do m²: só compra e venda de 100% de apartamentos e casas prontos, em bairros com pelo menos "
           f"{MIN_VENDAS} vendas. “Imóvel na planta” é uma estimativa: guia que usa o cadastro do terreno "
           "e transmite uma fração pequena dele.")
