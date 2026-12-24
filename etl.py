"""ETL das guias de ITBI pagas na cidade de São Paulo (2019 e 2026).

Extract   -> lê todas as abas de meses dos dois arquivos Excel da prefeitura
Transform -> corrige colunas, linhas deslocadas, tipos, duplicadas e bairros
Load      -> grava CSV, SQLite e o Parquet usado pelo dashboard

Como rodar:  python etl.py
Os arquivos Excel devem estar na pasta "dados_brutos".
"""
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

PASTA = Path(__file__).parent
ENTRADA = PASTA / "dados_brutos"
SAIDA = PASTA / "dados_tratados"

MESES = {m: i for i, m in enumerate(
    "JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ".split(), start=1)}

# As 28 colunas têm sempre a mesma ordem, então os nomes são dados pela posição.
# Isso resolve o "pardão" de FEV-2026 e as duas colunas "ACC (IPTU)" de 2019
# (a primeira delas é, na verdade, a descrição do padrão).
COLUNAS = [
    "sql_cadastro", "logradouro", "numero", "complemento", "bairro_original",
    "referencia", "cep", "natureza", "valor_transacao", "data_transacao",
    "valor_venal", "proporcao_transmitida", "valor_venal_proporcional",
    "base_calculo", "tipo_financiamento", "valor_financiado", "cartorio",
    "matricula", "situacao_sql", "area_terreno", "testada", "fracao_ideal",
    "area_construida", "uso_codigo", "uso_descricao", "padrao_codigo",
    "padrao_descricao", "ano_construcao",
]
TEXTO = ["logradouro", "numero", "complemento", "bairro_original", "referencia",
         "natureza", "tipo_financiamento", "cartorio", "situacao_sql",
         "uso_descricao", "padrao_descricao"]
NUMERICAS = ["valor_transacao", "valor_venal", "proporcao_transmitida",
             "valor_venal_proporcional", "base_calculo", "valor_financiado",
             "area_terreno", "testada", "fracao_ideal", "area_construida"]
INTEIRAS = ["uso_codigo", "padrao_codigo", "ano_construcao", "matricula"]


# ---------------------------------------------------------------- EXTRACT
def extract(pasta=ENTRADA):
    """Junta as abas de meses (ex.: JAN-2026) de todos os Excel da pasta."""
    partes = []
    for arquivo in sorted(Path(pasta).glob("*.xlsx")):
        if arquivo.name.startswith("~$"):
            continue
        print("Lendo", arquivo.name)
        # calamine lê Excel bem mais rápido que o openpyxl
        abas = pd.read_excel(arquivo, sheet_name=None, engine="calamine")
        for nome, aba in abas.items():
            achou = re.fullmatch(r"([A-Z]{3})-(\d{4})", nome.strip().upper())
            if not achou or achou[1] not in MESES:
                continue  # LEGENDA, EXPLICAÇÕES e tabelas de apoio
            aba = aba.copy()
            extras = [f"extra_{i}" for i in range(aba.shape[1] - len(COLUNAS))]
            aba.columns = COLUNAS + extras
            aba["ano"], aba["mes"] = int(achou[2]), MESES[achou[1]]
            partes.append(aba.astype(object))
    if not partes:
        raise FileNotFoundError(f"Nenhum Excel de ITBI encontrado em {pasta}")
    return pd.concat(partes, ignore_index=True)


# -------------------------------------------------------------- TRANSFORM
def corrigir_deslocadas(df):
    """Conserta as linhas em que o complemento foi partido em duas células.

    Tudo o que vinha depois andou uma coluna para a direita. Além disso, nessas
    linhas a natureza, o valor e a matrícula trazem dados de outros campos.
    O valor é recuperado pela regra da própria prefeitura: a base de cálculo é o
    maior entre o valor da transação e o valor venal proporcional.
    """
    ruim = df["natureza"].notna() & ~df["natureza"].map(lambda v: isinstance(v, str))
    df["linha_corrigida"] = ruim
    for i in df.index[ruim]:
        v = df.loc[i, COLUNAS].tolist()
        partes = [str(x).strip() for x in v[3:5] if pd.notna(x)]
        novo = dict(zip(COLUNAS, v[:3] + [" ".join(partes)] + v[5:] + [None]))
        base, venal = novo["base_calculo"], novo["valor_venal_proporcional"]
        novo["valor_transacao"] = base if base > venal else None
        novo["natureza"] = "1.Compra e venda"  # o documento é um contrato de venda
        novo["matricula"] = None
        novo["data_transacao"] = pd.Timestamp("1899-12-30") + pd.Timedelta(
            days=float(novo["data_transacao"]))
        # o ano de construção caiu na coluna sem nome
        novo["ano_construcao"] = df.at[i, "extra_0"] if "extra_0" in df else None
        for coluna, valor in novo.items():
            df.at[i, coluna] = valor
    return df.drop(columns=[c for c in df if c.startswith("extra_")])


def sem_acento(texto):
    texto = unicodedata.normalize("NFKD", str(texto).upper())
    return texto.encode("ascii", "ignore").decode()


ABREVIACOES = {
    "VL": "VILA", "VLA": "VILA", "V": "VILA", "JD": "JARDIM", "JDM": "JARDIM",
    "JAR": "JARDIM", "J": "JARDIM", "PQ": "PARQUE", "PRQ": "PARQUE",
    "PARQ": "PARQUE", "PQE": "PARQUE", "STO": "SANTO", "STA": "SANTA",
    "S": "SAO", "CID": "CIDADE", "CD": "CIDADE", "CH": "CHACARA",
    "CHAC": "CHACARA", "CONJ": "CONJUNTO", "HAB": "HABITACIONAL",
    "N": "NOVA", "FREG": "FREGUESIA", "BRAS": "BRAS",
}
# grafias diferentes do mesmo bairro
SINONIMOS = {
    "BUTANTAN": "BUTANTA", "BRAZ": "BRAS", "C CESAR": "CERQUEIRA CESAR",
    "CERQ CESAR": "CERQUEIRA CESAR", "CERQUEIRA CEZAR": "CERQUEIRA CESAR",
    "CAMPOS ELISEOS": "CAMPOS ELISIOS", "GUAIANAZES": "GUAIANASES",
    "PARQUE GUAIANAZES": "PARQUE GUAIANASES", "LIMAO": "BAIRRO DO LIMAO",
    "ERM MATARAZZO": "ERMELINO MATARAZZO", "SAO MATHEUS": "SAO MATEUS",
    "SAO M PAULISTA": "SAO MIGUEL PAULISTA", "SAO MIGUEL": "SAO MIGUEL PAULISTA",
    "SAO MIGUEL PTA": "SAO MIGUEL PAULISTA", "SANTA IFIGENIA": "SANTA EFIGENIA",
    "SANTA TEREZINHA": "SANTA TERESINHA", "PENHA DE FRANCA": "PENHA",
    "ALTO DOS PINHEIROS": "ALTO DE PINHEIROS", "NOVA SRA DO O": "FREGUESIA DO O",
    "NOSSA SENHORA DO O": "FREGUESIA DO O", "P BOTURUSSU": "PARQUE BOTURUSSU",
    "CHACARA SANTO ANTONI": "CHACARA SANTO ANTONIO", "TA MARIA": "VILA MARIA",
    "CHACARA INGLEZA": "CHACARA INGLESA", "LIDER": "CIDADE LIDER",
    "JARDIM SAUDE": "JARDIM DA SAUDE", "JARDIM PERY": "JARDIM PERI",
    "JARDIM ESTHER": "JARDIM ESTER", "JARDIM ESTHER YOLANDA": "JARDIM ESTER YOLANDA",
    "JARDIM MONT KEMEL": "JARDIM MONTE KEMEL", "JARDIM SAO LUIS": "JARDIM SAO LUIZ",
    "VILA ANGLO BRASILEIR": "VILA ANGLO BRASILEIRA", "VILA CARMOSINA": "VILA CARMOZINA",
    "VILA CONSTANCIA": "VILA CONSTANCA", "VILA D PEDRO II": "VILA DOM PEDRO II",
    "VILA INDEP": "VILA INDEPENDENCIA", "VILA IZOLINA MAZZEI": "VILA ISOLINA MAZZEI",
    "VILA PALMEIRA": "VILA PALMEIRAS",
}
NAO_E_BAIRRO = re.compile(
    r"\d|\b(BLOCO|BL|TORRE|TR|T|ED|EDIF|EDIFICIO|COND|CONDOMINIO|RES|RESID|"
    r"RESIDENCIAL|VAGA|VAGAS|VG|VGS|MAT|MATR|MATRIC|MATRICULA|AP|APT|APTO|CASA|"
    r"LOTE|LT|QD|QUADRA|BOX|DEP|DEPOSITO|GARAGEM|SUBSOLO|SS|ANDAR|SALA|CJ|"
    r"CONJUNTO|RUA|R|AV|ANTIGO|ESQ|LOJA|SETOR|ALA|UNIDADE|SUBCONDOMINIO|"
    r"PAVIMENTO|TERREO|SAO PAULO CAPITAL|DE FARIA|DUPLEX|TIPO|E DP|REMANESCENTE|DESCOBERTA)\b")


def limpar_bairro(texto):
    """'VL. ANDRADE' -> 'VILA ANDRADE'. Devolve None se não parecer bairro."""
    if pd.isna(texto):
        return None
    texto = re.sub(r"[^A-Z0-9 ]", " ", sem_acento(texto))
    palavras = [ABREVIACOES.get(p, p) for p in texto.split()]
    nome = " ".join(palavras)
    if len(nome) < 4 or NAO_E_BAIRRO.search(nome) or nome in {"SAO PAULO", "CAPITAL"}:
        return None
    return SINONIMOS.get(nome, nome)


def padronizar_bairros(df, minimo_quadras=8):
    """O campo bairro é digitado à mão e vem vazio em mais de um terço das linhas.

    Todo imóvel da mesma quadra fiscal fica no mesmo lugar. Então cada quadra
    recebe o nome de bairro mais usado nela, somando os dois anos. Sem nome na
    quadra, usa-se o do setor fiscal.
    """
    textos = df["bairro_original"].astype(object)
    limpo = textos.map({t: limpar_bairro(t) for t in textos.dropna().unique()})
    sql = df["sql_cadastro"]
    setor, quadra = sql.str[:3], sql.str[:6]
    base = pd.DataFrame({"nome": limpo, "setor": setor, "quadra": quadra}).dropna()
    # nome que só aparece em poucas quadras costuma ser prédio ou erro de digitação
    por_nome = base.groupby("nome")["quadra"].nunique()
    base = base[base["nome"].isin(por_nome.index[por_nome >= minimo_quadras])]

    def mais_usado(chave):
        c = base.groupby([chave, "nome"]).size().reset_index(name="n")
        c = c.sort_values([chave, "n", "nome"], ascending=[True, False, True])
        return c.drop_duplicates(chave).set_index(chave)["nome"]

    pela_quadra, pelo_setor = quadra.map(mais_usado("quadra")), setor.map(mais_usado("setor"))
    df["bairro"] = pela_quadra.fillna(pelo_setor).fillna("NAO INFORMADO")
    df["bairro_origem"] = np.select(
        [pela_quadra.notna(), pelo_setor.notna()], ["quadra", "setor"], "sem informação")
    return df


CONDOMINIO = {20, 23, 24, 25, 26, 30, 41, 63, 83}
TIPOS = {
    "Terreno": {0}, "Casa": {10, 12, 13, 14}, "Apartamento": {20, 25},
    "Garagem": {23, 24, 62, 63}, "Comercial": {30, 31, 32, 40, 41, 42, 43},
    "Galpão e indústria": {26, 50, 51, 60, 61, 64},
}


def classificar_tipo(df):
    """Agrupa os 36 códigos de uso do IPTU em poucos tipos de imóvel.

    Imóvel comprado na planta ainda não tem cadastro próprio: a guia usa o
    cadastro do terreno (ou do prédio antigo) e transmite uma fração pequena dele.
    Sem essa separação, milhares de apartamentos virariam "terreno" ou "indústria".
    """
    uso = df["uso_codigo"]
    tipo = pd.Series("Outros", index=df.index)
    for nome, codigos in TIPOS.items():
        tipo[uso.isin(codigos)] = nome
    texto = df["complemento"].fillna("").str.upper()
    unidade = texto.str.contains(
        r"\b(?:AP|APT|APTO|APART|APARTAMENTO|UN|UNID|UNIDADE|STUDIO|STU|ST|TORRE|"
        r"TR|BL|BLOCO|CJ|SALA|FINAL)\b|APT?O?\d|\bT\d", regex=True)
    lote = texto.str.contains(r"\b(?:LOTE|LOTES|LT|LTS)\b", regex=True)
    venda = df["natureza"].str.startswith("1.").fillna(False)
    # preço muito acima do valor daquela fração do terreno: o que se vendeu foi a unidade
    preco_de_unidade = venda & (
        df["valor_transacao"] > 5 * df["valor_venal_proporcional"])
    planta = (~uso.isin(CONDOMINIO).fillna(False).astype(bool)
              & df["proporcao_transmitida"].lt(10)
              & (unidade | preco_de_unidade) & ~lote)
    tipo[planta.fillna(False)] = "Imóvel na planta"
    df["tipo_imovel"] = tipo
    return df


VALOR_MINIMO = 1_000        # abaixo disso o preço é só simbólico (venda por R$ 1 etc.)
FRACAO_DO_VENAL = 0.10      # menos de 10% do valor de referência da prefeitura


def separar_excluidas(df):
    """Tira o que foge do comum e guarda o motivo de cada exclusão."""
    valor, venal = df["valor_transacao"], df["valor_venal_proporcional"]
    m2 = valor / df["area_construida"].where(df["area_construida"] >= 20)
    erro_de_digitacao = (m2.gt(100_000) & valor.gt(20 * venal) & venal.gt(0)
                         & df["proporcao_transmitida"].ge(10)
                         & df["tipo_imovel"].ne("Imóvel na planta"))
    colunas_da_guia = COLUNAS + ["ano", "mes"]
    motivos = [  # a primeira regra que bater define o motivo
        ("Linha idêntica repetida", df.duplicated(colunas_da_guia)),
        ("Valor ou data ausente", valor.isna() | df["data_transacao"].isna()),
        ("Proporção transmitida impossível", df["proporcao_transmitida"].isna()),
        ("Valor simbólico (menos de R$ 1.000)", valor < VALOR_MINIMO),
        ("Valor abaixo de 10% do valor venal", valor < FRACAO_DO_VENAL * venal),
        ("Valor alto demais para o imóvel", erro_de_digitacao),
    ]
    motivo = pd.Series(np.select([m.fillna(False).to_numpy(bool) for _, m in motivos],
                                 [n for n, _ in motivos], ""), index=df.index)
    sai = motivo.ne("")
    return df[~sai].copy(), df[sai].assign(motivo_exclusao=motivo[sai])


def calcular_preco_m2(df):
    """Preço do m² só onde a conta faz sentido; nas outras linhas fica vazio."""
    preco = df["valor_transacao"] / df["area_construida"].where(df["area_construida"] > 0)
    vale = (df["tipo_imovel"].isin(["Apartamento", "Casa"])
            & df["natureza"].str.startswith("1.")          # compra e venda
            & df["proporcao_transmitida"].eq(100)           # imóvel inteiro
            & df["data_transacao"].dt.year.ge(df["ano"] - 1)  # contrato recente
            & preco.between(500, 100_000))                  # fora: venda por R$ 1 etc.
    df["preco_m2"] = preco.where(vale.fillna(False)).round(2)
    return df


def transform(bruto):
    df = corrigir_deslocadas(bruto.copy())

    for c in TEXTO:
        s = df[c].map(lambda v: None if pd.isna(v) else re.sub(r"\s+", " ", str(v)).strip())
        df[c] = s.replace("", None).astype("string")
    for c in NUMERICAS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    for c in INTEIRAS:
        df[c] = pd.to_numeric(df[c], errors="coerce").round().astype("Int64")
    df["data_transacao"] = pd.to_datetime(df["data_transacao"], errors="coerce").astype("datetime64[s]")
    df["ano"], df["mes"] = df["ano"].astype("int16"), df["mes"].astype("int8")
    # SQL (setor 3 + quadra 3 + lote 4 + dígito) e CEP perdem o zero à esquerda no Excel
    df["sql_cadastro"] = df["sql_cadastro"].astype("int64").astype(str).str.zfill(11)
    df["cep"] = pd.to_numeric(df["cep"]).astype("Int64").astype("string").str.zfill(8)

    # valores impossíveis viram vazio, e a linha continua
    df["proporcao_transmitida"] = df["proporcao_transmitida"].where(
        df["proporcao_transmitida"].between(0, 100, inclusive="right"))
    df["ano_construcao"] = df["ano_construcao"].where(
        df["ano_construcao"].between(1800, df["ano"].astype("Int64")))

    df = padronizar_bairros(df)
    df = classificar_tipo(df)
    df, excluidas = separar_excluidas(df)
    df = calcular_preco_m2(df)

    # Ordem alfabética: é ela que permite a busca binária (ver busca.py)
    df["logradouro"] = df["logradouro"].fillna("")
    return df.sort_values(["bairro", "logradouro", "ano", "mes", "sql_cadastro"],
                          kind="stable").reset_index(drop=True), excluidas


# ------------------------------------------------------------------- LOAD
def load(df, excluidas, pasta=SAIDA):
    pasta.mkdir(exist_ok=True)
    for ano, parte in df.groupby("ano"):
        # ; e vírgula decimal: abre certo no Excel em português
        parte.to_csv(pasta / f"itbi_{ano}_tratado.csv", index=False, sep=";",
                     decimal=",", encoding="utf-8-sig")
    excluidas.to_csv(pasta / "linhas_excluidas.csv", index=False, sep=";",
                     decimal=",", encoding="utf-8-sig")
    banco = pasta / "itbi.db"
    banco.unlink(missing_ok=True)
    con = sqlite3.connect(banco)
    df.assign(data_transacao=df["data_transacao"].dt.strftime("%Y-%m-%d")).to_sql(
        "itbi", con, index=False, chunksize=20_000)
    # índice do SQLite é uma árvore ordenada: a consulta também é por busca, não por varredura
    con.execute("CREATE INDEX idx_bairro ON itbi (bairro, logradouro)")
    con.execute("CREATE INDEX idx_logradouro ON itbi (logradouro)")
    con.execute("CREATE INDEX idx_periodo ON itbi (ano, mes)")
    con.commit()
    con.close()
    colunas = ["ano", "mes", "bairro", "logradouro", "numero", "complemento",
               "natureza", "tipo_imovel", "valor_transacao", "data_transacao",
               "proporcao_transmitida", "tipo_financiamento", "valor_financiado",
               "area_construida", "area_terreno", "ano_construcao", "preco_m2"]
    df[colunas].to_parquet(pasta / "itbi_dashboard.parquet", index=False, compression="zstd")


if __name__ == "__main__":
    bruto = extract()
    print("Linhas lidas:", bruto.groupby("ano").size().to_dict())
    limpo, excluidas = transform(bruto)
    print("Linhas excluídas:")
    print(excluidas.groupby(["motivo_exclusao", "ano"]).size().unstack(fill_value=0).to_string())
    assert len(limpo) + len(excluidas) == len(bruto)  # nenhuma linha some sem motivo
    print("Linhas tratadas:", limpo.groupby("ano").size().to_dict())
    load(limpo, excluidas)
    print("Pronto. Arquivos em", SAIDA)
