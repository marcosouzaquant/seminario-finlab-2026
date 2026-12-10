"""N1 + N3 + N5: estudo de evento nos 8 turnos (2014, 2018, 2022, 2026) e canal de juros.

Uso:  .venv/Scripts/python src/05_estudo_evento.py

Pré-registro (PLANO_FINAL, seções 3 e 4):
- Modelo de mercado R_i = a + b R_IBOV + e, MQO em [-160, -21] pregões; AR e CAR.
- Janelas: [0], [0,+1] (principal), [-1,+1], [0,+5].
- Família principal: 4 carteiras de pesos iguais em [0,+1], correção de Holm (por turno).
  Teste de cada carteira: CAR padronizado pela variância de previsão do modelo (abordagem de carteira,
  que já incorpora a correlação entre as ações da carteira). O BMP exige corte transversal; com 2 ações por
  carteira ele não é calculável, por isso é aplicado às 10 ações juntas (BMP ajustado por Kolari-Pynnönen).
  Ver dados/metadados/decisoes_validacao.md ("Análise").
- Decomposição multiplicativa do retorno no t0: (1 + R) = (1 + R_gap)(1 + R_intradiário).
- Volatilidade antes × depois: desvio padrão diário em [-10,-1] × [+1,+10].
- N5: retorno no t0 do 2º turno decomposto em mercado + juros com betas estimados ANTES da eleição.

Saídas em resultados/tabelas/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

import analise_comum as A
import comum as C

EST = (-160, -21)
JANELAS = {"[0]": (0, 0), "[0,+1]": (0, 1), "[-1,+1]": (-1, 1), "[0,+5]": (0, 5)}
TRAJ = (-20, 10)


def holm(p: pd.Series) -> pd.Series:
    """p-valores ajustados por Holm (monotônicos)."""
    ordem = p.sort_values()
    m = len(ordem)
    adj = np.minimum(1, np.maximum.accumulate([(m - k) * v for k, v in enumerate(ordem.values)]))
    return pd.Series(adj, index=ordem.index).reindex(p.index)


def balancos() -> pd.DataFrame:
    cal = pd.read_csv(C.TRATADOS / "calendario_eventos.csv", parse_dates=["pregao_afetado"])
    b = cal[cal["categoria"] == "balanco"].copy()
    b["ticker"] = b["observacao"].str.extract(r"afeta (\w+)")
    return b[["ticker", "pregao_afetado", "evento"]]


def main() -> None:
    p = A.painel_retornos()
    gap, intra = A.gap_intradiario()
    ev = A.eventos()
    idx = p.index
    acoes = C.ACOES
    ativos = acoes + [i for i in C.INDICES_B3 if i != "IBOV"] + list(A.CARTEIRAS)
    bal = balancos()

    linhas, traj, bmp, decomp = [], [], [], []
    for e in ev.itertuples():
        i0 = idx.get_loc(e.t0)
        est = p.iloc[i0 + EST[0]: i0 + EST[1] + 1]
        rm = est["IBOV"]
        resid_est = {}
        for a in ativos:
            x = pd.concat([est[a], rm], axis=1).dropna()
            T = len(x)
            beta, alfa = np.polyfit(x["IBOV"], x[a], 1)
            res = x[a] - alfa - beta * x["IBOV"]
            s = np.sqrt((res ** 2).sum() / (T - 2))
            resid_est[a] = res
            mbar, sxx = x["IBOV"].mean(), ((x["IBOV"] - x["IBOV"].mean()) ** 2).sum()
            jan = p.iloc[i0 + TRAJ[0]: i0 + TRAJ[1] + 1]
            ar = jan[a] - alfa - beta * jan["IBOV"]
            for k, (d, v) in enumerate(ar.items(), start=TRAJ[0]):
                traj.append({"evento": e.rotulo, "ativo": a, "t": k, "data": d.date(), "AR": v})
            # contaminação: balanço da própria empresa em [-1, +5]
            membros = A.CARTEIRAS.get(a, [a])
            cont = []
            for m in membros:
                for b in bal[bal["ticker"] == m].itertuples():
                    if b.pregao_afetado in idx:
                        k = idx.get_loc(b.pregao_afetado) - i0
                        if -1 <= k <= 5:
                            cont.append(f"{m} t{k:+d}")
            lin = {"evento": e.rotulo, "ano": e.ano, "turno": e.turno, "t0": e.t0.date(), "ativo": a,
                   "n_estimacao": T, "alfa": alfa, "beta": beta, "sigma_res": s,
                   "balanco_em_[-1,+5]": "; ".join(cont)}
            for nome, (j0, j1) in JANELAS.items():
                w = p.iloc[i0 + j0: i0 + j1 + 1]
                arw = w[a] - alfa - beta * w["IBOV"]
                L = arw.notna().sum()
                car = arw.sum()
                var = s ** 2 * (L + L ** 2 / T + (w["IBOV"][arw.notna()].sum() - L * mbar) ** 2 / sxx)
                scar = car / np.sqrt(var)
                lin[f"CAR{nome}"] = car
                lin[f"t{nome}"] = scar
                lin[f"p{nome}"] = 2 * stats.t.sf(abs(scar), T - 2)
            antes = p[a].iloc[i0 - 10: i0]
            depois = p[a].iloc[i0 + 1: i0 + 11]
            lin["vol_antes_[-10,-1]"] = antes.std()
            lin["vol_depois_[+1,+10]"] = depois.std()
            lin["razao_vol"] = depois.std() / antes.std()
            lin["r_t0"] = p[a].iloc[i0]
            if a in gap:
                lin["gap_t0"] = gap[a].get(e.t0)
                lin["intra_t0"] = intra[a].get(e.t0)
            linhas.append(lin)

        # BMP ajustado (Kolari-Pynnönen) nas 10 ações
        res_df = pd.DataFrame({a: resid_est[a] for a in acoes})
        corr = res_df.corr().values
        n = len(acoes)
        rbar = (corr.sum() - n) / (n * (n - 1))
        for nome in JANELAS:
            sc = np.array([l[f"t{nome}"] for l in linhas if l["evento"] == e.rotulo and l["ativo"] in acoes])
            t_bmp = sc.mean() * np.sqrt(n) / sc.std(ddof=1)
            t_kp = t_bmp * np.sqrt((1 - rbar) / (1 + (n - 1) * rbar))
            bmp.append({"evento": e.rotulo, "janela": nome, "n_acoes": n, "SCAR_medio": sc.mean(),
                        "t_BMP": t_bmp, "corr_media_residuos": rbar, "t_BMP_KP": t_kp,
                        "p_BMP_KP": 2 * stats.t.sf(abs(t_kp), n - 1)})

    res = pd.DataFrame(linhas)
    # Holm na família principal: 4 carteiras em [0,+1], por turno
    res["p_holm[0,+1]"] = np.nan
    for rot, g in res[res["ativo"].isin(A.CARTEIRAS)].groupby("evento"):
        res.loc[g.index, "p_holm[0,+1]"] = holm(g["p[0,+1]"]).values
    res.to_csv(A.TABELAS / "n1_car_todos.csv", index=False, float_format="%.6f")
    pd.DataFrame(traj).to_csv(A.TABELAS / "n1_ar_trajetoria.csv", index=False, float_format="%.6f")
    pd.DataFrame(bmp).to_csv(A.TABELAS / "n1_bmp_kp.csv", index=False, float_format="%.4f")

    # ---------------------------------------------------------------- N5: canal de juros (2º turnos)
    tes = pd.read_csv(C.TRATADOS / "juros_tesouro.csv", parse_dates=["data"]).set_index("data")["pre_2a"].reindex(idx)
    fut = pd.read_csv(C.TRATADOS / "futuros_diarios.csv", parse_dates=["data"])
    di = fut[fut["ativo"] == "DI1F29"].set_index("data")["fechamento"].reindex(idx)
    sens_el = pd.read_csv(C.METADADOS / "sensibilidade_juros_por_eleicao.csv")
    sens_di = pd.read_csv(C.METADADOS / "sensibilidade_juros.csv").set_index("ativo")
    n5 = []
    for e in ev[ev["turno"] == 2].itertuples():
        i0 = idx.get_loc(e.t0)
        d_pre = (tes.iloc[i0 + 1] - tes.iloc[i0 - 1]) * 100  # Dimson: Δ_t0 + Δ_t0+1, em bp
        r_ibov = p["IBOV"].iloc[i0]
        se = sens_el[sens_el["eleicao"] == e.ano].set_index("ativo")
        medidas = [("Tesouro pré 2a (betas pré-eleição)", se["beta_mercado"], se["efeito_100bp_pct"], d_pre)]
        if e.ano == 2026:
            d_di = (di.iloc[i0] - di.iloc[i0 - 1]) * 100
            medidas.append(("DI1F29 (betas 2022–2025)", sens_di["beta_mercado"], sens_di["efeito_100bp_DI1F29"], d_di))
        for nome_m, bm, bj, dj in medidas:
            for a in acoes + list(A.CARTEIRAS) + ["IMOB", "ICON", "UTIL", "IFNC", "SMLL"]:
                membros = A.CARTEIRAS.get(a, [a])
                if not all(m in bm.index for m in membros):
                    continue
                b_m, b_j = bm[membros].mean(), bj[membros].mean()  # carteira de pesos iguais: média dos betas
                obs = p[a].iloc[i0] * 100
                parte_m = b_m * r_ibov * 100
                parte_j = b_j * dj / 100
                n5.append({"evento": e.rotulo, "medida_juros": nome_m, "delta_juros_bp": dj, "ativo": a,
                           "beta_mercado": b_m, "efeito_100bp_pct": b_j, "retorno_obs_pct": obs,
                           "parte_mercado_pct": parte_m, "parte_juros_pct": parte_j,
                           "previsto_pct": parte_m + parte_j, "residuo_pct": obs - parte_m - parte_j})
    pd.DataFrame(n5).to_csv(A.TABELAS / "n5_canal_juros.csv", index=False, float_format="%.4f")

    # ---------------------------------------------------------------- contexto: mercado no t0 de cada turno
    ptax = pd.read_csv(C.TRATADOS / "ptax.csv", parse_dates=["data"]).set_index("data")["ptax_venda"].reindex(idx)
    dol = fut[fut["ativo"] == "DOL$N"].set_index("data")["fechamento"].reindex(idx)
    ctx = []
    for e in ev.itertuples():
        i0 = idx.get_loc(e.t0)
        ctx.append({"evento": e.rotulo, "t0": e.t0.date(), "IBOV_%": p["IBOV"].iloc[i0] * 100,
                    "IFNC_%": p["IFNC"].iloc[i0] * 100, "IMOB_%": p["IMOB"].iloc[i0] * 100,
                    "SMLL_%": p["SMLL"].iloc[i0] * 100,
                    "PTAX_%": (ptax.iloc[i0] / ptax.iloc[i0 - 1] - 1) * 100,
                    "DOL_fut_%": (dol.iloc[i0] / dol.iloc[i0 - 1] - 1) * 100 if pd.notna(dol.iloc[i0]) else np.nan,
                    "pre2a_dimson_bp": (tes.iloc[i0 + 1] - tes.iloc[i0 - 1]) * 100,
                    "DI1F29_bp": (di.iloc[i0] - di.iloc[i0 - 1]) * 100 if pd.notna(di.iloc[i0]) else np.nan})
    pd.DataFrame(ctx).to_csv(A.TABELAS / "contexto_t0.csv", index=False, float_format="%.3f")

    # ---------------------------------------------------------------- resumo no console
    pd.set_option("display.width", 200)
    print("Contexto no t0 (%, bp):")
    print(pd.DataFrame(ctx).round(2).to_string(index=False))
    print("\nFamília principal: carteiras, CAR [0,+1] (%), t e p de Holm")
    c = res[res["ativo"].isin(A.CARTEIRAS)].copy()
    c["CAR[0,+1]"] *= 100
    print(c.pivot(index="ativo", columns="evento", values="CAR[0,+1]").round(2).to_string())
    print(c.pivot(index="ativo", columns="evento", values="p_holm[0,+1]").round(4).to_string())
    print("\nBMP-KP (10 ações):")
    b = pd.DataFrame(bmp)
    print(b[b["janela"] == "[0,+1]"].round(3).to_string(index=False))
    print("\nN5 2026 (carteiras):")
    n = pd.DataFrame(n5)
    print(n[(n["evento"] == "2026 T2") & n["ativo"].str.startswith("cart")].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
