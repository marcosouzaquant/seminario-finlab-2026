"""Converte o deck do seminário (slides HTML do artifact) em um PowerPoint editável, 16:9.

Uso:  .venv/Scripts/python src/12_slides_pptx.py <pasta com project/deck.json>
Saída: entregas/Seminario_FinLab_AnaliseQuantitativaTecnica_slides.pptx
Escala: 1 px do slide HTML (1920×1080) = 6350 EMU; fonte em pt = px / 2.
As figuras vêm de resultados/figuras/ (as mesmas enviadas ao deck); as notas de fala vêm de <aside>.
"""
from __future__ import annotations

import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

import comum as C

PX = 6350
W, H = 1920, 1080
M = 128
FIGS = {"dfe2312314be63ac6fff1a2f5edea5bd": "f1_car_carteiras_2026.png",
        "417ef1f71d3c5987153eafafd1ab8411": "f2_z_garch_8_turnos.png",
        "df9efb9f7b9669c64aa1a48a28bd3c0e": "f3_canal_juros_2026.png",
        "1b30b4e1c198180a5046d022d8decccb": "f4_backtest_mm.png",
        "58f69fd1efb40edd63164a0d826af1d1": "f5_ibov_medias_2026.png",
        "529a821d2931af2daf49cd8dd5391fb8": "f6_cone_volatilidade.png"}
FONTE_TIT, FONTE_TXT = "Segoe UI Semibold", "Segoe UI"
INK, PAPER, BODY, ACC = "14213D", "FBFBF8", "4A5568", "1F6FD1"
DARK_BODY, DARK_ACC, CINZA = "C9D3E3", "8DB8F0", "6B7280"


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


def ler_secao(caminho: Path) -> ET.Element:
    s = caminho.read_text(encoding="utf-8")
    s = re.sub(r"<br\s*>", "<br/>", s)
    s = re.sub(r"(<img\b[^>]*?)\s*(?<!/)>", r"\1/>", s)
    s = s.replace("&nbsp;", " ")
    return ET.fromstring(s)


def runs(el: ET.Element, bold=False, italic=False, cls=None):
    """Lista de (texto, negrito, itálico, classe) e quebras ('\n')."""
    out = []
    if el.text:
        out.append((el.text, bold, italic, cls))
    for ch in el:
        tag = ch.tag
        if tag == "br":
            out.append(("\n", bold, italic, cls))
        else:
            out += runs(ch, bold or tag == "b", italic or tag == "i", ch.get("class") or cls)
        if ch.tail:
            out.append((ch.tail, bold, italic, cls))
    return out


def texto(el) -> str:
    return "".join(t for t, *_ in runs(el))


def linhas_estimadas(txt: str, tam_px: float, larg_px: float) -> int:
    n = 0
    for parte in txt.split("\n"):
        n += max(1, math.ceil(len(parte) * 0.53 * tam_px / larg_px))
    return n


class Slide:
    def __init__(self, prs, sec: ET.Element):
        self.s = prs.slides.add_slide(prs.slide_layouts[6])
        self.sec = sec
        self.escuro = "escuro" in (sec.get("class") or "")
        bg = self.s.background.fill
        bg.solid(); bg.fore_color.rgb = rgb(INK if self.escuro else PAPER)
        self.y = M

    def cor_tit(self):
        return PAPER if self.escuro else INK

    def cor_txt(self):
        return DARK_BODY if self.escuro else BODY

    def caixa(self, x, y, w, h, itens, ancora=MSO_ANCHOR.TOP, alinhar=PP_ALIGN.LEFT):
        """itens: lista de parágrafos; cada parágrafo = (lista de runs, tam_px, cor, fonte, espaço_depois_px)."""
        tb = self.s.shapes.add_textbox(Emu(x * PX), Emu(y * PX), Emu(w * PX), Emu(h * PX))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = ancora
        for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
            setattr(tf, m, 0)
        primeiro = True
        for rs, tam, cor, fonte, depois in itens:
            p = tf.paragraphs[0] if primeiro else tf.add_paragraph()
            primeiro = False
            p.alignment = alinhar
            p.space_after = Pt(depois / 2)
            for t, b, i, cls in rs:
                if t == "\n":
                    p.add_line_break(); continue
                r = p.add_run(); r.text = t
                f = r.font
                destaque = cls == "destaque"
                f.size = Pt((64 if destaque else tam) / 2)
                f.bold = b or destaque
                f.italic = i
                f.name = FONTE_TIT if destaque else fonte
                f.color.rgb = rgb(self.cor_tit() if destaque else cor)
        return tb

    # ------------------------------------------------------------------ blocos
    def eyebrow(self, el):
        self.caixa(M, self.y, 1664, 40, [([(texto(el).upper(), True, False, None)], 24,
                                          DARK_ACC if self.escuro else ACC, FONTE_TXT, 0)])
        self.y += 40 + 24

    def titulo(self, el, tam):
        n = linhas_estimadas(texto(el), tam, 1664)
        h = int(n * tam * 1.15)
        self.caixa(M, self.y, 1664, h, [(runs(el), tam, self.cor_tit(), FONTE_TIT, 0)])
        self.y += h + 36

    def paragrafo(self, el, tam=28, larg=1664, x=M):
        n = linhas_estimadas(texto(el), tam, larg)
        h = int(n * tam * 1.35)
        self.caixa(x, self.y, larg, h, [(runs(el), tam, self.cor_txt(), FONTE_TXT, 0)])
        self.y += h + 28

    def rodape(self, el):
        self.caixa(M, 1080 - 96, 1664, 40, [(runs(el), 22, DARK_BODY if self.escuro else CINZA, FONTE_TXT, 0)],
                   ancora=MSO_ANCHOR.BOTTOM)

    def lista(self, el, tam=28):
        itens = []
        total = 0
        for li in el.findall("li"):
            itens.append(([("•  ", False, False, None)] + runs(li), tam, self.cor_txt(), FONTE_TXT, 10))
            total += linhas_estimadas(texto(li), tam, 1600) * tam * 1.35 + 10
        self.caixa(M, self.y, 1664, int(total), itens)
        self.y += int(total) + 28

    def cartoes(self, el):
        cards = el.findall("div")
        n = len(cards)
        gap = 32
        larg = (1664 - gap * (n - 1)) / n
        alturas, conteudos = [], []
        for cd in cards:
            itens, h = [], 0
            for ch in cd:
                cls = ch.get("class") or ""
                if "numero" in cls:
                    cor = "C2410C" if "alerta" in cls else INK
                    itens.append(([(texto(ch), True, False, None)], 64, cor, FONTE_TIT, 12)); h += 64 * 1.15 + 12
                elif ch.tag == "h3":
                    itens.append((runs(ch), 32, INK, FONTE_TIT, 12)); h += linhas_estimadas(texto(ch), 32, larg - 72) * 32 * 1.2 + 12
                else:
                    itens.append((runs(ch), 24, BODY, FONTE_TXT, 12)); h += linhas_estimadas(texto(ch), 24, larg - 72) * 24 * 1.35 + 12
            alturas.append(h + 72); conteudos.append(itens)
        hcard = int(max(alturas))
        for k, itens in enumerate(conteudos):
            x = M + k * (larg + gap)
            ret = self.s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(int(x * PX)), Emu(self.y * PX),
                                          Emu(int(larg * PX)), Emu(hcard * PX))
            ret.adjustments[0] = 0.06
            ret.fill.solid(); ret.fill.fore_color.rgb = rgb("FFFFFF")
            ret.line.color.rgb = rgb("2C3A57" if self.escuro else "DDE3EA"); ret.line.width = Pt(1)
            ret.shadow.inherit = False
            self.caixa(int(x + 36), self.y + 36, int(larg - 72), hcard - 72, itens)
        self.y += hcard + 32

    def figura(self, el):
        img = el.find("img")
        arq = A_FIG / FIGS[img.get("src").split("/")[-1]]
        lat = el.find("div")
        larg_max, alt_max = 1140, 1080 - 112 - self.y - 24
        iw, ih = Image.open(arq).size
        esc = min(larg_max / iw, alt_max / ih)
        w, h = int(iw * esc), int(ih * esc)
        pic = self.s.shapes.add_picture(str(arq), Emu(M * PX), Emu(self.y * PX), Emu(w * PX), Emu(h * PX))
        pic._element.nvPicPr.cNvPr.set("descr", img.get("alt", ""))
        itens = []
        for p in lat:
            itens.append((runs(p), 24, self.cor_txt(), FONTE_TXT, 24))
        self.caixa(M + 1140 + 40, self.y, 484, alt_max, itens)
        self.y += h + 24

    def tabela(self, el):
        linhas = el.findall("tr")
        ncol = len(linhas[0])
        alt_linha = 52
        larg_col = [1664 / ncol] * ncol
        if ncol == 2:
            larg_col = [380, 1284]
        elif ncol == 9:
            larg_col = [272] + [174] * 8
        tb = self.s.shapes.add_table(len(linhas), ncol, Emu(M * PX), Emu(self.y * PX), Emu(1664 * PX),
                                     Emu(alt_linha * len(linhas) * PX)).table
        for j, lw in enumerate(larg_col):
            tb.columns[j].width = Emu(int(lw * PX))
        for i, tr in enumerate(linhas):
            for j, cel in enumerate(tr):
                c = tb.cell(i, j)
                c.fill.solid(); c.fill.fore_color.rgb = rgb("E7ECF2" if i == 0 else "FFFFFF")
                tf = c.text_frame
                tf.paragraphs[0].text = ""
                p = tf.paragraphs[0]
                if "num" in (cel.get("class") or ""):
                    p.alignment = PP_ALIGN.RIGHT
                for t, b, it, _ in runs(cel):
                    r = p.add_run(); r.text = t
                    r.font.size = Pt(11); r.font.name = FONTE_TXT
                    r.font.bold = b or i == 0 or "forte" in (cel.get("class") or "")
                    r.font.color.rgb = rgb(INK)
        self.y += alt_linha * len(linhas) + 28

    def linha_resposta(self, el):
        rot, txt = el.findall("p")
        n = linhas_estimadas(texto(txt), 28, 1336)
        h = int(max(n * 28 * 1.35, 44))
        self.caixa(M, self.y, 300, h, [(runs(rot), 32, DARK_ACC if self.escuro else ACC, FONTE_TIT, 0)])
        self.caixa(M + 328, self.y + 4, 1336, h, [(runs(txt), 28, self.cor_txt(), FONTE_TXT, 0)])
        self.y += h + 24

    # ------------------------------------------------------------------ montagem
    def montar(self):
        capa = "capa" in (self.sec.get("class") or "")
        if capa:
            self.y = 300
        for el in self.sec:
            cls = el.get("class") or ""
            if el.tag == "aside":
                self.s.notes_slide.notes_text_frame.text = texto(el).strip()
            elif "rodape" in cls:
                self.rodape(el)
            elif "eyebrow" in cls:
                self.eyebrow(el)
            elif el.tag == "h1":
                self.titulo(el, 104)
            elif el.tag == "h2":
                self.titulo(el, 64)
            elif "subtitulo" in cls:
                self.paragrafo(el, 40)
            elif "cartoes" in cls:
                self.cartoes(el)
            elif "comfigura" in cls:
                self.figura(el)
            elif "linha" in cls:
                self.linha_resposta(el)
            elif el.tag == "table":
                self.tabela(el)
            elif el.tag == "ul":
                self.lista(el, 24 if "refs" in cls else 28)
            elif el.tag == "p":
                self.paragrafo(el, 24 if self.sec.get("id", "").startswith("apx") else 28)
        if self.y > 1080 - 100:
            print(f"  aviso: '{self.sec.get('id')}' pode passar do rodapé (y estimado = {self.y}px)")


def main() -> None:
    pasta = Path(sys.argv[1])
    deck = json.loads((pasta / "project" / "deck.json").read_text(encoding="utf-8"))
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(W * PX), Emu(H * PX)
    for sid in deck["order"]:
        sec = ler_secao(pasta / "project" / "slides" / f"{sid}.html")
        Slide(prs, sec).montar()
        print(sid)
    destino = C.RAIZ / "entregas" / "Seminario_FinLab_AnaliseQuantitativaTecnica_slides.pptx"
    destino.parent.mkdir(exist_ok=True)
    prs.core_properties.title = deck["title"]
    prs.save(str(destino))
    print(destino)


A_FIG = C.RAIZ / "resultados" / "figuras"

if __name__ == "__main__":
    main()
