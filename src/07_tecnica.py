"""N4: análise técnica sistemática (descrição em torno dos turnos + backtest de uma regra fixa).

Uso:  .venv/Scripts/python src/07_tecnica.py

Regra fixada antes (PLANO_FINAL, N4), sem otimização:
- Comprado quando MM20 > MM50 (fechamento ajustado); caso contrário, em CDI.
- Sinal no fechamento de t, execução na abertura de t+1.
- Custo de 0,05% por lado; sensibilidade em 0% e 0,10%.
- Período 2013 até o corte; comparação com comprar e manter.
- Desempenho dentro das janelas eleitorais [-20, +20] (8 turnos) × fora delas.
Descrição: posição do preço frente às médias, volume financeiro relativo (pregão ÷ média dos 20 anteriores),
gap de abertura e se foi preenchido em até 5 pregões.
Saídas em resultados/tabelas/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import analise_comum as A
import comum as C

CUSTOS = [0.0, 0.0005, 0.0010]
CUSTO_BASE = 0.0005
JANELA_EL = 20
N_GAP = 5


def backtest(d: pd.DataFrame, cdi: pd.Series, custo: float) -> pd.DataFrame:
    """d: abertura_ajustado, fechamento_ajustado, retorno_valido indexados por data."""
    c, o = d["fechamento_ajustado"], d["abertura_ajustado"]
    sinal = (c.rolling(20).mean() > c.rolling(50).mean()).astype(int)
    sinal[c.rolling(50).mean().isna()] = 0
    pos = sinal.shift(1).fillna(0)          # posição durante o pregão t (decidida no fechamento de t-1)
    pos_ant = pos.shift(1).fillna(0)
    c_ant = c.shift(1)
    rf = cdi.reindex(d.index).fillna(0)
    ret_cc = c / c_ant - 1
    r = pd.Series(0.0, index=d.index)
    fica = (pos == 1) & (pos_ant == 1)
    entra = (pos == 1) & (pos_ant == 0)
    sai = (pos == 0) & (pos_ant == 1)
    caixa = (pos == 0) & (pos_ant == 0)
    r[fica] = ret_cc[fica]
    r[entra] = (c / o - 1)[entra] - custo     # compra na abertura
    r[sai] = (o / c_ant - 1)[sai] - custo     # vende na abertura, CDI do dia ignorado
    r[caixa] = rf[caixa]
    invalido = ~d["retorno_valido"]
    r[invalido & (pos == 1)] = 0.0            # dia sem retorno válido (cisão): neutro
    bh = ret_cc.where(~invalido, 0.0)
    out = pd.DataFrame({"estrategia": r, "comprar_manter": bh, "cdi": rf, "posicao": pos, "entrada": entra})
    return out.iloc[50:]


def metricas(r: pd.Series, rf: pd.Series) -> dict:
    if len(r) == 0:
        return {}
    ex = r - rf
    acum = (1 + r).cumprod()
    anos = len(r) / 252
    return {"retorno_anual_pct": (acum.iloc[-1] ** (1 / anos) - 1) * 100,
            "vol_anual_pct": r.std() * np.sqrt(252) * 100,
            "sharpe_cdi": ex.mean() / ex.std() * np.sqrt(252) if ex.std() > 0 else np.nan,
            "max_drawdown_pct": ((acum / acum.cummax()) - 1).min() * 100,
            "excesso_medio_diario_bp": ex.mean() * 1e4}


def main() -> None:
    a = A.acoes().set_index("data")
    cdi = A.cdi()
    ev = A.eventos()
    pregoes = pd.DatetimeIndex(sorted(a.index.unique()))
    dentro = pd.Series(False, index=pregoes)
    for t0 in ev["t0"]:
        i0 = pregoes.get_loc(t0)
        dentro.iloc[max(0, i0 - JANELA_EL): i0 + JANELA_EL + 1] = True

    resumo, divisao, series = [], [], {}
    for tk in C.ACOES:
        d = a[a["ticker"] == tk]
        for custo in CUSTOS:
            bt = backtest(d, cdi, custo)
            if custo == CUSTO_BASE:
                series[tk] = bt
            for nome in ["estrategia", "comprar_manter"]:
                resumo.append({"ticker": tk, "custo_por_lado_pct": custo * 100, "serie": nome,
                               "operacoes": int(bt["entrada"].sum()) if nome == "estrategia" else 1,
                               "dias_comprado_pct": bt["posicao"].mean() * 100 if nome == "estrategia" else 100,
                               **metricas(bt[nome], bt["cdi"])})
        bt = series[tk]
        m = dentro.reindex(bt.index)
        for rot, filtro in [("dentro [-20,+20]", m), ("fora", ~m)]:
            b = bt[filtro]
            for nome in ["estrategia", "comprar_manter"]:
                divisao.append({"ticker": tk, "periodo": rot, "serie": nome, "pregoes": len(b),
                                **metricas(b[nome], b["cdi"])})
    res = pd.DataFrame(resumo)
    div = pd.DataFrame(divisao)
    res.to_csv(A.TABELAS / "n4_backtest_resumo.csv", index=False, float_format="%.4f")
    div.to_csv(A.TABELAS / "n4_dentro_fora.csv", index=False, float_format="%.4f")

    # carteira de pesos iguais das 10 estratégias (rebalanceada diariamente)
    est = pd.DataFrame({k: v["estrategia"] for k, v in series.items()}).mean(axis=1)
    bh = pd.DataFrame({k: v["comprar_manter"] for k, v in series.items()}).mean(axis=1)
    rf = cdi.reindex(est.index).fillna(0)
    m = dentro.reindex(est.index)
    agg = []
    for rot, f in [("total", pd.Series(True, index=est.index)), ("dentro [-20,+20]", m), ("fora", ~m)]:
        for nome, s in [("estrategia", est), ("comprar_manter", bh)]:
            agg.append({"periodo": rot, "serie": nome, "pregoes": int(f.sum()), **metricas(s[f], rf[f])})
    agg = pd.DataFrame(agg)
    agg.to_csv(A.TABELAS / "n4_carteira_10_acoes.csv", index=False, float_format="%.4f")
    pd.DataFrame({"estrategia": est, "comprar_manter": bh, "cdi": rf, "dentro_janela": m}).to_csv(
        A.TABELAS / "n4_carteira_serie_diaria.csv", float_format="%.6f")

    # ---------------------------------------------------------------- descrição em torno dos turnos
    desc = []
    for tk in C.ACOES:
        d = a[a["ticker"] == tk].copy()
        c = d["fechamento_ajustado"]
        d["mm20"], d["mm50"] = c.rolling(20).mean(), c.rolling(50).mean()
        d["vol_rel"] = d["volume_financeiro"] / d["volume_financeiro"].shift(1).rolling(20).mean()
        for e in ev.itertuples():
            i0 = d.index.get_loc(e.t0)
            ant = d.iloc[i0 - 1]
            dia = d.iloc[i0]
            gap = dia["abertura_ajustado"] / ant["fechamento_ajustado"] - 1
            prox = d.iloc[i0: i0 + N_GAP + 1]
            if gap < 0:
                fech = prox["maxima_ajustado"] >= ant["fechamento_ajustado"]
            else:
                fech = prox["minima_ajustado"] <= ant["fechamento_ajustado"]
            desc.append({"evento": e.rotulo, "ticker": tk,
                         "preco_vs_mm20_t-1_pct": (ant["fechamento_ajustado"] / ant["mm20"] - 1) * 100,
                         "mm20_acima_mm50_t-1": bool(ant["mm20"] > ant["mm50"]),
                         "mm20_acima_mm50_t0": bool(dia["mm20"] > dia["mm50"]),
                         "volume_relativo_t0": dia["vol_rel"],
                         "gap_t0_pct": gap * 100,
                         "gap_preenchido_ate_5": bool(fech.any()),
                         "pregoes_ate_preencher": int(np.argmax(fech.values)) if fech.any() else None})
    pd.DataFrame(desc).to_csv(A.TABELAS / "n4_descricao_turnos.csv", index=False, float_format="%.4f")

    pd.set_option("display.width", 200)
    print("Carteira das 10 estratégias (custo 0,05%/lado):")
    print(agg.round(2).to_string(index=False))
    print("\nPor ação, período total, custo 0,05%:")
    r = res[res["custo_por_lado_pct"] == 5e-2]
    print(r.pivot(index="ticker", columns="serie", values="sharpe_cdi").round(2).to_string())
    print("\n2026 T2:")
    dd = pd.DataFrame(desc)
    print(dd[dd["evento"] == "2026 T2"].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
