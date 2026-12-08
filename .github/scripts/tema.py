"""Paleta do perfil, nos temas escuro e claro.

Um lugar so para as cores: o design.py (banner, botao, titulos) e o
stats_card.py (painel de atividade) leem daqui, entao trocar o acento ou um
tom de cinza muda tudo junto.
"""

TEMAS = {
    "dark": dict(
        fundo="#0d1117",      # o mesmo fundo da pagina do GitHub no tema escuro
        texto="#f0f6fc",
        texto2="#9198a1",
        texto3="#6e7681",
        linha="#21262d",
        borda="#30363d",
        pontos="#30363d",
        acento="#a78bfa",
        token="#2d333b",      # o "codigo" do banner: resto da linha
        token2="#3d444d",     # e o que seria uma string
        # nivel 0 a 4 do grafico de contribuicoes
        calor=["#161b22", "#2e1065", "#5b21b6", "#8b5cf6", "#c4b5fd"],
    ),
    "light": dict(
        fundo="#ffffff",
        texto="#1f2328",
        texto2="#59636e",
        texto3="#818b98",
        linha="#d8dee4",
        borda="#d1d9e0",
        pontos="#d1d9e0",
        acento="#8250df",     # o violeta claro some no branco; este tem contraste 5:1
        token="#e3e8ed",
        token2="#d1d9e0",
        calor=["#eff2f5", "#e4dcfd", "#c4b5fd", "#8b5cf6", "#6d28d9"],
    ),
}
