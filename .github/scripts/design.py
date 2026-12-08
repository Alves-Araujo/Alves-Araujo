#!/usr/bin/env python3
"""Gera as pecas fixas do README nos temas escuro e claro: banner, botao do
LinkedIn e titulos das secoes.

Imagem SVG dentro do README nao carrega fonte nenhuma, entao o texto vira
contorno aqui, com o kerning da propria fonte. Por isso roda na sua maquina,
nao na Actions. Precisa do fontTools e das fontes Inter (Regular e SemiBold) e
JetBrains Mono (Regular e Medium), as duas com licenca OFL. O IntelliJ ja traz
as quatro; se elas estiverem em outra pasta, passe o caminho:

    python3 .github/scripts/design.py [pasta_das_fontes]
"""
import os
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tema import TEMAS  # noqa: E402

FONTES = (sys.argv[1] if len(sys.argv) > 1 else
          "/Applications/IntelliJ IDEA.app/Contents/jbr/Contents/Home/lib/fonts")
SAIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")


# ------------------------------------------------------------------ fontes
class Fonte:
    def __init__(self, arquivo):
        self.ft = TTFont(os.path.join(FONTES, arquivo))
        self.upm = self.ft["head"].unitsPerEm
        self.cmap = self.ft.getBestCmap()
        self.glifos = self.ft.getGlyphSet()
        self.larg = self.ft["hmtx"].metrics
        self._kern = {}

    def kern(self, a, b):
        """Ajuste do par a-b na feature kern do GPOS, em unidades da fonte."""
        if (a, b) in self._kern:
            return self._kern[(a, b)]
        v, gpos = 0, self.ft["GPOS"].table
        indices = sorted({i for fr in gpos.FeatureList.FeatureRecord if fr.FeatureTag == "kern"
                          for i in fr.Feature.LookupListIndex})
        achou = False
        for li in indices:
            lk = gpos.LookupList.Lookup[li]
            for st in lk.SubTable:
                tipo = lk.LookupType
                if tipo == 9:
                    tipo, st = st.ExtensionLookupType, st.ExtSubTable
                if tipo != 2 or a not in st.Coverage.glyphs:
                    continue
                if st.Format == 1:
                    ps = st.PairSet[st.Coverage.glyphs.index(a)]
                    rec = next((r for r in ps.PairValueRecord if r.SecondGlyph == b), None)
                    if rec is None:
                        continue
                    v = getattr(rec.Value1, "XAdvance", 0) or 0
                else:
                    c1 = st.ClassDef1.classDefs.get(a, 0)
                    c2 = st.ClassDef2.classDefs.get(b, 0)
                    val = st.Class1Record[c1].Class2Record[c2].Value1
                    v = (getattr(val, "XAdvance", 0) or 0) if val else 0
                achou = True
                break
            if achou:
                break
        self._kern[(a, b)] = v
        return v

    def texto(self, s, tam, espaco=0.0, dx=0.0, base=0.0):
        """Devolve (d, x0, x1): um path unico com as coordenadas ja na posicao
        final (origem em dx, linha de base em base) e as bordas da tinta.
        espaco = letter-spacing em px."""
        esc = tam / self.upm
        nomes = [self.cmap.get(ord(c), self.ft.getGlyphOrder()[0]) for c in s]
        caneta = SVGPathPen(self.glifos, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        x, x0, x1 = dx, float("inf"), float("-inf")
        for i, g in enumerate(nomes):
            self.glifos[g].draw(TransformPen(caneta, (esc, 0, 0, -esc, x, base)))
            b = BoundsPen(self.glifos)
            self.glifos[g].draw(b)
            if b.bounds:
                x0, x1 = min(x0, x + b.bounds[0] * esc), max(x1, x + b.bounds[2] * esc)
            x += self.larg[g][0] * esc + espaco
            if i + 1 < len(nomes):
                x += self.kern(g, nomes[i + 1]) * esc
        return caneta.getCommands(), x0, x1


SEMI = Fonte("Inter-SemiBold.otf")
MONO = Fonte("JetBrainsMono-Regular.ttf")
MONO_MED = Fonte("JetBrainsMono-Medium.ttf")


def centrado(fonte, s, tam, cx, base, cor, espaco=0.0, extra=""):
    """Texto com a TINTA centrada em cx (nao a caixa de avanco: o espaco
    depois da ultima letra nao conta) e a linha de base em base."""
    _, x0, x1 = fonte.texto(s, tam, espaco)
    dx = cx - (x0 + x1) / 2
    d, x0, x1 = fonte.texto(s, tam, espaco, dx, base)
    return f'<path d="{d}" fill="{cor}"{extra}/>', x0, x1


def svg(w, h, rotulo, corpo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{rotulo}"><title>{rotulo}</title>{corpo}</svg>\n')


# ------------------------------------------------------------------ banner
W, H = 1280, 300
NOME_BASE, SUB_BASE = 150, 222
VAO = 76                      # do nome ate cada bloco de codigo
# blocos de "codigo" dos dois lados do nome. Cada linha: (recuo, tokens);
# token = (largura, tipo), k = palavra-chave, s = string, g = resto.
# Os dois lados tem a mesma largura total (166) e o mesmo numero de linhas,
# com conteudo diferente para nao parecer espelho.
ESQ = [(0, [(34, "k"), (70, "g"), (22, "g")]), (20, [(28, "k"), (58, "s")]),
       (20, [(44, "g"), (92, "g")]), (40, [(30, "k"), (64, "s"), (18, "g")]),
       (40, [(78, "g")]), (20, [(52, "g"), (40, "s")]), (0, [(14, "g")]),
       (0, [(30, "k"), (96, "g")])]
DIR = [(0, [(48, "k"), (84, "g")]), (20, [(66, "g"), (52, "s")]),
       (20, [(26, "k"), (38, "g"), (68, "g")]), (40, [(96, "s")]),
       (40, [(36, "k"), (70, "g")]), (20, [(58, "g"), (30, "s")]), (0, [(14, "g")]),
       (0, [(26, "k"), (42, "g"), (64, "s")])]
PASSO, TOKEN_GAP = 20, 7


def largura_bloco(linhas):
    return max(r + sum(w for w, _ in t) + TOKEN_GAP * (len(t) - 1) for r, t in linhas)


def bloco(linhas, x0, y0, t):
    cores = {"k": t["acento"], "g": t["token"], "s": t["token2"]}
    out, fim = [], 0
    for i, (recuo, toks) in enumerate(linhas):
        x, y = x0 + recuo, y0 + i * PASSO
        r = []
        for w, tipo in toks:
            op = ' opacity=".8"' if tipo == "k" else ""
            r.append(f'<rect x="{x:.1f}" y="{y}" width="{w}" height="6" rx="3" fill="{cores[tipo]}"{op}/>')
            x += w + TOKEN_GAP
        fim = x - TOKEN_GAP
        # as linhas acendem em onda, de cima para baixo
        out.append(f'<g>{"".join(r)}<animate attributeName="opacity" values=".45;1;.45" dur="6s" '
                   f'begin="{-i * 0.45:.2f}s" repeatCount="indefinite"/></g>')
    return "".join(out), fim


def banner(t):
    nome, n0, n1 = centrado(SEMI, "Alves Araújo", 96, W / 2, NOME_BASE, t["texto"], -2, ' id="nome"')
    sub, *_ = centrado(MONO_MED, "DEVELOPER", 17, W / 2, SUB_BASE, t["texto2"], 8)
    # traco exatamente no meio entre a base do nome e o topo das maiusculas do
    # subtitulo (altura de maiuscula da JetBrains Mono: 0.73 em)
    meio = (NOME_BASE + SUB_BASE - 0.73 * 17) / 2
    traco = (f'<rect x="616" y="{meio - 1.5:.1f}" width="48" height="3" rx="1.5" fill="{t["acento"]}" '
             f'filter="url(#brilho)" opacity=".6"/>'
             f'<rect x="616" y="{meio - 1.5:.1f}" width="48" height="3" rx="1.5" fill="{t["acento"]}"/>')
    lb = largura_bloco(ESQ)
    assert lb == largura_bloco(DIR), "os dois blocos de codigo precisam ter a mesma largura"
    # bloco centrado na vertical com o conjunto nome + subtitulo
    y0 = round((NOME_BASE - 0.727 * 96 + SUB_BASE) / 2 - (7 * PASSO + 6) / 2)
    esq, _ = bloco(ESQ, n0 - VAO - lb, y0, t)
    dir_, fim = bloco(DIR, n1 + VAO, y0, t)
    cursor = (f'<rect x="{fim + 6:.1f}" y="{y0 + 7 * PASSO - 4}" width="2" height="14" fill="{t["acento"]}">'
              f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1.1s" '
              f'repeatCount="indefinite"/></rect>')
    defs = f'''<defs>
<pattern id="pts" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="13" cy="13" r="1.1" fill="{t["pontos"]}"/></pattern>
<radialGradient id="fade" cx="50%" cy="50%" r="58%"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>
<linearGradient id="varre" x1="0" x2="1"><stop offset="0" stop-color="{t["acento"]}" stop-opacity="0"/><stop offset=".5" stop-color="{t["acento"]}" stop-opacity=".55"/><stop offset="1" stop-color="{t["acento"]}" stop-opacity="0"/></linearGradient>
<filter id="brilho" x="-50%" y="-400%" width="200%" height="900%"><feGaussianBlur stdDeviation="4"/></filter>
<clipPath id="corte"><use href="#nome"/></clipPath>
</defs>'''
    # um brilho na cor de destaque passa pelo nome de vez em quando
    varredura = (f'<g clip-path="url(#corte)"><rect x="-300" y="40" width="300" height="140" fill="url(#varre)">'
                 f'<animate attributeName="x" values="-300;-300;{W};{W}" keyTimes="0;.55;.8;1" dur="9s" '
                 f'repeatCount="indefinite"/></rect></g>')
    corpo = (defs + f'<rect width="{W}" height="{H}" fill="{t["fundo"]}"/>'
             f'<rect width="{W}" height="{H}" fill="url(#pts)" mask="url(#m)"/>'
             + esq + dir_ + cursor + nome + varredura + traco + sub)
    return svg(W, H, "Alves Araújo, Developer", corpo)


# ------------------------------------------------------------------ titulos
TW, TH = 832, 40


def titulo(t, texto):
    paths, x0, x1 = centrado(MONO, texto, 13, TW / 2, 25, t["texto2"], 6)
    y = 20
    pe, pd = x0 - 18, x1 + 18
    ini, fim = 176, TW - 176
    corpo = (f'<rect x="{ini}" y="{y - .5}" width="{pe - 14 - ini:.1f}" height="1" fill="{t["linha"]}"/>'
             f'<rect x="{pd + 14:.1f}" y="{y - .5}" width="{fim - pd - 14:.1f}" height="1" fill="{t["linha"]}"/>'
             f'<circle cx="{pe:.1f}" cy="{y}" r="2.5" fill="{t["acento"]}"/>'
             f'<circle cx="{pd:.1f}" cy="{y}" r="2.5" fill="{t["acento"]}"/>' + paths)
    return svg(TW, TH, texto.title(), corpo)


# ------------------------------------------------------------------ botao
def botao(t):
    bw, bh = 168, 42
    paths, *_ = centrado(SEMI, "LinkedIn ↗", 15, bw / 2, 26.5, t["acento"])
    corpo = (f'<rect x=".75" y=".75" width="{bw - 1.5}" height="{bh - 1.5}" rx="{(bh - 1.5) / 2}" '
             f'fill="none" stroke="{t["acento"]}" stroke-width="1.5"/>' + paths)
    return svg(bw, bh, "LinkedIn", corpo)


if __name__ == "__main__":
    os.makedirs(SAIDA, exist_ok=True)
    for nome_tema, t in TEMAS.items():
        pecas = {"banner": banner(t), "linkedin": botao(t),
                 "title-stack": titulo(t, "STACK"), "title-activity": titulo(t, "ACTIVITY")}
        for peca, conteudo in pecas.items():
            caminho = os.path.join(SAIDA, f"{peca}-{nome_tema}.svg")
            with open(caminho, "w", encoding="utf-8") as fh:
                fh.write(conteudo)
            print(f"{os.path.relpath(caminho)} | {len(conteudo) // 1024} KB")
