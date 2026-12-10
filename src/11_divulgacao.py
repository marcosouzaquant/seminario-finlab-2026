"""Material de divulgação: carrossel (template PowerPoint do FinLab) e textos (modelo Word do FinLab).

Uso:  .venv/Scripts/python src/11_divulgacao.py
Saídas em entregas/ (fora do git): nada é publicado sem aprovação da coordenação.
Regras: um número por card, com fonte e data; título até 8 palavras; texto até 30 palavras;
sem nomes, cores ou símbolos de candidatos e partidos; aviso padrão; texto alternativo.
"""
from __future__ import annotations

import re

import docx
from docx.shared import Pt
from pptx import Presentation

import comum as C

ORI = C.RAIZ / "orientacoes"
OUT = C.RAIZ / "entregas"
AVISO = "Conteúdo educativo produzido pelo FinLab (PUC Minas). Não é recomendação de investimento e não expressa posição política."

# --------------------------------------------------------------------------- carrossel
CARDS = {
    # slide do template (1 a 9) -> {nome ou texto atual da forma: novo texto (lista = um item por parágrafo)}
    2: {"[Área de estudo]": "Análise Quantitativa",
        "titulo": "Quão fora do comum foi 26 de outubro?",
        "subtitulo": "A bolsa no primeiro pregão após o segundo turno de 2026"},
    3: {"titulo": "O Ibovespa caiu 13,9% em um pregão",
        "numero": "−13,9%",
        "texto": "Em 26/10/2026, primeiro pregão após o segundo turno, o Ibovespa fechou em 176.608 pontos. "
                 "No pregão anterior, estava em 205.083 pontos.",
        "fonte": "Fonte: B3, índice Ibovespa, 23/10 e 26/10/2026"},
    4: {"titulo": "Comparar com o risco esperado",
        "texto": "Cada ação tem uma oscilação típica. Um modelo estima quanto o preço deve oscilar no dia seguinte. "
                 "Comparar a variação real com essa estimativa mostra se o dia foi raro.",
        "[Termo técnico]": "Volatilidade condicional",
        "[Definição em uma frase, usando o glossário do modelo de divulgação]":
            "É quanto se espera que um preço suba e desça no próximo dia, calculado com o que se sabe até hoje."},
    5: {"[O NÚMERO QUE IMPORTA]": "O NÚMERO QUE IMPORTA",
        "numero": "12 vezes",
        "texto": "Em 26/10/2026, a queda do Ibovespa foi 12 vezes a oscilação diária esperada na véspera. "
                 "Nos segundos turnos de 2014, 2018 e 2022, ficou entre 0,8 e 1,4 vez.",
        "[valor A]": "1,4", "[antes]": "2014 a 2022 (maior)",
        "[valor B]": "12,2", "[depois]": "2026",
        "fonte": "Fonte: cálculo do FinLab com dados da B3 (modelo GJR-GARCH)"},
    6: {"titulo": "Setores ligados a juros caíram mais",
        "texto": "Construção e varejo dependem de crédito e reagem aos juros. Em dois pregões, essas ações caíram "
                 "de 15 a 23 pontos percentuais a mais que o Ibovespa.",
        "[A ideia central em uma frase, para quem só ler este card]":
            "Um mesmo evento afeta setores de formas diferentes; a média do índice esconde essa diferença.",
        "fonte": "Fonte: cálculo do FinLab com dados da B3, 26 e 27/10/2026"},
    7: {"titulo": "Juros futuros, volatilidade e inflação",
        "[dd/mm]#1": "diário", "[Indicador ou evento 1] / [por que importa]": ["DI futuro (B3)", "Mostra os juros esperados; ajuda a explicar a queda dos setores ligados a crédito"],
        "[dd/mm]#2": "diário", "[Indicador ou evento 2] / [por que importa]": ["Volatilidade do Ibovespa", "Indica se o mercado voltou ao ritmo habitual"],
        "[frequência]": "mensal", "[Indicador ou evento 3] / [por que importa]": ["IPCA (IBGE)", "A inflação orienta as decisões sobre a Selic"],
        "fonte": "Fonte: B3; IBGE"},
    8: {"Grupo de Estudos de [Área]": "Grupo de Estudos de Análise Quantitativa e Análise Técnica",
        "[Convite: o documento de legado está no arquivo do FinLab, ou acompanhe os próximos conteúdos]":
            "O documento de legado, com dados e código, está no arquivo do FinLab. Acompanhe os próximos conteúdos."},
}

ALT = {
    1: "Card 1 de 7, fundo preto com detalhes amarelos. Etiqueta: Análise Quantitativa. Título: Quão fora do comum foi 26 de "
       "outubro? Subtítulo: a bolsa no primeiro pregão após o segundo turno de 2026. Logotipo do FinLab.",
    2: "Card 2 de 7, fundo branco. Título: O Ibovespa caiu 13,9% em um pregão. Número em destaque: −13,9%. Texto: em 26/10/2026 "
       "o Ibovespa fechou em 176.608 pontos, ante 205.083 no pregão anterior. Fonte: B3.",
    3: "Card 3 de 7, fundo amarelo. Título: Comparar com o risco esperado. Explica que um modelo estima a oscilação esperada "
       "de cada dia. Quadro com o termo volatilidade condicional e sua definição.",
    4: "Card 4 de 7, fundo grafite. Número em destaque: 12 vezes. Duas barras comparam o choque do Ibovespa: 1,4 no maior caso "
       "entre 2014 e 2022 e 12,2 em 2026. Fonte: cálculo do FinLab com dados da B3.",
    5: "Card 5 de 7, fundo branco. Título: Setores ligados a juros caíram mais. Texto: construção e varejo caíram de 15 a 23 "
       "pontos percentuais a mais que o Ibovespa em dois pregões. Frase em destaque sobre diferenças entre setores.",
    6: "Card 6 de 7, fundo branco. Linha do tempo com três indicadores a acompanhar: DI futuro (diário), volatilidade do "
       "Ibovespa (diário) e IPCA (mensal).",
    7: "Card 7 de 7, fundo preto. Logotipo do FinLab, nome do grupo de estudos, convite para o documento de legado e aviso: "
       "conteúdo educativo, não é recomendação de investimento e não expressa posição política.",
}


def trocar_texto(shape, novo) -> None:
    linhas = novo if isinstance(novo, list) else [novo]
    tf = shape.text_frame
    pars = tf.paragraphs
    for i, par in enumerate(pars):
        txt = linhas[i] if i < len(linhas) else ""
        if par.runs:
            par.runs[0].text = txt
            for r in par.runs[1:]:
                r._r.getparent().remove(r._r)
        elif txt:
            par.add_run().text = txt


def carrossel() -> None:
    prs = Presentation(str(ORI / "FinLab_SCEF_Template_DivulgacaoXX.pptx"))
    for n, trocas in CARDS.items():
        s = prs.slides[n - 1]
        usados = {}
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            atual = sh.text_frame.text.replace("\n", " / ").replace("\x0b", " / ")
            chave = None
            if sh.name in trocas:
                chave = sh.name
            elif atual in trocas:
                chave = atual
            else:
                usados[atual] = usados.get(atual, 0) + 1
                k = f"{atual}#{usados[atual]}"
                chave = k if k in trocas else None
            if chave:
                trocar_texto(sh, trocas[chave])
        # barras do card 4 (slide 5): alturas proporcionais ao |z|, base comum
        if n == 5:
            barras = [sh for sh in s.shapes if sh.name == "barra"]
            rot = {sh.text_frame.text: sh for sh in s.shapes if sh.has_text_frame}
            base = barras[0].top + barras[0].height
            hmax = 2011680
            for barra, val, lab in [(barras[0], 1.35, "1,4"), (barras[1], 12.15, "12,2")]:
                barra.height = int(hmax * val / 12.15)
                barra.top = base - barra.height
                rot[lab].top = barra.top - 411480
    # remove o slide de instruções (1) e o checklist (9)
    lista = prs.slides._sldIdLst
    ids = list(lista)
    for el in (ids[8], ids[0]):
        prs.part.drop_rel(el.rId)
        lista.remove(el)
    # texto alternativo nas imagens e títulos dos slides (descr)
    for i, s in enumerate(prs.slides, 1):
        for sh in s.shapes:
            if sh.shape_type == 13:
                sh._element.nvPicPr.cNvPr.set("descr", "Logotipo do FinLab, Laboratório de Economia Financeira da PUC Minas")
    destino = OUT / "FinLab_SCEF_divulgacao_AnaliseQuantitativaTecnica_carrossel.pptx"
    prs.save(str(destino))
    print(destino)
    # checagem de limites
    for n, t in CARDS.items():
        for k, v in t.items():
            if k in ("titulo",):
                assert len(v.split()) <= 8, (n, v)
            if k == "texto":
                assert len(v.split()) <= 30, (n, len(v.split()), v)


# --------------------------------------------------------------------------- textos
LINKEDIN = (
    "Em 26/10/2026, primeiro pregão após o segundo turno das eleições presidenciais, o Ibovespa caiu 13,9% (B3).\n\n"
    "Quão fora do comum foi esse dia? O Grupo de Estudos de Análise Quantitativa e Análise Técnica do FinLab comparou a "
    "variação com o risco que um modelo estatístico (GJR-GARCH) esperava na véspera. A queda equivaleu a 12 vezes a "
    "oscilação diária esperada, o maior choque desde 2013. Nos segundos turnos de 2014, 2018 e 2022, a mesma medida "
    "ficou entre 0,8 e 1,4.\n\n"
    "O efeito não foi igual entre setores. Construção e varejo, que dependem de crédito, caíram de 15 a 23 pontos "
    "percentuais além do Ibovespa em dois pregões. A alta dos juros futuros explica parte dessa diferença. Energia "
    "regulada caiu menos que o índice.\n\n"
    "O que acompanhar: juros futuros (B3), volatilidade do Ibovespa e IPCA (IBGE).\n\n"
    "Grupo de Estudos de Análise Quantitativa e Análise Técnica, FinLab (PUC Minas), sob coordenação da Prof.ª Dr.ª Paola "
    "Faria Lucas de Souza. [Nomes dos integrantes]\n\n" + AVISO
)
LEGENDA = (
    "Em 26/10/2026, primeiro pregão após o segundo turno, o Ibovespa caiu 13,9%. Para saber se esse dia foi raro, o "
    "Grupo de Estudos de Análise Quantitativa e Análise Técnica comparou a queda com a oscilação que um modelo "
    "estatístico esperava na véspera: foi 12 vezes maior, o maior choque desde 2013. Construção e varejo, setores que "
    "dependem de crédito, caíram mais que o índice. Dados: B3. " + AVISO
)
HASHTAGS = "#FinLab #PUCMinas #EducaçãoFinanceira #MercadoFinanceiro #Economia"
NOTA = {
    "Título": "Quão fora do comum foi o pregão de 26 de outubro?",
    "O que o grupo estudou": "Se o primeiro pregão após cada turno das eleições de 2026 teve variações de preço e de risco "
                             "fora do padrão, em comparação com as eleições de 2014, 2018 e 2022.",
    "O que encontrou": "Em 26/10/2026, o Ibovespa caiu 13,9%, o equivalente a 12 vezes a oscilação diária esperada na véspera "
                       "e o maior choque desde 2013. Construção e varejo caíram de 15 a 23 pontos percentuais além do "
                       "índice em dois pregões; a alta dos juros futuros explica parte disso. Uma regra de médias móveis não "
                       "evitou a perda na abertura do pregão.",
    "Como foi feito": "Preços diários oficiais da B3 de 2013 a 27/11/2026, com estudo de evento, modelo de volatilidade "
                      "GJR-GARCH e teste de uma regra técnica fixada antes da análise.",
    "Onde consultar": "Documento de legado do grupo, disponível no arquivo do FinLab; dados e código no repositório do grupo.",
    "Aviso": AVISO,
}
CHECKLIST = [
    "Cada número tem fonte e data, conferidas na série oficial.",
    "Não há nomes, imagens, cores ou símbolos de candidatos e partidos.",
    "Não há palavras de tom emocional nem emojis sobre o resultado.",
    "Os termos técnicos foram explicados.",
    "Não há recomendação de investimento e o aviso padrão está presente.",
    "As imagens têm texto alternativo e contraste adequado.",
    "A identidade visual do FinLab foi aplicada.",
    "Revisado pelos monitores do FinLab e aprovado pela coordenação.",
]


def textos() -> None:
    assert len(LINKEDIN) <= 1300, len(LINKEDIN)
    assert len(LEGENDA.split()) <= 150
    assert len(" ".join(NOTA.values()).split()) <= 250
    d = docx.Document(str(ORI / "FinLab_SCEF_Modelo_Material_de_DivulgacaoXX.docx"))
    body = d.element.body
    for el in list(body):
        if not el.tag.endswith("sectPr"):
            body.remove(el)

    def par(texto, estilo=None, negrito=False):
        p = d.add_paragraph(style=estilo)
        r = p.add_run(texto); r.bold = negrito
        return p

    def tabela(linhas, cab=None):
        t = d.add_table(rows=0, cols=len(linhas[0]))
        t.style = d.tables[0].style if d.tables else None
        for i, l in enumerate(([cab] if cab else []) + linhas):
            cells = t.add_row().cells
            for j, v in enumerate(l):
                cells[j].text = v
                for r in cells[j].paragraphs[0].runs:
                    r.font.size = Pt(10)
                    r.bold = bool(cab) and i == 0
        tbl = t._tbl
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        b = OxmlElement("w:tblBorders")
        for lado in ["top", "left", "bottom", "right", "insideH", "insideV"]:
            e = OxmlElement(f"w:{lado}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "808080")
            b.append(e)
        tbl.tblPr.append(b)
        d.add_paragraph()

    par("I Seminário FinLab Contexto Econômico-Financeiro · Edição 2026/2", negrito=True)
    par("Material de divulgação · Grupo de Estudos de Análise Quantitativa e Análise Técnica", negrito=True)
    par("Versão para aprovação da coordenação, 10/12/2026. Nada é publicado sem aprovação; a publicação é feita pela equipe do FinLab.")
    d.add_paragraph("Peça 1: carrossel para Instagram (público externo)", style="Heading 1")
    par("Arquivo: FinLab_SCEF_divulgacao_AnaliseQuantitativaTecnica_carrossel.pptx (7 cards, template do FinLab).")
    linhas = []
    nomes = {2: "1. Capa", 3: "2. O fato", 4: "3. O mecanismo", 5: "4. O número que importa", 6: "5. O que significa",
             7: "6. O que acompanhar", 8: "7. Assinatura"}
    for n, t in CARDS.items():
        titulo = t.get("titulo") or t.get("numero") or t.get("Grupo de Estudos de [Área]", "")
        texto = t.get("texto") or t.get("subtitulo") or next((v for k, v in t.items() if k.startswith("[Convite")), "")
        fonte = t.get("fonte", "Não se aplica").replace("Fonte: ", "")
        linhas.append([nomes[n], titulo, texto if isinstance(texto, str) else " ".join(texto), fonte])
    tabela(linhas, ["Card", "Título", "Texto", "Fonte"])
    par("Legenda (até 150 palavras):", negrito=True)
    par(LEGENDA)
    par(f"Hashtags: {HASHTAGS}")
    par("Texto alternativo das imagens:", negrito=True)
    for i, t in ALT.items():
        par(t, "List Paragraph")
    d.add_paragraph("Peça 2: post para LinkedIn (público externo)", style="Heading 1")
    par(f"{len(LINKEDIN)} caracteres (limite: 1.300).")
    for bloco in LINKEDIN.split("\n\n"):
        par(bloco)
    d.add_paragraph("Peça 3: nota interna (público interno)", style="Heading 1")
    tabela([[k, v] for k, v in NOTA.items()])
    d.add_paragraph("Checklist de aprovação", style="Heading 1")
    tabela([["☐", c] for c in CHECKLIST])
    par("Conferência dos números: Ibovespa 205.083 pontos em 23/10/2026 e 176.608 em 26/10/2026 (B3); choque padronizado "
        "z = −12,2 (GJR-GARCH, 750 pregões até 23/10/2026); |z| do Ibovespa nos segundos turnos de 2014, 2018 e 2022: 1,2; "
        "1,4; 0,8; CAR [0, +1] das carteiras de construção e varejo: −23,1% e −15,3%. Arquivos em resultados/tabelas/ do "
        "repositório do grupo.")
    destino = OUT / "FinLab_SCEF_divulgacao_AnaliseQuantitativaTecnica_textos.docx"
    d.save(str(destino))
    print(destino)
    print("LinkedIn:", len(LINKEDIN), "caracteres | legenda:", len(LEGENDA.split()), "palavras | nota:",
          len(" ".join(NOTA.values()).split()), "palavras")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    carrossel()
    textos()
