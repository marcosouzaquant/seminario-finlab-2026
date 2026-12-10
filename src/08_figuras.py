"""Figuras para slides e legado (PNG, 16:9), a partir de resultados/tabelas/.

Uso:  .venv/Scripts/python src/08_figuras.py   (depois de 05, 06 e 07)
Cada figura traz fonte, unidade e data de corte no rodapé.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

import analise_comum as A
import comum as C

S1, S2, S3, S4 = "#257de0", "#f47230", "#00b894", "#f2a600"
TXT, TXT2, GRADE, NEUTRO = "#191919", "#666666", "#e6e6e6", "#9c9c9c"
CORTE = pd.Timestamp(A.corte()).strftime("%d/%m/%Y")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": TXT, "axes.labelcolor": TXT2,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.edgecolor": GRADE, "axes.grid": True,
                     "grid.color": GRADE, "grid.linewidth": 0.8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlesize": 14, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "legend.frameon": False})
CART = ["cart_imobiliario", "cart_varejo", "cart_utilities", "cart_nucleo"]
COR_CART = dict(zip(CART, [S1, S2, S3, S4]))


def salvar(fig, nome: str, fonte: str) -> None:
    fig.text(0.01, -0.005, f"Fonte: {fonte}. Dados até {CORTE}. Elaboração própria (FinLab, análise quantitativa e técnica).",
             fontsize=8.5, color=TXT2, ha="left", va="top")
    fig.savefig(A.FIGURAS / f"{nome}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(nome)


def rotulos_finais(ax, itens: list[tuple[float, float, str]], gap_frac: float = 0.05) -> None:
    """Rótulos diretos no fim das linhas, afastados verticalmente para não colidirem."""
    y0, y1 = ax.get_ylim()
    log = ax.get_yscale() == "log"
    tr = (lambda v: np.log10(v)) if log else (lambda v: v)
    inv = (lambda v: 10 ** v) if log else (lambda v: v)
    gap = (tr(y1) - tr(y0)) * gap_frac
    itens = sorted(itens, key=lambda t: t[1])
    ys = []
    for _, y, _ in itens:
        y = tr(y)
        ys.append(max(y, ys[-1] + gap) if ys else y)
    for (x, _, txt), y in zip(itens, ys):
        ax.text(x, inv(y), "  " + txt, va="center", fontsize=9.5, color=TXT)


def fig_caar() -> None:
    t = pd.read_csv(A.TABELAS / "n1_ar_trajetoria.csv")
    t = t[(t["evento"] == "2026 T2") & t["ativo"].isin(CART)].sort_values("t")
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fins = []
    for a in CART:
        s = t[t["ativo"] == a].set_index("t")["AR"].loc[0:].cumsum() * 100
        s = pd.concat([pd.Series({-1: 0.0}), s])
        ax.plot(s.index, s.values, color=COR_CART[a], lw=2.2, marker="o", ms=4, label=A.rotulo_ativo(a))
        fins.append((s.index[-1], s.iloc[-1], f"{A.rotulo_ativo(a)} {s.iloc[-1]:+.1f}%".replace(".", ",")))
    rotulos_finais(ax, fins)
    ax.axvline(0, color=NEUTRO, lw=1, ls="--")
    ax.axhline(0, color=TXT2, lw=0.8)
    ax.text(0.15, ax.get_ylim()[1], "t0 = 26/10/2026", color=TXT2, fontsize=9, va="top")
    ax.set_xlim(-1.5, 13.5)
    ax.set_xticks(range(-1, 11))
    ax.set_xlabel("Pregões em relação ao t0 (2º turno de 2026)")
    ax.set_ylabel("Retorno anormal acumulado desde t−1 (%)")
    ax.set_title("Retorno anormal acumulado das carteiras, 2º turno de 2026")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, fontsize=10)
    ax.set_title("Retorno anormal acumulado das carteiras, 2º turno de 2026", pad=34)
    salvar(fig, "f1_car_carteiras_2026", "B3 (COTAHIST e índices); modelo de mercado estimado em [−160, −21]")


def fig_heatmap_z() -> None:
    z = pd.read_csv(A.TABELAS / "n2_garch_z.csv")
    linhas = ["IBOV", "IFNC", "IMOB", "SMLL", "UTIL", "ICON"] + CART
    ev = ["2014 T1", "2014 T2", "2018 T1", "2018 T2", "2022 T1", "2022 T2", "2026 T1", "2026 T2"]
    m = z.pivot(index="ativo", columns="evento", values="z").loc[linhas, ev]
    cmap = LinearSegmentedColormap.from_list("div", ["#ec4647", "#f6b3b3", "#efefef", "#9dc8f7", "#257de0"])
    fig, ax = plt.subplots(figsize=(10, 5.6))
    ax.grid(False)
    lim = 12
    ax.imshow(m.clip(-lim, lim).values, cmap=cmap, vmin=-lim, vmax=lim, aspect="auto")
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.iloc[i, j]
            ax.text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=10,
                    color="white" if abs(v) > 8 else TXT, fontweight="bold" if abs(v) > 3 else "normal")
    ax.set_xticks(range(len(ev)), [e.replace(" T", "\n") + "º turno" for e in ev], fontsize=9.5)
    ax.set_yticks(range(len(linhas)), [A.rotulo_ativo(a) for a in linhas])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.axhline(5.5, color="white", lw=3)
    ax.set_title("Choque padronizado z no t0 de cada turno (GJR-GARCH)")
    fig.text(0.01, 0.02, "Leitura: z = retorno ÷ volatilidade prevista; z = −12 significa queda de 12 desvios condicionais. Cores saturam em |z| = 12; "
             "|z| > 3 em negrito.", fontsize=9, color=TXT2, va="top")
    salvar(fig, "f2_z_garch_8_turnos", "B3; GJR-GARCH(1,1) com erros t, 750 pregões até t0−1")


def fig_n5() -> None:
    n = pd.read_csv(A.TABELAS / "n5_canal_juros.csv")
    n = n[(n["evento"] == "2026 T2") & n["medida_juros"].str.startswith("DI1F29") & n["ativo"].isin(CART)]
    n = n.set_index("ativo").loc[CART]
    fig, ax = plt.subplots(figsize=(10, 5.0))
    y = np.arange(len(CART))[::-1]
    comp = [("parte_mercado_pct", "Mercado (β × Ibovespa)", S1), ("parte_juros_pct", "Juros (DI1F29 +266 bp)", S2),
            ("residuo_pct", "Não explicado", NEUTRO)]
    pos = np.zeros(len(CART))
    neg = np.zeros(len(CART))
    for col, rot, cor in comp:
        v = n[col].values
        left = np.where(v >= 0, pos, neg)
        ax.barh(y, v, left=left, color=cor, height=0.55, label=rot, edgecolor="white", linewidth=2)
        pos = np.where(v >= 0, pos + v, pos)
        neg = np.where(v < 0, neg + v, neg)
    ax.scatter(n["retorno_obs_pct"], y, marker="D", s=60, color=TXT, zorder=5, label="Retorno observado")
    for yi, v in zip(y, n["retorno_obs_pct"]):
        ax.annotate(f"{v:.1f}%", (v, yi), xytext=(0, 14), textcoords="offset points", ha="center", fontsize=10)
    ax.set_yticks(y, [A.rotulo_ativo(a) for a in CART])
    ax.axvline(0, color=TXT2, lw=0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Retorno em 26/10/2026 (%)")
    ax.set_title("Decomposição do retorno no t0 (2º turno de 2026): mercado, juros e resíduo")
    ax.legend(loc="lower left", ncol=2, fontsize=9.5)
    salvar(fig, "f3_canal_juros_2026", "B3; DI1F29 via MetaTrader 5 (contrato B3); betas estimados em 2022–2025")


def fig_backtest() -> None:
    s = pd.read_csv(A.TABELAS / "n4_carteira_serie_diaria.csv", parse_dates=[0], index_col=0)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fins = []
    for col, rot, cor in [("comprar_manter", "Comprar e manter", S1), ("estrategia", "Regra MM20 > MM50", S2),
                          ("cdi", "CDI", NEUTRO)]:
        acum = (1 + s[col]).cumprod() * 100
        ax.plot(acum.index, acum.values, color=cor, lw=2 if col != "cdi" else 1.6, label=rot)
        fins.append((acum.index[-1], acum.iloc[-1], f"{rot}: {acum.iloc[-1]:.0f}"))
    ev = A.eventos()
    for t0 in ev["t0"]:
        ax.axvspan(t0 - pd.Timedelta(days=28), t0 + pd.Timedelta(days=28), color="#efefef", lw=0, zorder=0)
    ax.set_yscale("log")
    ax.set_yticks([100, 200, 400, 800], ["100", "200", "400", "800"])
    ax.set_ylabel("Valor acumulado (base 100, escala log)")
    ax.set_title("Carteira de 10 ações: regra de médias móveis × comprar e manter")
    ax.legend(loc="upper left")
    ax.text(0.01, 0.70, "Faixas cinzas: janelas [−20, +20] pregões dos 8 turnos", transform=ax.transAxes,
            fontsize=9, color=TXT2)
    ax.set_xlim(right=s.index[-1] + pd.Timedelta(days=750))
    rotulos_finais(ax, fins)
    salvar(fig, "f4_backtest_mm", "B3 (COTAHIST), BCB (CDI); custo de 0,05% por lado, sinal no fechamento e execução na abertura")


def fig_ibov_mm() -> None:
    i = pd.read_csv(C.TRATADOS / "indices_diarios.csv", parse_dates=["data"])
    i = i[i["indice"] == "IBOV"].set_index("data")["fechamento_pontos"]
    mm20, mm50 = i.rolling(20).mean(), i.rolling(50).mean()
    j = slice("2026-07-01", None)
    fig, ax = plt.subplots(figsize=(10, 5.0))
    ax.plot(i[j].index, i[j] / 1000, color=TXT, lw=1.8, label="Ibovespa")
    ax.plot(mm20[j].index, mm20[j] / 1000, color=S1, lw=2, label="Média 20 pregões")
    ax.plot(mm50[j].index, mm50[j] / 1000, color=S2, lw=2, label="Média 50 pregões")
    for t0, rot in zip(A.eventos()["t0"].iloc[-2:], ["1º turno", "2º turno"]):
        ax.axvline(t0, color=NEUTRO, ls="--", lw=1)
        ax.text(t0, ax.get_ylim()[1], f" {rot}", color=TXT2, fontsize=9, va="top")
    ax.set_ylabel("Mil pontos")
    ax.set_title("Ibovespa e médias móveis, jul–nov/2026")
    ax.legend(loc="upper left")
    meses = pd.date_range("2026-07-01", "2026-12-01", freq="MS")
    ax.set_xticks(meses, [m.strftime("%m/%Y").replace("07/", "jul/").replace("08/", "ago/").replace("09/", "set/")
                          .replace("10/", "out/").replace("11/", "nov/").replace("12/", "dez/") for m in meses])
    salvar(fig, "f5_ibov_medias_2026", "B3 (índice Ibovespa, fechamento)")


def fig_cone() -> None:
    c = pd.read_csv(A.TABELAS / "n2_cone_volatilidade.csv")
    fig, ax = plt.subplots(figsize=(10, 5.0))
    fins = []
    for a, cor in [("IBOV", TXT), ("cart_imobiliario", S1), ("cart_varejo", S2), ("cart_utilities", S3)]:
        d = c[c["ativo"] == a]
        ax.plot(d["h_pregoes"], d["sigma_anual_pct"], color=cor, lw=2.2, label=A.rotulo_ativo(a))
        fins.append((d["h_pregoes"].iloc[-1], d["sigma_anual_pct"].iloc[-1],
                     f"{A.rotulo_ativo(a)}: {d['sigma_anual_pct'].iloc[-1]:.0f}% "
                     f"(jan–set/26: {d['sigma_anual_jan_set2026_pct'].iloc[0]:.0f}%)"))
    ax.set_xlim(0.5, 32)
    ax.set_ylim(bottom=0)
    rotulos_finais(ax, fins)
    ax.set_xlabel(f"Pregões à frente de {CORTE}")
    ax.set_ylabel("Volatilidade prevista (% ao ano)")
    ax.set_title("Volatilidade prevista pelo GJR-GARCH após o corte da base")
    ax.legend(loc="center left")
    salvar(fig, "f6_cone_volatilidade", "B3; GJR-GARCH(1,1)-t estimado em 2013–2026")


if __name__ == "__main__":
    fig_caar()
    fig_heatmap_z()
    fig_n5()
    fig_backtest()
    fig_ibov_mm()
    fig_cone()
