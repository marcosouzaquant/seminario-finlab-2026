"""N2 + N3: choque padronizado pelo GJR-GARCH(1,1) nos 8 turnos e cone de volatilidade pós-2026.

Uso:  .venv/Scripts/python src/06_garch.py

Especificação fixada antes (PLANO_FINAL, N2): GJR-GARCH(1,1), média constante, erros t de Student,
retornos log em %. Estimação com 750 pregões até t0−1; previsão de um passo para t0.
  z_t0 = r_t0 / σ̂_t0|t0−1
Diagnósticos: convergência, persistência α + γ/2 + β < 1, Ljung-Box (10 defasagens) nos resíduos
padronizados e nos seus quadrados; meia-vida = ln(0,5) / ln(persistência).

Ranking (descritivo): modelo estimado em toda a amostra de cada ativo; posição de |z| do t0 entre todos
os pregões de 2013 a 2026 (z dentro da amostra).
Cone (perspectivas): modelo estimado até o corte da base; σ prevista para os próximos 20 pregões.
Saídas em resultados/tabelas/.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from arch import arch_model
from statsmodels.stats.diagnostic import acorr_ljungbox

import analise_comum as A
import comum as C

warnings.filterwarnings("ignore")
N_EST = 750
HORIZONTE_CONE = 20


def ajustar(y: pd.Series):
    m = arch_model(y, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t", rescale=False)
    return m.fit(disp="off", options={"maxiter": 500})


def diagnostico(r) -> dict:
    pr = r.params
    pers = pr["alpha[1]"] + pr["gamma[1]"] / 2 + pr["beta[1]"]
    std = r.std_resid.dropna()
    lb = acorr_ljungbox(std, lags=[10])["lb_pvalue"].iloc[0]
    lb2 = acorr_ljungbox(std ** 2, lags=[10])["lb_pvalue"].iloc[0]
    return {"convergiu": r.convergence_flag == 0, "mu": pr["mu"], "omega": pr["omega"], "alpha": pr["alpha[1]"],
            "gamma": pr["gamma[1]"], "beta": pr["beta[1]"], "nu": pr["nu"], "persistencia": pers,
            "meia_vida_pregoes": np.log(0.5) / np.log(pers) if 0 < pers < 1 else np.inf,
            "LB10_p": lb, "LB10_quad_p": lb2}


def main() -> None:
    p = A.painel_retornos()
    lr = 100 * np.log1p(p)
    ev = A.eventos()
    ativos = C.ACOES + C.INDICES_B3 + list(A.CARTEIRAS)

    linhas = []
    for a in ativos:
        s = lr[a]
        for e in ev.itertuples():
            antes = s.loc[: e.t0].iloc[:-1].dropna().iloc[-N_EST:]
            r = ajustar(antes)
            sig = np.sqrt(r.forecast(horizon=1, reindex=False).variance.iloc[-1, 0])
            r_t0 = s.loc[e.t0]
            linhas.append({"evento": e.rotulo, "ano": e.ano, "turno": e.turno, "ativo": a, "n": len(antes),
                           "r_t0_log_pct": r_t0, "sigma_prev_pct": sig, "z": r_t0 / sig,
                           "z_sem_media": (r_t0 - r.params["mu"]) / sig, **diagnostico(r)})
        print(f"{a}: ok")
    z = pd.DataFrame(linhas)

    # ranking dentro da amostra completa e cone pós-2026
    rank, cone = [], []
    for a in ativos:
        s = lr[a].dropna()
        r = ajustar(s)
        zt = (s / r.conditional_volatility).abs()
        d = diagnostico(r)
        for e in ev.itertuples():
            if e.t0 in zt.index:
                rank.append({"evento": e.rotulo, "ativo": a, "z_amostra": (s / r.conditional_volatility).loc[e.t0],
                             "posicao_abs_z": int((zt > zt.loc[e.t0]).sum() + 1), "n_pregoes": len(zt),
                             "persistencia_amostra": d["persistencia"], "meia_vida_amostra": d["meia_vida_pregoes"]})
        f = r.forecast(horizon=HORIZONTE_CONE, reindex=False).variance.iloc[-1]
        lp = s.loc["2026-01-01":"2026-09-30"]
        for h, v in enumerate(f.values, start=1):
            cone.append({"ativo": a, "h_pregoes": h, "sigma_diaria_pct": np.sqrt(v),
                         "sigma_anual_pct": np.sqrt(v * 252),
                         "sigma_anual_jan_set2026_pct": lp.std() * np.sqrt(252),
                         "sigma_longo_prazo_anual_pct": np.sqrt(252 * d["omega"] / (1 - d["persistencia"]))
                         if d["persistencia"] < 1 else np.nan})
    rk = pd.DataFrame(rank)

    z.to_csv(A.TABELAS / "n2_garch_z.csv", index=False, float_format="%.5f")
    rk.to_csv(A.TABELAS / "n3_ranking_z.csv", index=False, float_format="%.4f")
    pd.DataFrame(cone).to_csv(A.TABELAS / "n2_cone_volatilidade.csv", index=False, float_format="%.4f")

    pd.set_option("display.width", 220)
    print("\nz = r_t0 / sigma prevista (GJR-GARCH-t, 750 pregões):")
    print(z.pivot(index="ativo", columns="evento", values="z").reindex(ativos).round(2).to_string())
    print("\nDiagnósticos: não convergiu =", (~z["convergiu"]).sum(), "| persistência ≥ 1 =",
          (z["persistencia"] >= 1).sum(), "| LB10 p<0,05 =", (z["LB10_p"] < .05).sum(),
          "| LB10 quad p<0,05 =", (z["LB10_quad_p"] < .05).sum(), "de", len(z))
    print("\nPosição de |z| no histórico (2026 T2):")
    print(rk[rk["evento"] == "2026 T2"][["ativo", "z_amostra", "posicao_abs_z", "n_pregoes"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
