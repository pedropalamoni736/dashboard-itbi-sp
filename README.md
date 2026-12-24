
# ITBI em São Paulo: ETL e dashboard (2019 e 2026)

Trata cerca de 300 mil guias de ITBI pagas na cidade de São Paulo e mostra o resultado em um dashboard interativo. Tudo em Python (pandas e Streamlit).

**[Acesse o dashboard](https://itbi-sp-pedro.streamlit.app/)**

![Comparativo 2019 x 2026](imagens/dashboard_comparativo.png)

## Por que não usei banco de dados
Os dados tratados do dashboard ocupam cerca de 5 MB, então o app lê direto um arquivo Parquet. Para esse volume, um banco de dados não era necessário.

## Principais resultados

Janeiro a outubro de 2026 contra o mesmo período de 2019:

| Indicador | 2019 | 2026 | Variação |
|---|---|---|---|
| Transações | 82.296 | 192.832 | +134% |
| Valor movimentado | R$ 49,6 bi | R$ 127,1 bi | +156% |
| Preço mediano do m² | R$ 3.530 | R$ 4.947 | +40% |

- Sem os imóveis na planta (uma estimativa), as transações subiram 45%.
- A inflação do período foi de 46%, então o m² caiu cerca de 4% em termos reais.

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
