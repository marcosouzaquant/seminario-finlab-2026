"""Carregamento comum para os scripts de análise (05 a 08).

Tudo vem de dados/tratados/. Retornos simples em decimal, salvo indicação.
Pregões com retorno_valido = False ficam como NaN (regra do PLANO_FINAL, seção 0).
"""
from __future__ import annotations

import pandas as pd

import comum as C

RESULTADOS = C.RAIZ / "resultados"
TABELAS = RESULTADOS / "tabelas"
FIGURAS = RESULTADOS / "figuras"
for _p in (TABELAS, FIGURAS):
    _p.mkdir(parents=True, exist_ok=True)

# Carteiras de pesos iguais (PLANO_FINAL, N5): rebalanceadas diariamente
CARTEIRAS = {"cart_nucleo": C.ACOES_NUCLEO, **{f"cart_{g}": l for g, l in C.GRUPOS_JUROS.items()}}
NOME_CARTEIRA = {"cart_nucleo": "Núcleo", "cart_imobiliario": "Imobiliário",
                 "cart_varejo": "Varejo", "cart_utilities": "Utilities"}


def acoes() -> pd.DataFrame:
    a = pd.read_csv(C.TRATADOS / "acoes_diarias.csv", parse_dates=["data"]).sort_values(["ticker", "data"])
    a["retorno_valido"] = a["retorno_valido"].astype(str).str.lower() == "true"
    return a


def painel_retornos() -> pd.DataFrame:
    """Retornos simples diários (fechamento a fechamento): 10 ações, 6 índices e 4 carteiras."""
    a = acoes()
    a["ret"] = a.groupby("ticker")["fechamento_ajustado"].pct_change()
    a.loc[~a["retorno_valido"], "ret"] = float("nan")
    r = a.pivot(index="data", columns="ticker", values="ret")
    ind = (pd.read_csv(C.TRATADOS / "indices_diarios.csv", parse_dates=["data"])
           .pivot(index="data", columns="indice", values="fechamento_pontos").pct_change())
    p = pd.concat([r, ind], axis=1).sort_index()
    for c, membros in CARTEIRAS.items():
        p[c] = p[membros].mean(axis=1, skipna=True)  # se um membro tem dia inválido, média dos demais
    return p.iloc[1:]


def gap_intradiario() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Retorno do gap (abertura / fechamento anterior) e intradiário (fechamento / abertura), ajustados."""
    a = acoes()
    a["fech_ant"] = a.groupby("ticker")["fechamento_ajustado"].shift()
    a["gap"] = a["abertura_ajustado"] / a["fech_ant"] - 1
    a["intra"] = a["fechamento_ajustado"] / a["abertura_ajustado"] - 1
    a.loc[~a["retorno_valido"], ["gap", "intra"]] = float("nan")
    g = a.pivot(index="data", columns="ticker", values="gap")
    i = a.pivot(index="data", columns="ticker", values="intra")
    for c, membros in CARTEIRAS.items():
        g[c] = g[membros].mean(axis=1)
        i[c] = i[membros].mean(axis=1)
    return g, i


def eventos() -> pd.DataFrame:
    """Os 8 turnos: rótulo, ano, turno e t0 (primeiro pregão após o domingo de votação)."""
    cal = pd.read_csv(C.TRATADOS / "calendario_eventos.csv", parse_dates=["data", "pregao_afetado"])
    e = cal[cal["categoria"] == "eleicao"].copy()
    e["ano"] = e["evento"].str.extract(r"(\d{4})").astype(int)
    e["turno"] = e["evento"].str.extract(r"(\d)º turno").astype(int)
    e["rotulo"] = e["ano"].astype(str) + " T" + e["turno"].astype(str)
    return e[["rotulo", "ano", "turno", "data", "pregao_afetado"]].rename(
        columns={"data": "votacao", "pregao_afetado": "t0"}).sort_values("t0").reset_index(drop=True)


def cdi() -> pd.Series:
    """CDI diário em decimal por pregão (SGS 12 vem em % ao dia)."""
    s = pd.read_csv(C.TRATADOS / "cdi_diario.csv", parse_dates=["data"]).set_index("data")["valor"]
    return s / 100


def rotulo_ativo(a: str) -> str:
    return NOME_CARTEIRA.get(a, a)


def corte() -> str:
    """Última data da base tratada (para legendas: 'dados até ...')."""
    return pd.read_csv(C.TRATADOS / "indices_diarios.csv", usecols=["data"])["data"].max()
