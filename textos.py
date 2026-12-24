"""Textos de contexto de cada página. Os números vêm dos dados, não são digitados.

Fatos externos e o que é só causa provável estão separados de propósito.
"""
# IPCA médio de jan-out de 2026 dividido pelo de jan-out de 2019 (IBGE).
# 2019: número-índice da tabela 1737. 2026: índice de dez/2024 (7100,50) levado
# até outubro de 2026 com as variações publicadas pelo IBGE.
IPCA_2019_2026 = 1.4626
PLANTA = "Imóvel na planta"


def link(texto, url):
    return f'<a href="{url}" target="_blank">{texto}</a>'


SELIC_2019 = link("Bem Paraná", "https://www.bemparana.com.br/noticia/copom-reduz-juros-basicos-para-45-ao-ano-o-menor-nivel-da-historia")
SECOVI_2019 = link("Valor/Secovi-SP", "https://www.irib.org.br/clipping-undefined-valor-economico-vendas-e-lancamentos-de-imoveis-batem-recorde-em-sao-paulo/")
SELIC_2026 = link("Agência Brasil", "https://agenciabrasil.ebc.com.br/economia/noticia/2026-12/copom-mantem-juros-basicos-em-1375-ao-ano-por-segunda-vez-seguida")
SECOVI_2026 = link("Diário do Grande ABC/Secovi-SP", "https://www.dgabc.com.br/Noticia/4373631/secovi-sp-mercado-imobiliario-tem-queda-nos-lancamentos-e-nas-vendas-em-outubro")
IPCA = link("IBGE", "https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/48568-ipca-fica-em-0-14-em-outubro")
SELIC_2020 = link("Agência Brasil", "https://agenciabrasil.ebc.com.br/economia/noticia/2020-08/copom-reduz-juros-basicos-da-economia-para-2-ao-ano")
ITBI_ANUAL = link("Prefeitura", "https://prefeitura.sp.gov.br/documents/d/licenciamento/2_receitas_5_itbi_2016_2024")


def texto_2019(df, br, reais, meses):
    d = df[df["ano"] == 2019]
    n = d.groupby("mes").size()
    fev = d[d["mes"] == 2].nlargest(2, "valor_transacao")["valor_transacao"].sum()
    momento = (
        "2019 foi o último ano antes da pandemia. A taxa Selic ficou em 6,5% até julho e caiu em quatro "
        f"cortes seguidos até 4,5% em dezembro, o menor nível da história até então ({SELIC_2019}). "
        "As vendas de imóveis novos na capital bateram recorde: 44.134 unidades nos 12 meses até "
        f"novembro, alta de 48,6% ({SECOVI_2019}).")
    fatos = (
        f"O ano começou devagar, com {br(n[1])} transações em janeiro, e terminou no pico: {br(n.max())} em "
        f"{meses[n.idxmax() - 1].lower()}. O valor alto de fevereiro vem de duas vendas na Avenida Paulista, que "
        f"somaram {reais(fev)}. O m² quase não se mexeu, de {reais(d[d['mes'] == 1]['preco_m2'].median())} em janeiro para "
        f"{reais(d[d['mes'] == 12]['preco_m2'].median())} em dezembro. A queda dos juros provavelmente ajudou o "
        "movimento do segundo semestre, mas estes dados sozinhos não provam a causa.")
    return momento, fatos


def texto_2026(df, br, reais, meses):
    d = df[df["ano"] == 2026]
    planta = d[d["tipo_imovel"] == PLANTA]
    n = d.groupby("mes").size()
    mcmv = planta["tipo_financiamento"].fillna("").str.startswith("2.").mean() * 100
    mai = d[d["mes"] == 5].nlargest(2, "valor_transacao")["valor_transacao"].sum()
    momento = (
        "2026 foi um ano de juros altos. A Selic ficou em 15% até março, caiu em cinco cortes entre abril "
        f"e setembro e parou em 13,75% ({SELIC_2026}). Mesmo assim, as vendas de imóveis novos cresceram "
        "6% nos 12 meses até outubro, puxadas pelo Minha Casa, Minha Vida: 85,1 mil das 118,1 mil "
        f"unidades. No médio e alto padrão, as vendas caíram 24% ({SECOVI_2026}).")
    fatos = (
        f"Os imóveis na planta foram {br(len(planta) / len(d) * 100)}% das transações, e {br(mcmv)}% deles "
        f"usaram o Minha Casa, Minha Vida. O pico foi em {meses[n.idxmax() - 1].lower()}, com {br(n.max())} transações. "
        f"O valor recorde de maio inclui duas vendas que somaram {reais(mai)}. O crédito subsidiado é a "
        "explicação mais provável para o mercado crescer com juros tão altos. O ano vai só até outubro nestes dados.")
    return momento, fatos


def texto_comparativo(df, br, reais, meses):
    d = df[df["mes"] <= 10]
    a, b = d[d["ano"] == 2019], d[d["ano"] == 2026]
    fora = [x[x["tipo_imovel"] != PLANTA] for x in (a, b)]
    m2 = b["preco_m2"].median() / a["preco_m2"].median()
    real = (m2 / IPCA_2019_2026 - 1) * 100
    valor_real = (b["valor_transacao"].sum() / a["valor_transacao"].sum() / IPCA_2019_2026 - 1) * 100
    momento = (
        "Entre os dois anos veio a pandemia. A Selic caiu até 2% em agosto de 2020 "
        f"({SELIC_2020}), o crédito cresceu e o ITBI arrecadado saltou de R$ 2,6 bi em 2020 para R$ 3,6 bi em 2021 "
        f"({ITBI_ANUAL}). Depois os juros subiram, e 2026 começou com a Selic em 15%, contra 6,5% no "
        "começo de 2019.")
    fatos = (
        f"As transações foram de {br(len(a))} para {br(len(b))}, mais que o dobro. Boa parte vem dos imóveis na "
        f"planta: sem eles, a alta é de {br((len(fora[1]) / len(fora[0]) - 1) * 100)}%. O m² subiu "
        f"{br((m2 - 1) * 100)}%, mas a inflação do período foi de {br((IPCA_2019_2026 - 1) * 100)}% "
        f"({IPCA}). Ou seja, <b>descontada a inflação, o m² {'caiu' if real < 0 else 'subiu'} cerca de "
        f"{br(abs(real))}%</b>. O valor movimentado subiu {br(valor_real)}% acima da inflação.")
    return momento, fatos
