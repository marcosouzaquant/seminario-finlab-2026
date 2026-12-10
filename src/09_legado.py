"""Documento de legado (Word) a partir do modelo do FinLab e de resultados/tabelas/.

Uso:  .venv/Scripts/python src/09_legado.py
Requer o modelo em orientacoes/FinLab_SCEF_Modelo_Documento_de_LegadoXX.docx (fora do git).
Saída: entregas/FinLab_SCEF_legado_AnaliseQuantitativaTecnica.docx
O PDF e a atualização do sumário são feitos pelo Word (ver src/10_pdf_word.ps1).
"""
from __future__ import annotations

import copy
import re

import docx
import pandas as pd
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import analise_comum as A
import comum as C

MODELO = C.RAIZ / "orientacoes" / "FinLab_SCEF_Modelo_Documento_de_LegadoXX.docx"
SAIDA = C.RAIZ / "entregas" / "FinLab_SCEF_legado_AnaliseQuantitativaTecnica.docx"
T = A.TABELAS
F = A.FIGURAS


def br(v: float, casas: int = 1, sinal: bool = False) -> str:
    s = f"{v:+.{casas}f}" if sinal else f"{v:.{casas}f}"
    return s.replace("-", "−").replace(".", ",")


# --------------------------------------------------------------------------- montagem
class Doc:
    def __init__(self) -> None:
        self.d = docx.Document(str(MODELO))
        self.ntab = 0
        self.nfig = 0
        P = self.d.paragraphs
        # 1) apaga o roteiro (tudo antes da linha "FINLAB | LABORATÓRIO ...")
        inicio = next(p for p in P if p.text.startswith("FINLAB"))._p
        body = self.d.element.body
        for el in list(body):
            if el is inicio:
                break
            body.remove(el)
        # 2) apaga do "Resumo" em diante (mantém sectPr)
        resumo = next(p for p in self.d.paragraphs if p.text.strip() == "Resumo" and p.style.name == "Heading 1")._p
        apagar = False
        for el in list(body):
            if el is resumo:
                apagar = True
            if apagar and el.tag != qn("w:sectPr"):
                body.remove(el)

    # ---- edição da capa e ficha
    def trocar(self, antigo: str, novo: str) -> None:
        for p in self.d.paragraphs:
            if antigo in p.text:
                txt = p.text.replace(antigo, novo)
                for r in p.runs[1:]:
                    r._r.getparent().remove(r._r)
                p.runs[0].text = txt
                return
        raise KeyError(antigo)

    def ficha(self, valores: dict[str, str]) -> None:
        t = next(t for t in self.d.tables if t.cell(0, 0).text.strip() == "Edição e tema")
        for row in t.rows:
            k = row.cells[0].text.strip()
            if k in valores:
                c = row.cells[1]
                p = c.paragraphs[0]
                for r in p.runs[1:]:
                    r._r.getparent().remove(r._r)
                if p.runs:
                    p.runs[0].text = valores[k]
                    p.runs[0].font.italic = False
                    p.runs[0].font.color.rgb = RGBColor(0, 0, 0)
                else:
                    p.add_run(valores[k])

    # ---- blocos de texto
    def h1(self, texto: str, quebra: bool = True) -> None:
        p = self.d.add_paragraph(texto, style="Heading 1")
        p.paragraph_format.page_break_before = quebra

    def h2(self, texto: str) -> None:
        self.d.add_paragraph(texto, style="Heading 2")

    def _runs(self, p, texto: str) -> None:
        for i, parte in enumerate(re.split(r"\*\*(.+?)\*\*", texto)):
            if parte:
                r = p.add_run(parte)
                r.bold = i % 2 == 1

    def p(self, texto: str, alinhar=WD_ALIGN_PARAGRAPH.JUSTIFY) -> None:
        par = self.d.add_paragraph()
        par.paragraph_format.space_after = Pt(6)
        par.paragraph_format.line_spacing = 1.5
        par.paragraph_format.first_line_indent = Cm(1.25)
        par.alignment = alinhar
        self._runs(par, texto)

    def item(self, texto: str) -> None:
        par = self.d.add_paragraph(style="List Paragraph")
        pPr = par._p.get_or_add_pPr()
        num = OxmlElement("w:numPr")
        il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0")
        ni = OxmlElement("w:numId"); ni.set(qn("w:val"), "2")
        num.append(il); num.append(ni); pPr.append(num)
        par.paragraph_format.space_after = Pt(4)
        par.paragraph_format.line_spacing = 1.5
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        self._runs(par, texto)

    def eq(self, texto: str, n: int) -> None:
        par = self.d.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_after = Pt(6)
        r = par.add_run(texto); r.italic = True
        par.add_run(f"\t\t({n})")

    def legenda(self, tipo: str, titulo: str) -> None:
        par = self.d.add_paragraph()
        par.paragraph_format.keep_with_next = True
        par.paragraph_format.space_before = Pt(6)
        par.paragraph_format.space_after = Pt(4)
        r = par.add_run(f"{tipo}: {titulo}"); r.bold = True; r.font.size = Pt(10)

    def fonte(self, texto: str) -> None:
        par = self.d.add_paragraph()
        par.paragraph_format.space_after = Pt(10)
        r = par.add_run(texto); r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    def tabela(self, titulo: str, cab: list[str], linhas: list[list[str]], fonte: str,
               larguras: list[float] | None = None, num_dir: bool = True) -> None:
        self.ntab += 1
        self.legenda(f"Tabela {self.ntab}", titulo)
        t = self.d.add_table(rows=1, cols=len(cab))
        bordas = OxmlElement("w:tblBorders")
        for lado in ["top", "left", "bottom", "right", "insideH", "insideV"]:
            b = OxmlElement(f"w:{lado}")
            b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:space"), "0"); b.set(qn("w:color"), "808080")
            bordas.append(b)
        t._tbl.tblPr.append(bordas)
        larguras = larguras or [16 / len(cab)] * len(cab)
        for linha_i, vals in enumerate([cab] + linhas):
            cells = t.rows[0].cells if linha_i == 0 else t.add_row().cells
            for j, v in enumerate(vals):
                c = cells[j]
                c.width = Cm(larguras[j])
                par = c.paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                par.paragraph_format.line_spacing = 1.0
                if num_dir and j > 0 and linha_i > 0 and re.match(r"^[−+\-]?[\d,\.]+[%*]?\*?$|^[−+]?\d", v.strip() or "x"):
                    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._runs(par, v)
                for r in par.runs:
                    r.font.size = Pt(9.5)
                    if linha_i == 0:
                        r.bold = True
                if linha_i == 0:
                    sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), "E7ECF2")
                    c._tc.get_or_add_tcPr().append(sh)
        tr = t.rows[0]._tr
        trPr = tr.get_or_add_trPr(); h = OxmlElement("w:tblHeader"); trPr.append(h)
        self.fonte(fonte)

    def figura(self, titulo: str, arquivo: str, fonte: str, largura_cm: float = 16) -> None:
        self.nfig += 1
        self.legenda(f"Figura {self.nfig}", titulo)
        par = self.d.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.add_run().add_picture(str(F / arquivo), width=Cm(largura_cm))
        self.fonte(fonte)

    def sumario(self) -> None:
        par = self.d.add_paragraph()
        r = par.add_run()
        f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = 'TOC \\o "1-2" \\h \\z \\u'
        f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
        tx = OxmlElement("w:t"); tx.text = "[Sumário: atualizar campo no Word]"
        f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
        for e in (f1, it, f2, tx, f3):
            r._r.append(e)

    def salvar(self) -> None:
        SAIDA.parent.mkdir(exist_ok=True)
        self.d.save(str(SAIDA))
        print(SAIDA)


# --------------------------------------------------------------------------- conteúdo
def main() -> None:
    car = pd.read_csv(T / "n1_car_todos.csv")
    bmp = pd.read_csv(T / "n1_bmp_kp.csv")
    z = pd.read_csv(T / "n2_garch_z.csv")
    rk = pd.read_csv(T / "n3_ranking_z.csv")
    n5 = pd.read_csv(T / "n5_canal_juros.csv")
    ctx = pd.read_csv(T / "contexto_t0.csv").set_index("evento")
    bt = pd.read_csv(T / "n4_carteira_10_acoes.csv")
    btr = pd.read_csv(T / "n4_backtest_resumo.csv")
    desc = pd.read_csv(T / "n4_descricao_turnos.csv")
    cone = pd.read_csv(T / "n2_cone_volatilidade.csv")
    dic = pd.read_csv(C.METADADOS / "dicionario_dados.csv")
    CART = ["cart_imobiliario", "cart_varejo", "cart_utilities", "cart_nucleo"]
    EV = ["2014 T1", "2014 T2", "2018 T1", "2018 T2", "2022 T1", "2022 T2", "2026 T1", "2026 T2"]

    def c(ev, at, col):
        return car[(car.evento == ev) & (car.ativo == at)][col].iloc[0]

    def zz(ev, at):
        return z[(z.evento == ev) & (z.ativo == at)]["z"].iloc[0]

    D = Doc()
    # ---------------- capa e ficha
    D.trocar("[ano/semestre]: [tema da edição]", "2026/2: Efeitos do Resultado das Eleições 2026 nas 7 Áreas de Estudo do FinLab")
    D.trocar("[Título do trabalho do grupo, informativo e sem adjetivos]",
             "Choques de retorno e de volatilidade em ações, índices, juros e câmbio após as eleições de 2026, "
             "comparados com 2014, 2018 e 2022")
    D.trocar("[nome da área]", "Análise Quantitativa e Análise Técnica")
    D.trocar("[mês] de [ano]", "dezembro de 2026")
    D.ficha({
        "Edição e tema": "I Seminário FinLab Contexto Econômico-Financeiro, edição 2026/2: efeitos do resultado das eleições de 2026",
        "Grupo de estudos": "Análise Quantitativa e Análise Técnica",
        "Data do seminário": "10/12/2026",
        "Data de corte dos dados": "27/11/2026",
        "Janela de análise": "02/01/2013 a 27/11/2026; eventos: 8 turnos (2014, 2018, 2022, 2026); janelas [0], [0, +1], [−1, +1], [0, +5] pregões",
        "Palavras-chave": "estudo de evento; GJR-GARCH; eleições; mercado acionário brasileiro; análise técnica",
        "Localização dos arquivos": "Repositório github.com/marcosouzaquant/seminario-finlab-2026 (dados, código, tabelas e figuras); "
                                    "slides e divulgação na pasta do grupo no FinLab",
        "Versão e data": "versão 1.0, 10/12/2026",
    })

    # ---------------- resumo
    D.h1("Resumo")
    D.p("Este trabalho investiga se o resultado das eleições de 2026 produziu choques anormais de retorno e de volatilidade "
        "em ações e índices brasileiros, em relação ao risco previsto para cada ativo e ao observado nas eleições de 2014, 2018 "
        "e 2022. A base reúne preços diários oficiais da B3 de dez ações e seis índices, juros do Tesouro Nacional e do DI futuro, "
        "câmbio e CDI, de 2 de janeiro de 2013 a 27 de novembro de 2026. O método, fixado antes da análise, combina estudo de "
        "evento com modelo de mercado, choque padronizado por um modelo GJR-GARCH(1,1), decomposição do retorno pelo canal de "
        "juros e o teste de uma regra técnica de médias móveis. No primeiro pregão após o segundo turno de 2026, o Ibovespa "
        f"caiu {br(-ctx.loc['2026 T2','IBOV_%'])}% e o DI de janeiro de 2029 subiu {br(ctx.loc['2026 T2','DI1F29_bp'],0)} pontos-base. "
        f"Além do mercado, as carteiras de construção e de varejo tiveram retorno anormal acumulado de {br(c('2026 T2','cart_imobiliario','CAR[0,+1]')*100)}% "
        f"e {br(c('2026 T2','cart_varejo','CAR[0,+1]')*100)}% em dois pregões, significativos após a correção de Holm. O choque "
        f"padronizado do Ibovespa foi de {br(zz('2026 T2','IBOV'))} desvios condicionais, o maior desde 2013, enquanto os segundos turnos "
        "anteriores tiveram choque mediano de 0,8 a 1,4 desvio. A alta dos juros explica parte da queda dos setores sensíveis, mas de 23% a 29% "
        "dela fica sem explicação pelo modelo linear. A regra de médias móveis não evitou a perda do pregão de abertura. Os "
        "resultados são associações temporais com um evento datado, não relações de causa.")
    D.p("**Palavras-chave:** estudo de evento; GJR-GARCH; eleições; mercado acionário brasileiro; análise técnica.",
        alinhar=WD_ALIGN_PARAGRAPH.LEFT)

    # ---------------- sumário
    D.h1("Sumário")
    D.sumario()

    # ---------------- 1 introdução
    D.h1("1 Introdução")
    D.h2("1.1 Pergunta de pesquisa")
    D.p("O resultado eleitoral de 2026 produziu choques de retorno e de volatilidade anormais em ações e índices brasileiros, "
        "em relação ao próprio histórico de risco de cada ativo e ao que se observou nas eleições de 2014, 2018 e 2022?")
    D.p("A pergunta se divide em quatro frentes testáveis: (i) retorno, medido pelo retorno anormal frente ao modelo de mercado; "
        "(ii) risco, medido pelo tamanho do retorno do dia em unidades da volatilidade prevista na véspera; (iii) comparação com as "
        "três eleições anteriores, com as mesmas medidas; e (iv) análise técnica, com uma regra fixa de médias móveis avaliada "
        "dentro e fora das janelas eleitorais. Como complemento, o trabalho mede quanto da reação dos setores sensíveis a juros "
        "corresponde ao movimento da curva de juros.")
    D.h2("1.2 Contexto do evento")
    D.p("Em 2026 a votação do primeiro turno ocorreu no domingo, 4 de outubro, e a do segundo turno no domingo, 25 de outubro "
        "(TSE). Como o resultado é conhecido fora do horário de negociação, o primeiro pregão após cada votação (t0) concentra a "
        "reação dos preços: 5 de outubro e 26 de outubro de 2026. A Tabela 1 resume as variações observadas nesses pregões. "
        "O trabalho não emite juízo sobre candidatos, partidos ou propostas; trata o resultado como um evento de informação com "
        "data conhecida.")
    linhas = []
    for nome, col, cas, suf in [("Ibovespa", "IBOV_%", 1, "%"), ("Índice financeiro (IFNC)", "IFNC_%", 1, "%"),
                                ("Índice imobiliário (IMOB)", "IMOB_%", 1, "%"), ("Small caps (SMLL)", "SMLL_%", 1, "%"),
                                ("Dólar PTAX (venda)", "PTAX_%", 1, "%"), ("Dólar futuro (série contínua)", "DOL_fut_%", 1, "%"),
                                ("DI futuro jan/2029", "DI1F29_bp", 0, " bp"), ("Tesouro prefixado 2 anos (Δ em 2 dias)", "pre2a_dimson_bp", 0, " bp")]:
        linhas.append([nome, br(ctx.loc["2026 T1", col], cas, True) + suf, br(ctx.loc["2026 T2", col], cas, True) + suf,
                       br(ctx.loc["2022 T2", col], cas, True) + suf])
    D.tabela("Variação no primeiro pregão após cada turno de 2026 e após o 2º turno de 2022",
             ["Variável", "1º turno 2026 (05/10)", "2º turno 2026 (26/10)", "2º turno 2022 (31/10)"], linhas,
             "Fonte: elaboração própria com dados da B3, do Banco Central do Brasil, do Tesouro Nacional e do MetaTrader 5 "
             "(contratos da B3). Nota: variação do fechamento do pregão anterior ao fechamento do t0; o Tesouro, cotado pela "
             "manhã, usa a variação de t0−1 a t0+1.", [6.4, 3.2, 3.2, 3.2])
    D.p(f"Entre os dois turnos, o Ibovespa ficou próximo de 205 mil pontos (205.083 pontos em 23/10) e fechou em 176.608 pontos "
        f"em 26/10. Na data de corte, 27/11/2026, o índice estava em 176.573 pontos, e o DI de janeiro de 2029, em 13,71% ao ano, "
        f"abaixo dos 15,25% de 26/10 e acima dos 12,60% de 23/10.")
    D.h2("1.3 Janela de análise e data de corte")
    D.p("Os dados cobrem de 2 de janeiro de 2013 a 27 de novembro de 2026, data de corte definida pela coordenação. O início em "
        "2013 permite estimar os modelos antes da eleição de 2014. As janelas, contadas em pregões a partir de t0, foram fixadas "
        "antes da análise: estimação do modelo de mercado em [−160, −21]; resultado principal em [0] e [0, +1]; sensibilidade em "
        "[−1, +1] e [0, +5]; volatilidade antes e depois em [−10, −1] e [+1, +10]; e 750 pregões até t0−1 para o GARCH. "
        "A janela principal é curta porque a informação é de fim de semana e o efeito aparece no gap de abertura; janelas longas "
        "acumulam outros eventos.")

    # ---------------- 2 referencial
    D.h1("2 Referencial teórico")
    D.p("**Estudo de evento.** Segundo MacKinlay (1997), o retorno anormal (AR) é a diferença entre o retorno observado e o "
        "retorno normal previsto por um modelo estimado fora do evento. Com o modelo de mercado:")
    D.eq("R(i,t) = α(i) + β(i) · R(m,t) + ε(i,t)", 1)
    D.eq("AR(i,t) = R(i,t) − α̂(i) − β̂(i) · R(m,t);   CAR(i; τ1, τ2) = Σ AR(i,t), t = τ1 … τ2", 2)
    D.p("A variância do CAR inclui o erro de previsão dos parâmetros. O teste de Boehmer, Musumeci e Poulsen (1991), conhecido "
        "como BMP, padroniza o CAR de cada ativo e usa a dispersão entre os ativos, o que admite aumento de variância no evento. "
        "Quando todos os ativos têm o mesmo dia de evento, os retornos anormais são correlacionados e o BMP rejeita demais; "
        "Kolari e Pynnönen (2010) corrigem a estatística pela correlação média r̄ dos resíduos:")
    D.eq("t(KP) = t(BMP) · √[(1 − r̄) / (1 + (n − 1) · r̄)]", 3)
    D.p("Como várias carteiras são testadas ao mesmo tempo, os valores-p são ajustados pelo método de Holm (1979), que controla "
        "a probabilidade de ao menos um falso positivo na família de testes.")
    D.p("**Volatilidade condicional.** O modelo GJR-GARCH de Glosten, Jagannathan e Runkle (1993) permite que choques negativos "
        "aumentem a volatilidade mais do que choques positivos de mesmo tamanho (efeito alavancagem):")
    D.eq("σ²(t) = ω + (α + γ · I[ε(t−1) < 0]) · ε²(t−1) + β · σ²(t−1)", 4)
    D.p("A previsão de um passo à frente, feita só com informação até a véspera, permite medir o choque padronizado:")
    D.eq("z(t0) = r(t0) / σ̂(t0 | t0−1)", 5)
    D.p("Um z de −12 significa uma queda de 12 desvios condicionais. A persistência α + γ/2 + β indica a velocidade com que a "
        "volatilidade volta à média; a meia-vida do choque é ln(0,5) / ln(persistência). Os resíduos padronizados são avaliados "
        "pelo teste de Ljung e Box (1978).")
    D.p("**Canal de juros.** Ações cujo valor depende de fluxos de caixa longos ou de crédito, como construção, varejo e "
        "concessões reguladas, tendem a reagir a mudanças na taxa de desconto. O trabalho mede essa sensibilidade com uma "
        "regressão do retorno da ação sobre o retorno do Ibovespa e a variação do juro, com erros de Newey e West (1987). Como a "
        "taxa do Tesouro é cotada pela manhã e o retorno das ações vai de fechamento a fechamento, soma-se o efeito da variação "
        "do dia e do dia seguinte, ajuste proposto por Dimson (1979) para dados não sincronizados.")
    D.p("**Análise técnica sistemática.** Brock, Lakonishok e LeBaron (1992) testaram regras simples de médias móveis com "
        "regras fixadas de antemão e mostraram a importância de avaliá-las fora da amostra e contra uma referência. Seguindo "
        "essa linha, o trabalho avalia uma única regra, sem otimização, com custos e execução realistas.")

    # ---------------- 3 dados e método
    D.h1("3 Dados e método")
    D.h2("3.1 Fontes")
    fontes = [
        ["Ações (10): OHLC e volume", "B3 (COTAHIST)", "02/01/13 a 27/11/26", "10/12/2026"],
        ["Proventos e desdobramentos", "Yahoo Finance, conferido com B3 e MT5", "01/02/13 a 27/11/26", "10/12/2026"],
        ["Índices IBOV, IFNC, IMOB, SMLL, UTIL, ICON", "B3", "02/01/13 a 27/11/26", "10/12/2026"],
        ["CDI diário (SGS 12) e Selic meta (SGS 432)", "Banco Central do Brasil", "02/01/13 a 27/11/26", "10/12/2026"],
        ["Dólar PTAX (compra e venda)", "Banco Central do Brasil", "02/01/13 a 27/11/26", "10/12/2026"],
        ["Focus: IPCA, Selic, câmbio, primário", "Banco Central do Brasil", "anos eleitorais", "10/12/2026"],
        ["Prefixado 1, 2, 3 anos; IPCA+ 3, 5 anos", "Tesouro Nacional (Tesouro Direto)", "02/01/13 a 27/11/26", "10/12/2026"],
        ["DI1F27, F28, F29, F31, F33; dólar futuro", "B3, via MetaTrader 5 da corretora", "10/12/21 a 27/11/26", "10/12/2026"],
        ["S&P 500, VIX, Brent (controles)", "Yahoo Finance", "02/01/13 a 27/11/26", "10/12/2026"],
        ["Datas de balanços do 3º trimestre", "CVM (dados abertos) e imprensa", "2014, 2018, 2022, 2026", "19/11/2026"],
        ["Copom, FOMC, IPCA, IPCA-15, turnos", "BCB, Federal Reserve, IBGE, TSE", "2014, 2018, 2022, 2026", "19/11/2026"],
    ]
    D.tabela("Séries utilizadas", ["Série", "Fonte primária", "Período", "Data de coleta"], fontes,
             "Fonte: elaboração própria. Nota: URL, unidade e tratamento de cada arquivo em dados/metadados/fontes.csv.",
             [5.4, 4.6, 3.4, 2.6], num_dir=False)
    D.p("As dez ações formam dois grupos. O núcleo reúne PETR4 e BBAS3, sob controle estatal, e ITUB4 e VALE3, privadas, que "
        "servem de contraponto setorial. O grupo sensível a juros reúne construção (CYRE3, MRVE3), varejo (MGLU3, LREN3) e "
        "energia regulada (TAEE11, EGIE3). A escolha foi feita pelo mecanismo econômico e confirmada antes do ano eleitoral: "
        "de 2022 a 2025, uma alta de 100 pontos-base no DI de janeiro de 2029 esteve associada, além do movimento do Ibovespa, "
        "a quedas de 5,1% em CYRE3 e MRVE3, 5,8% em MGLU3, 3,2% em LREN3 e 1,2% em TAEE11 e EGIE3, e a altas de 1,5% em PETR4 "
        "e 3,1% em VALE3 (exportadoras, que ganham com o câmbio).")
    D.h2("3.2 Tratamento dos dados")
    D.p("Os preços das ações vêm exclusivamente da B3 (arquivo COTAHIST). O Yahoo Finance fornece apenas as datas e os valores "
        "de proventos e desdobramentos, usados para montar um fator de ajuste com a mesma convenção do Yahoo e do CRSP. O ajuste "
        "foi conferido ano a ano contra o preço ajustado do Yahoo (tolerância de 1 ponto percentual) e, de 2021 a 2026, contra "
        "as séries do MetaTrader 5, com retornos diários iguais em 96% a 100% dos pregões.")
    D.p("Oito divergências foram investigadas e corrigidas com evidência registrada: a bonificação do Itaú em 2013, cuja data o "
        "Yahoo aplica errado; dois proventos do Banco do Brasil ausentes no Yahoo (22/11/2023 e 22/02/2024); a bonificação da "
        "Cyrela em 2026; a troca de código de TBLE3 para EGIE3 em 2016; e as distribuições de ações da XP pelo Itaú (2021) e da "
        "LOG pela MRV (2018). Nos dois últimos casos não há preço ex-teórico, e o retorno do dia foi marcado como inválido e "
        "excluído das estimações. As quedas de 34% a 58% de CYRE3, MRVE3, MGLU3 e LREN3 em 26/10/2026 foram conferidas: "
        "retornos idênticos no MetaTrader 5 e nenhum evento corporativo na B3. São movimento de mercado.")
    D.p("A base passou por doze verificações automáticas (chaves únicas, consistência OHLC, cobertura frente ao calendário de "
        "pregões, séries do Banco Central, ausência de dados após o corte, tamanho das janelas de estimação, entre outras), "
        "sem pendências na versão final. Um manifesto com o hash SHA-256 de cada arquivo identifica a versão usada.")
    D.h2("3.3 Método")
    D.p("**Eventos.** Os oito turnos de 2014, 2018, 2022 e 2026, com t0 no primeiro pregão após a votação. O evento principal é "
        "o segundo turno de 2026 (t0 = 26/10/2026).")
    D.p("**Estudo de evento (N1).** Modelo de mercado (1) estimado por mínimos quadrados em [−160, −21], com o Ibovespa como "
        "referência. A família principal de testes são quatro carteiras de pesos iguais (construção, varejo, energia regulada e "
        "núcleo) na janela [0, +1], com correção de Holm. Cada carteira é testada pelo CAR padronizado pela variância de "
        "previsão do modelo (abordagem de carteira, que incorpora a correlação entre as ações dela). O BMP com o ajuste (3) é "
        "aplicado às dez ações juntas, porque exige corte transversal e não pode ser calculado com duas ações por carteira. "
        "O retorno do t0 é decomposto em gap de abertura e retorno intradiário: (1 + R) = (1 + R gap) × (1 + R intradiário).")
    D.p("**Risco (N2).** GJR-GARCH(1,1) com média constante e erros t de Student sobre retornos logarítmicos em porcentagem, "
        "estimado com os 750 pregões até t0−1. A especificação foi fixada antes e não foi comparada com alternativas. Para o "
        "ranking histórico, o mesmo modelo é estimado na amostra inteira e o |z| do t0 é comparado com o de todos os pregões.")
    D.p("**Comparação histórica (N3).** As mesmas medidas nos oito turnos, de forma descritiva: com quatro eleições, não se "
        "somam turnos como observações independentes.")
    D.p("**Canal de juros (N5).** Para 2026, o retorno de cada carteira no t0 é decomposto em uma parte de mercado (β × retorno "
        "do Ibovespa), uma parte de juros (sensibilidade × variação do DI1F29) e um resíduo, com betas de 2022 a 2025, sem "
        "reestimar com dados do evento. Para as quatro eleições, usa-se o Tesouro prefixado de 2 anos, com betas estimados em "
        "[t0−500, t0−21] e o ajuste de Dimson.")
    D.p("**Análise técnica (N4).** A regra fica comprada quando a média móvel de 20 pregões supera a de 50 e, caso contrário, "
        "aplica no CDI. O sinal é calculado no fechamento e executado na abertura seguinte, com custo de 0,05% por lado "
        "(sensibilidade em 0% e 0,10%). A comparação é com comprar e manter, de 2013 a 2026, dentro e fora das janelas "
        "[−20, +20] dos oito turnos. Também se descrevem a posição do preço frente às médias, o volume financeiro relativo "
        "(pregão ÷ média dos 20 anteriores) e o fechamento do gap em até cinco pregões.")
    D.p("**Eventos concorrentes.** Um calendário com Copom, FOMC, IPCA, IPCA-15 e balanços do terceiro trimestre identifica, "
        "para cada turno, o pregão afetado de cada evento. As janelas [0, +1] dos dois turnos de 2026 ficam livres desses "
        "eventos; em [0, +5] do segundo turno há a decisão do FOMC (t+2), o relatório de produção da Petrobras (t+3) e o "
        "balanço da Vale (t+4). No segundo turno de 2018, o balanço do Itaú saiu em t+1, dentro da janela principal.")

    # ---------------- 4 resultados
    D.h1("4 Resultados")
    D.h2("4.1 Estudo de evento em 2026")
    linhas = []
    for a in CART:
        for ev in ["2026 T1", "2026 T2"]:
            linhas.append([A.rotulo_ativo(a), ev.replace(" T", ", ") + "º turno",
                           br(c(ev, a, "CAR[0]") * 100, 1, True), br(c(ev, a, "CAR[0,+1]") * 100, 1, True),
                           br(c(ev, a, "t[0,+1]"), 2, True),
                           ("< 0,001" if c(ev, a, "p_holm[0,+1]") < 0.001 else br(c(ev, a, "p_holm[0,+1]"), 3)),
                           br(c(ev, a, "CAR[0,+5]") * 100, 1, True)])
    D.tabela("Retorno anormal acumulado (CAR) das carteiras nos turnos de 2026",
             ["Carteira", "Turno", "CAR [0] (%)", "CAR [0,+1] (%)", "t [0,+1]", "p de Holm", "CAR [0,+5] (%)"], linhas,
             "Fonte: elaboração própria com dados da B3. Nota: modelo de mercado estimado em [−160, −21]; p de Holm na família das "
             "4 carteiras em [0, +1], por turno.", [2.8, 2.4, 2.0, 2.3, 1.8, 2.2, 2.5])
    D.p(f"No segundo turno de 2026, as carteiras de construção e de varejo tiveram CAR de {br(c('2026 T2','cart_imobiliario','CAR[0,+1]')*100)}% e "
        f"{br(c('2026 T2','cart_varejo','CAR[0,+1]')*100)}% em [0, +1], além do que o Ibovespa explicaria, ambos com p de Holm abaixo de 0,001. "
        f"A carteira de energia regulada teve CAR positivo de {br(c('2026 T2','cart_utilities','CAR[0,+1]')*100)}% (p = "
        f"{br(c('2026 T2','cart_utilities','p_holm[0,+1]'),3)}): caiu menos que o mercado. O núcleo não se afastou do mercado "
        f"({br(c('2026 T2','cart_nucleo','CAR[0,+1]')*100)}%). No primeiro turno os sinais se inverteram, com significância apenas "
        "na carteira de energia regulada. Como o Ibovespa caiu 13,9% no t0, os CAR medem desempenho relativo, não o efeito total.")
    b = bmp[(bmp.evento == "2026 T2") & (bmp.janela == "[0,+1]")].iloc[0]
    D.p(f"No teste com as dez ações juntas, o BMP ajustado não rejeita a hipótese de CAR médio nulo (t = {br(b.t_BMP_KP,2)}, "
        f"p = {br(b.p_BMP_KP,2)}), porque os sinais das ações se compensam: VALE3 teve CAR positivo de "
        f"{br(c('2026 T2','VALE3','CAR[0,+1]')*100)}%, enquanto CYRE3 e MRVE3 ficaram perto de −23%. A heterogeneidade entre setores é o resultado "
        "central, e por isso a análise por carteira foi definida como principal.")
    linhas = []
    for a in C.ACOES:
        linhas.append([a, br(c("2026 T2", a, "beta"), 2), br(c("2026 T2", a, "r_t0") * 100, 1, True),
                       br(c("2026 T2", a, "gap_t0") * 100, 1, True), br(c("2026 T2", a, "intra_t0") * 100, 1, True),
                       br(c("2026 T2", a, "CAR[0,+1]") * 100, 1, True), br(zz("2026 T2", a), 1, True)])
    D.tabela("Ações individuais no 2º turno de 2026 (t0 = 26/10/2026)",
             ["Ação", "Beta", "Retorno t0 (%)", "Gap (%)", "Intradiário (%)", "CAR [0,+1] (%)", "z (GARCH)"], linhas,
             "Fonte: elaboração própria com dados da B3. Nota: (1 + retorno) = (1 + gap) × (1 + intradiário); resultados "
             "individuais são exploratórios.", [2.2, 1.8, 2.5, 2.2, 2.5, 2.6, 2.2])
    D.p("A decomposição mostra que quase todo o movimento ocorreu na abertura. Nas ações de construção e em MGLU3 o gap foi de "
        "cerca de −50%, e o intradiário recuperou parte em CYRE3 e MRVE3 (+10% a +15%), mas não em MGLU3 (−16,5%).")
    D.figura("Retorno anormal acumulado das carteiras, de t−1 a t+10, 2º turno de 2026", "f1_car_carteiras_2026.png",
             "Fonte: elaboração própria com dados da B3. Nota: modelo de mercado estimado em [−160, −21]; acumulado a partir de t−1.")
    D.p("Nos dez pregões seguintes, a carteira de varejo recuperou a maior parte do retorno anormal (CAR de −1,8% em t+10), e a "
        "de construção recuperou menos (−17,9%). A volatilidade diária das carteiras de construção e varejo em [+1, +10] foi "
        "menor que nos dez pregões anteriores (razões de 0,73 e 0,51), período que já incluía a reação ao primeiro turno.")

    D.h2("4.2 Choque padronizado (GJR-GARCH)")
    D.figura("Choque padronizado z no t0 de cada turno, índices e carteiras", "f2_z_garch_8_turnos.png",
             "Fonte: elaboração própria com dados da B3. Nota: GJR-GARCH(1,1) com erros t, 750 pregões até t0−1; z = retorno ÷ "
             "volatilidade prevista.")
    n_conv = int(z.convergiu.sum())
    D.p(f"Os {len(z)} modelos (20 séries × 8 turnos) convergiram, e todos têm persistência abaixo de 1. O teste de Ljung-Box com 10 "
        f"defasagens rejeita a ausência de autocorrelação a 5% em {int((z.LB10_p<.05).sum())} casos nos resíduos padronizados e em "
        f"{int((z.LB10_quad_p<.05).sum())} nos seus quadrados, proporção compatível com o nível do teste.")
    D.p(f"No segundo turno de 2026, o Ibovespa teve z = {br(zz('2026 T2','IBOV'))}, e as carteiras de construção e varejo, "
        f"{br(zz('2026 T2','cart_imobiliario'))} e {br(zz('2026 T2','cart_varejo'))}. Em 18 das 20 séries esse foi o maior |z| de todos "
        "os pregões de 2013 a 2026; as exceções são PETR4 (17º maior) e VALE3, que subiu com o dólar. O primeiro turno de 2026 "
        "também foi grande, com z de +5,5 a +9,4 nos índices e nas carteiras, exceto energia regulada.")

    D.h2("4.3 Comparação com 2014, 2018 e 2022")
    linhas = []
    for a in CART:
        linhas.append([A.rotulo_ativo(a)] + [br(c(ev, a, "CAR[0,+1]") * 100, 1, True) + ("*" if c(ev, a, "p_holm[0,+1]") < .05 else "")
                                              for ev in EV])
    linhas.append(["|z| mediano (20 séries)"] + [br(z[z.evento == ev].z.abs().median(), 1) for ev in EV])
    D.tabela("CAR [0, +1] das carteiras (%) e |z| mediano nos 8 turnos",
             ["", *[e.replace(" T", " ") + "º" for e in EV]], linhas,
             "Fonte: elaboração própria com dados da B3. Nota: * p de Holm < 0,05; 1º = primeiro turno, 2º = segundo turno.",
             [3.6] + [1.55] * 8)
    D.p("Nas eleições anteriores, os primeiros turnos tiveram choques positivos de 1,9 a 4,7 desvios condicionais no Ibovespa e nos "
        "índices setoriais, e os segundos turnos, de no máximo 2,1 desvios em valor absoluto. Os retornos anormais das carteiras foram menores "
        "que 6 pontos percentuais, com significância isolada na carteira núcleo (2014 e 2022). Em 2026, o |z| mediano foi de "
        f"{br(z[z.evento=='2026 T1'].z.abs().median())} no primeiro turno e {br(z[z.evento=='2026 T2'].z.abs().median())} no segundo, "
        "uma ordem de grandeza acima. A comparação é descritiva: com quatro eleições não há poder estatístico para um teste formal.")

    D.h2("4.4 Canal de juros")
    D.figura("Decomposição do retorno no t0 (26/10/2026): mercado, juros e parte não explicada", "f3_canal_juros_2026.png",
             "Fonte: elaboração própria com dados da B3 e do MetaTrader 5 (DI1F29, contrato da B3). Nota: betas estimados em 2022–2025.")
    linhas = []
    for med, rot in [("DI1F29", "DI1F29, betas 2022–2025"), ("Tesouro", "Tesouro 2 anos, betas pré-eleição")]:
        x = n5[(n5.evento == "2026 T2") & n5.medida_juros.str.startswith(med) & n5.ativo.isin(CART)].set_index("ativo")
        for a in CART:
            r = x.loc[a]
            linhas.append([A.rotulo_ativo(a), rot, br(r.retorno_obs_pct, 1, True), br(r.parte_mercado_pct, 1, True),
                           br(r.parte_juros_pct, 1, True), br(r.residuo_pct, 1, True)])
    D.tabela("Decomposição do retorno das carteiras em 26/10/2026 (pontos percentuais)",
             ["Carteira", "Medida de juros", "Observado", "Mercado", "Juros", "Não explicado"], linhas,
             "Fonte: elaboração própria com dados da B3, do Tesouro Nacional e do MetaTrader 5. Nota: DI1F29 +266 bp; Tesouro "
             "prefixado de 2 anos +201 bp de t0−1 a t0+1.", [2.6, 4.4, 2.2, 2.2, 2.2, 2.4])
    D.p("Com o DI, a parte de juros responde por −13,6 pontos na carteira de construção e −11,8 na de varejo, e o resíduo fica "
        "em −12,7 e −10,4 pontos, ou 29% e 23% do retorno observado. Nas carteiras de energia regulada e núcleo, mercado e juros "
        "explicam o retorno quase por inteiro (resíduo de cerca de 1 ponto). No núcleo a parte de juros é positiva, porque "
        "Petrobras e Vale historicamente sobem com o dólar quando os juros sobem. A medida pelo Tesouro, com betas estimados antes "
        "de cada eleição, leva à mesma conclusão. O resíduo nos setores mais sensíveis é compatível com uma reação maior do que a "
        "relação linear histórica captaria, mas o método não identifica sua causa.")

    D.h2("4.5 Análise técnica")
    D.figura("Ibovespa e médias móveis de 20 e 50 pregões, julho a novembro de 2026", "f5_ibov_medias_2026.png",
             "Fonte: elaboração própria com dados da B3 (fechamento do Ibovespa).")
    d26 = desc[desc.evento == "2026 T2"]
    D.p(f"Na véspera do segundo turno, {int(d26['mm20_acima_mm50_t-1'].sum())} das 10 ações tinham a média de 20 pregões acima da de "
        "50, ou seja, a regra estava comprada. O gap de 26/10 variou de −10% (TAEE11, EGIE3) a −50% (CYRE3, MRVE3, MGLU3); só "
        f"VALE3 abriu em alta. Em {int((~d26.gap_preenchido_ate_5.astype(bool)).sum())} das 10 ações o gap não foi preenchido em "
        f"cinco pregões. O volume financeiro foi de {br(d26.volume_relativo_t0.min(),1)} a {br(d26.volume_relativo_t0.max(),1)} vezes a "
        "média dos 20 pregões anteriores. No Ibovespa, a média de 20 pregões cruzou para baixo da de 50 em 10/11/2026.")
    D.figura("Carteira de 10 ações: regra de médias móveis × comprar e manter, 2013–2026", "f4_backtest_mm.png",
             "Fonte: elaboração própria com dados da B3 e do Banco Central (CDI). Nota: custo de 0,05% por lado; faixas cinzas "
             "nas janelas [−20, +20] dos 8 turnos.")
    linhas = []
    for per in ["total", "dentro [-20,+20]", "fora"]:
        for s, rot in [("estrategia", "Regra MM20 > MM50"), ("comprar_manter", "Comprar e manter")]:
            r = bt[(bt.periodo == per) & (bt.serie == s)].iloc[0]
            linhas.append([{"total": "2013–2026", "dentro [-20,+20]": "Dentro das janelas", "fora": "Fora das janelas"}[per], rot,
                           str(int(r.pregoes)), br(r.retorno_anual_pct, 1, True), br(r.vol_anual_pct, 1),
                           br(r.sharpe_cdi, 2, True), br(r.max_drawdown_pct, 1)])
    D.tabela("Desempenho da regra de médias móveis e de comprar e manter, carteira de 10 ações",
             ["Período", "Série", "Pregões", "Retorno anual (%)", "Volat. anual (%)", "Sharpe (CDI)", "Queda máx. (%)"], linhas,
             "Fonte: elaboração própria com dados da B3 e do Banco Central. Nota: custo de 0,05% por lado; sinal no fechamento e "
             "execução na abertura seguinte.", [2.8, 3.2, 1.6, 2.2, 2.1, 2.0, 2.1])
    s0 = btr[(btr.serie == "estrategia")].groupby("custo_por_lado_pct").sharpe_cdi.mean()
    D.p("No período completo, a regra teve Sharpe sobre o CDI ligeiramente maior que comprar e manter (0,36 contra 0,33) e "
        "queda máxima menor (−31% contra −46%), porque saiu das ações nas quedas longas de 2015 e 2020. Dentro das janelas "
        "eleitorais, as duas séries ficaram abaixo do CDI, e a regra teve desempenho pior que fora delas. Por ação, a média do "
        f"Sharpe da regra varia pouco com o custo ({br(s0.loc[0.0],2)} sem custo; {br(s0.loc[0.1],2)} com 0,10% por lado), com "
        "cerca de 38 operações por ação em 14 anos. Uma regra baseada em fechamentos não protege contra um gap de fim de "
        "semana: ela só reage depois dele. O período posterior a 2026 é curto e não valida nenhuma estratégia.")

    # ---------------- 5 perspectivas
    D.h1("5 Perspectivas condicionais")
    D.p("O trabalho não faz previsão de preço nem de direção. As perspectivas abaixo são consequências dos modelos estimados, "
        "válidas apenas sob as premissas indicadas.")
    D.figura("Volatilidade anual prevista pelo GJR-GARCH para os 20 pregões após 27/11/2026", "f6_cone_volatilidade.png",
             "Fonte: elaboração própria com dados da B3. Nota: modelo estimado de 2013 a 27/11/2026.")
    cib = cone[cone.ativo == "IBOV"]
    pers = rk[(rk.evento == "2026 T2") & (rk.ativo == "IBOV")].iloc[0]
    linhas = [
        ["A: volatilidade decai como no histórico",
         f"Parâmetros do GJR-GARCH de 2013–2026; persistência do Ibovespa de {br(pers.persistencia_amostra,3)} e sem novos choques",
         f"Volatilidade do Ibovespa de {br(cib.sigma_anual_pct.iloc[0],0)}% para {br(cib.sigma_anual_pct.iloc[-1],0)}% ao ano em 20 pregões "
         f"(meia-vida de {br(pers.meia_vida_amostra,0)} pregões), contra 18% em jan–set/2026",
         "Volatilidade realizada diária e VIX; comparar com o modelo a cada semana"],
        ["B: juros futuros devolvem 100 bp",
         "DI1F29 cai 100 bp; sensibilidades de 2022–2025 válidas; Ibovespa estável",
         "Retorno além do mercado de cerca de +5,1% em construção, +4,5% em varejo, +1,2% em energia regulada e −1,0% no núcleo",
         "DI1F29 (B3) e IMOB, ICON e UTIL"],
        ["C: novo choque de mesma magnitude",
         "Volatilidade condicional no nível atual e choque de z ≈ −12 no Ibovespa",
         f"Queda diária da ordem de 12 × {br(cib.sigma_diaria_pct.iloc[0],1)}% ≈ {br(12*cib.sigma_diaria_pct.iloc[0],0)}% no Ibovespa; "
         "cenário de estresse, não previsão",
         "Datas de eventos com informação concentrada (Copom, divulgação fiscal)"],
    ]
    D.tabela("Cenários condicionais", ["Cenário", "Premissas", "Resultado do modelo", "O que acompanhar"], linhas,
             "Fonte: elaboração própria a partir dos modelos estimados. Nota: o cenário B usa as sensibilidades médias de cada "
             "carteira (efeito de +100 bp com sinal trocado); sinais e magnitudes dependem da estabilidade dessas sensibilidades.",
             [3.2, 4.4, 5.0, 3.4], num_dir=False)
    D.p("A alta persistência estimada implica que choques de volatilidade se dissipam devagar: mesmo no cenário A, a volatilidade "
        "do Ibovespa permanece acima da média do ano por mais de um mês de pregões. O cenário B ilustra a direção dos setores "
        "sensíveis caso a curva de juros devolva parte da alta, mas o resíduo de 23% a 29% observado em 26/10 indica que a "
        "relação linear pode não ser simétrica.")

    # ---------------- 6 limitações
    D.h1("6 Limitações")
    for t in [
        "**Associação, não causalidade.** O estudo mede a reação dos preços a um evento datado; outros fatos do mesmo pregão não "
        "são separados do resultado eleitoral.",
        "**Mercado também afetado.** O Ibovespa contém as ações estudadas e reagiu ao evento, então o CAR mede desempenho relativo.",
        "**Poucas eleições.** Quatro eleições e oito turnos não permitem teste formal da diferença entre 2026 e o histórico.",
        "**Teste por carteira.** O CAR padronizado por carteira não admite aumento de variância no evento, ao contrário do BMP; o "
        "resultado das carteiras de construção e varejo é robusto a isso pela magnitude (t de −6,2 e −4,0), mas o de energia "
        "regulada (t de +2,7) é mais sensível.",
        "**Fontes e horários.** O DI do MetaTrader 5 é o último negócio, não o ajuste da B3; a taxa do Tesouro é da manhã, o que "
        "exige o ajuste de Dimson. A janela de dados do MetaTrader 5 começa em dezembro de 2021.",
        "**Linearidade do canal de juros.** As sensibilidades vêm de variações diárias pequenas; um choque de 266 bp está fora da "
        "faixa usada na estimação.",
        "**Escopo.** Não foram usados opções, CDS ou dados intradiários. Os modelos opcionais previstos (regimes de Markov, "
        "correlação e PCA, expectativas Focus como contexto e controle externo pelo S&P 500) foram excluídos pela antecipação do prazo.",
    ]:
        D.item(t)

    # ---------------- 7 considerações
    D.h1("7 Considerações finais")
    D.p("Sim: o segundo turno de 2026 foi associado a um choque anormal de retorno e de volatilidade, e diferente do observado nas "
        "eleições de 2014, 2018 e 2022. O Ibovespa caiu 13,9% no primeiro pregão após a votação, um choque de −12,2 desvios "
        "condicionais, o maior da série iniciada em 2013 em 18 das 20 séries analisadas. Nos segundos turnos anteriores, o choque "
        "mediano ficou entre 0,8 e 1,4 desvio.")
    D.p("A reação foi heterogênea entre setores. As carteiras de construção e de varejo caíram 23,1% e 15,3% além do mercado em "
        "dois pregões; a de energia regulada caiu menos que o mercado (+4,3%); e o núcleo acompanhou o índice. O canal de juros, "
        "medido antes da eleição, explica parte dessa diferença, com o DI de janeiro de 2029 em alta de 266 pontos-base, mas "
        "de 23% a 29% da queda de construção e varejo ficou sem explicação pelo modelo linear.")
    D.p("Na análise técnica, uma regra fixa de médias móveis reduziu a queda máxima no longo prazo, mas não protegeu contra o gap "
        "de abertura de 26/10, quando estava comprada em 9 das 10 ações. Dentro das janelas eleitorais, rendeu menos que o CDI.")

    # ---------------- 8 registro
    D.h1("8 Registro do seminário")
    D.p("Seminário realizado em 10/12/2026 (data antecipada pela coordenação). [Preencher após o seminário com as perguntas do "
        "público, as respostas e as correções feitas.]")
    D.tabela("Perguntas e comentários recebidos no seminário", ["Nº", "Pergunta ou comentário recebido", "Resposta do grupo ou encaminhamento"],
             [["1", "[...]", "[...]"], ["2", "[...]", "[...]"], ["3", "[...]", "[...]"]],
             "Fonte: registro do grupo no seminário.", [1.2, 7.4, 7.4], num_dir=False)
    D.p("Comentários da coordenação e correções feitas após o seminário: [...]")

    # ---------------- 9 orientações
    D.h1("9 Orientações para as próximas edições")
    D.tabela("Orientações para quem continuar o trabalho", ["Tema", "Orientação"], [
        ["Séries a atualizar", "Rodar src/01_coletar.py e src/02_tratar_validar.py com a nova data de corte (uma vez por edição); "
                               "DI e dólar futuro com src/01b_coletar_mt5.py em um terminal MetaTrader 5 aberto"],
        ["Código reutilizável", "src/05_estudo_evento.py (modelo de mercado, CAR, BMP-KP, Holm), src/06_garch.py (GJR-GARCH, z, "
                                "cone), src/07_tecnica.py (backtest com execução na abertura), src/08_figuras.py (figuras com fonte)"],
        ["Armadilhas encontradas", "Fechamentos do Yahoo divergem da B3 em pregões isolados; proventos ausentes ou com data errada "
                                   "no Yahoo; cisões sem preço ex-teórico; terminal MT5 que devolve histórico incompleto antes "
                                   "de sincronizar; o MT5 só guarda contratos não vencidos"],
        ["O que faríamos diferente", "Começar a análise antes da data de corte, com a base provisória; definir os opcionais e "
                                     "seus responsáveis logo no início; prever um teste de carteira robusto a variância no evento"],
        ["Pergunta sugerida", "A reação não explicada pelo canal de juros em construção e varejo se repete em outros eventos de "
                              "juros (decisões do Copom com surpresa)? Usar dados intradiários e o ajuste oficial do DI"],
    ], "Fonte: elaboração própria.", [4.0, 12.0], num_dir=False)

    # ---------------- referências
    D.h1("Referências")
    refs = [
        "B3. **Séries históricas de cotações (COTAHIST)**. São Paulo, 2026. Disponível em: https://www.b3.com.br. Acesso em: 10 dez. 2026.",
        "BANCO CENTRAL DO BRASIL. **Sistema Gerenciador de Séries Temporais (SGS)**: séries 12 e 432. Brasília, 2026. Disponível em: "
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados. Acesso em: 10 dez. 2026.",
        "BANCO CENTRAL DO BRASIL. **Cotações e boletins (PTAX) e Sistema de Expectativas de Mercado (Focus)**. Brasília, 2026. "
        "Disponível em: https://olinda.bcb.gov.br. Acesso em: 10 dez. 2026.",
        "BOEHMER, E.; MUSUMECI, J.; POULSEN, A. B. Event-study methodology under conditions of event-induced variance. "
        "**Journal of Financial Economics**, [s. l.], v. 30, n. 2, p. 253-272, 1991.",
        "BROCK, W.; LAKONISHOK, J.; LEBARON, B. Simple technical trading rules and the stochastic properties of stock returns. "
        "**Journal of Finance**, [s. l.], v. 47, n. 5, p. 1731-1764, 1992.",
        "COMISSÃO DE VALORES MOBILIÁRIOS. **Dados abertos: formulário ITR**. Rio de Janeiro, 2026. Disponível em: "
        "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/. Acesso em: 19 nov. 2026.",
        "DIMSON, E. Risk measurement when shares are subject to infrequent trading. **Journal of Financial Economics**, [s. l.], "
        "v. 7, n. 2, p. 197-226, 1979.",
        "GLOSTEN, L. R.; JAGANNATHAN, R.; RUNKLE, D. E. On the relation between the expected value and the volatility of the "
        "nominal excess return on stocks. **Journal of Finance**, [s. l.], v. 48, n. 5, p. 1779-1801, 1993.",
        "HOLM, S. A simple sequentially rejective multiple test procedure. **Scandinavian Journal of Statistics**, [s. l.], "
        "v. 6, n. 2, p. 65-70, 1979.",
        "KOLARI, J. W.; PYNNÖNEN, S. Event study testing with cross-sectional correlation of abnormal returns. "
        "**Review of Financial Studies**, [s. l.], v. 23, n. 11, p. 3996-4025, 2010.",
        "LJUNG, G. M.; BOX, G. E. P. On a measure of lack of fit in time series models. **Biometrika**, [s. l.], v. 65, n. 2, "
        "p. 297-303, 1978.",
        "MACKINLAY, A. C. Event studies in economics and finance. **Journal of Economic Literature**, [s. l.], v. 35, n. 1, "
        "p. 13-39, 1997.",
        "NEWEY, W. K.; WEST, K. D. A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance "
        "matrix. **Econometrica**, [s. l.], v. 55, n. 3, p. 703-708, 1987.",
        "TESOURO NACIONAL. **Taxas dos títulos ofertados pelo Tesouro Direto**. Brasília, 2026. Disponível em: "
        "https://www.tesourotransparente.gov.br. Acesso em: 10 dez. 2026.",
    ]
    for r in refs:
        par = D.d.add_paragraph()
        par.paragraph_format.space_after = Pt(10)
        par.paragraph_format.line_spacing = 1.0
        D._runs(par, r)

    # ---------------- apêndices
    D.h1("Apêndice A: Dicionário de dados")
    linhas = [[r.arquivo, r.campo, r.descricao, "" if pd.isna(r.unidade) else str(r.unidade)] for r in dic.itertuples()]
    D.tabela("Campos dos arquivos tratados (dados/tratados/)", ["Arquivo", "Campo", "Descrição", "Unidade"], linhas,
             "Fonte: dados/metadados/dicionario_dados.csv. Nota: frequência diária (pregões da B3), salvo o Focus (semanal a diária).",
             [3.6, 3.6, 6.4, 2.4], num_dir=False)
    D.h1("Apêndice B: Código e planilhas")
    D.p("Todo o código e os dados tratados estão no repositório github.com/marcosouzaquant/seminario-finlab-2026. Os arquivos "
        "COTAHIST da B3 (cerca de 500 MB) ficam fora do repositório e são baixados de novo pelo script de coleta. Ambiente "
        "testado: Windows 11, Python 3.13, com as versões fixadas em requirements.txt (pandas 3.1, numpy 2.5, statsmodels 0.15, "
        "arch 9.0, scipy 1.18, matplotlib 3.11).", alinhar=WD_ALIGN_PARAGRAPH.LEFT)
    D.tabela("Passo a passo para reproduzir do zero", ["Passo", "Comando", "O que faz"], [
        ["1", "py -3.13 -m venv .venv; .venv/Scripts/python -m pip install -r requirements.txt", "Cria o ambiente"],
        ["2", "src/01_coletar.py --fim 2026-11-27", "Baixa os dados brutos (B3, BCB, Tesouro, CVM, Yahoo)"],
        ["3", "src/01b_coletar_mt5.py (opcional)", "DI e dólar futuro pelo MetaTrader 5; os CSV já estão no repositório"],
        ["4", "src/02_tratar_validar.py --corte 2026-11-27", "Gera dados/tratados/ e o relatório de validação"],
        ["5", "src/04_sensibilidade_juros.py", "Sensibilidade a juros antes de cada eleição"],
        ["6", "src/05_estudo_evento.py", "Estudo de evento, BMP-KP, Holm e canal de juros"],
        ["7", "src/06_garch.py", "GJR-GARCH, choque z, ranking e cone de volatilidade"],
        ["8", "src/07_tecnica.py", "Médias móveis, volume, gaps e backtest"],
        ["9", "src/08_figuras.py; src/09_legado.py", "Figuras e este documento"],
    ], "Fonte: elaboração própria. Nota: no Windows, definir PYTHONIOENCODING=utf-8 se o console acusar erro de codificação.",
             [1.4, 7.4, 7.2], num_dir=False)
    D.h1("Apêndice C: Ficha de conformidade técnica")
    D.p("[Inserir a ficha assinada pelo grupo.]")
    D.h1("Apêndice D: Material de divulgação publicado")
    D.p("Peças entregues à coordenação em 10/12/2026 para aprovação: carrossel de 7 cards, post para LinkedIn, legenda do "
        "carrossel e nota interna (arquivos FinLab_SCEF_divulgacao_AnaliseQuantitativaTecnica). [Após a publicação pela equipe do "
        "FinLab, inserir cópia das peças com canal e data.]")
    D.salvar()


if __name__ == "__main__":
    main()
