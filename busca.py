"""Busca binária na tabela tratada.

O ETL grava as linhas em ordem alfabética de bairro e, dentro dele, de logradouro.
Em dados ordenados não é preciso olhar linha por linha: a busca binária abre a
tabela no meio, descarta a metade errada e repete. Em 300 mil linhas, acha o
bairro com cerca de 19 comparações.

np.searchsorted é a busca binária do NumPy. Chamada duas vezes, ela dá a primeira
posição do trecho e a posição logo depois da última.
"""
import numpy as np


class IndiceOrdenado:
    """Encontra trechos em uma coluna de texto, com ou sem a tabela já ordenada."""

    def __init__(self, coluna):
        valores = coluna.astype(str).to_numpy(dtype=str)
        self.ordem = np.argsort(valores, kind="stable")
        self.valores = valores[self.ordem]

    def igual(self, texto):
        """Posições das linhas em que a coluna é exatamente igual ao texto."""
        inicio = np.searchsorted(self.valores, texto, side="left")
        fim = np.searchsorted(self.valores, texto, side="right")
        return self.ordem[inicio:fim]

    def comeca_com(self, texto):
        """Posições das linhas em que a coluna começa com o texto."""
        inicio = np.searchsorted(self.valores, texto, side="left")
        fim = np.searchsorted(self.valores, texto + "\uffff", side="left")
        return self.ordem[inicio:fim]


if __name__ == "__main__":  # compara a busca binária com a varredura completa
    from pathlib import Path
    from timeit import timeit

    import pandas as pd

    df = pd.read_parquet(Path(__file__).parent / "dados_tratados" / "itbi_dashboard.parquet")
    indice = IndiceOrdenado(df["bairro"])
    bairro = "MOEMA"
    varredura = np.flatnonzero((df["bairro"] == bairro).to_numpy())
    assert np.array_equal(np.sort(indice.igual(bairro)), varredura)
    assert np.array_equal(np.sort(indice.comeca_com("VILA M")),
                          np.flatnonzero(df["bairro"].str.startswith("VILA M").to_numpy()))
    t1 = timeit(lambda: (df["bairro"] == bairro).to_numpy().nonzero(), number=100) * 10
    t2 = timeit(lambda: indice.igual(bairro), number=100) * 10
    print(f"{len(varredura)} linhas de {bairro} | varredura: {t1:.3f} ms | binária: {t2:.3f} ms")
