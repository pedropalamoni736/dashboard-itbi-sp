# ITBI em São Paulo: ETL e dashboard (2019 e 2026)

Trata cerca de 300 mil guias de ITBI pagas na cidade de São Paulo e mostra o resultado em um dashboard interativo. Tudo em Python.

**Fluxo:** Excel da prefeitura → `etl.py` (pandas) → SQLite, CSV e Parquet → `app.py` (Streamlit)

## Rodar no seu computador

```
pip install -r requirements.txt
python -m streamlit run app.py
```

O dashboard já funciona com `dados_tratados/itbi_dashboard.parquet`. Para refazer o tratamento, baixe os Excel de 2019 e 2026 na [página da prefeitura](https://prefeitura.sp.gov.br/web/fazenda/w/acesso_a_informacao/31501), coloque na pasta `dados_brutos` e rode `python etl.py`.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `etl.py` | Extrai, trata e grava os dados |
| `busca.py` | Busca binária por bairro. Rode `python busca.py` para comparar com a varredura completa |
| `textos.py` | Textos de contexto de cada página, com fontes |
| `app.py` | Dashboard |

## Problemas encontrados nos dados

- **Nomes de colunas:** "Descrição do pardão" em fev/2026, e a descrição do padrão de 2019 com o nome "ACC (IPTU)".
- **Linhas deslocadas:** 4 linhas de 2026 tinham o complemento partido em duas células, o que empurrou o resto para a direita.
- **Bairro:** campo digitado à mão, vazio em mais de um terço das linhas. Cada quadra fiscal recebe o nome mais usado nela. Sem nome na quadra, vale o do setor.
- **Imóvel na planta:** a guia usa o cadastro do terreno antigo, então apartamentos apareciam como "terreno" ou "indústria". A separação é uma estimativa.

## Linhas excluídas

Ficam em `linhas_excluidas.csv`, com o motivo: repetidas, valor abaixo de R$ 1.000, valor abaixo de 10% do valor venal de referência, proporção impossível e valor alto demais para o imóvel.

## Limites

- 2026 vai só até outubro. O comparativo usa janeiro a outubro nos dois anos.
- O preço do m² usa só compra e venda de 100% de apartamentos e casas prontos.
- O valor é o declarado pelo contribuinte.

## Publicar de graça

1. Crie um repositório público no GitHub e envie esta pasta, incluindo o arquivo `.parquet` e a pasta `.streamlit`.
2. Entre em [share.streamlit.io](https://share.streamlit.io) com a sua conta do GitHub.
3. Escolha o repositório, indique `app.py` como arquivo principal e clique em Deploy.
