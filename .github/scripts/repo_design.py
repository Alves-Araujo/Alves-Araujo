#!/usr/bin/env python3
"""Gera o banner e os botoes de um repositorio no mesmo padrao do perfil
(temas escuro e claro, acento violeta, texto em contorno).

    python3 .github/scripts/repo_design.py <repositorio> <pasta assets do repositorio>

Gera banner-dark.svg e banner-light.svg, mais um par de SVGs por botao. Para
um repositorio novo, acrescente uma entrada em REPOS.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import DIR, ESQ, REG, SEMI, botao, compor_banner  # noqa: E402
from tema import TEMAS  # noqa: E402

SITE = ("Acessar o site ↗", "btn-site", "Acessar o site")
COMO_RODAR = ("Como rodar ↓", "btn-como-rodar", "Como rodar")
COMO_ABRIR = ("Como abrir ↓", "btn-como-abrir", "Como abrir")
LINKEDIN = ("LinkedIn ↗", "btn-linkedin", "LinkedIn")

# repositorio: (titulo, subtitulo, botoes)
REPOS = {
    "bola-de-neve": ("Bola de Neve", "Calculadora de juros compostos", [COMO_RODAR]),
    "c05-compiladores": ("Jump of the Cat", "C05 · Compiladores · Inatel", [SITE]),
    "c11-python": ("C11 · Python", "Fundamentos, NumPy, Pandas e análise de dados", []),
    "C14": ("C14 · Estudos", "Engenharia de Software · Inatel", [SITE]),
    "desafios-logica-programacao": ("Desafios de Lógica", "Exercícios de lógica de programação em C++", []),
    "estudos-github": ("Estudos Git", "Comandos e materiais de Git e GitHub", []),
    "headline": ("HEADLINE", "Ecossistema de Segurança, Tecnologia e Gestão", [COMO_ABRIR]),
    "hive": ("Hive", "Plataforma de moradia baseada em mapas", []),
    "homeostudy": ("Homeostudy", "Homeostase e fisiologia — 2º período de Medicina", [SITE]),
    "pc-mania": ("PC Mania", "Sistema de compra de computadores em Java", [LINKEDIN]),
    "PlaylistPort": ("PlaylistPort", "Migre e sincronize playlists entre Spotify e YouTube", [COMO_RODAR]),
    "sistema-saude-cpp": ("Sistema de Saúde", "Árvore de busca e grafo de cidades em C++", []),
    "T02": ("Simulado de Redes", "Redes 1 · 70 questões comentadas", []),
}

# no banner de repositorio (200 px de altura) o codigo tem 6 linhas, em escala menor
ESQ_REPO = ESQ[:5] + ESQ[7:]
DIR_REPO = DIR[:5] + DIR[7:]


def banner_repo(t, titulo, sub):
    return compor_banner(
        t, 1280, 200, titulo,
        (SEMI, titulo, 64, -1.2, 96, t["texto"]),
        # frase inteira: Inter le melhor que a mono, que fica so no "DEVELOPER" do perfil
        (REG, sub, 20, 0, 148, t["texto2"]),
        esq=ESQ_REPO, dir_=DIR_REPO, esc=0.85, passo=16, vao=64)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in REPOS:
        sys.exit(f"uso: {sys.argv[0]} <repositorio> <pasta assets>\nrepositorios: {', '.join(REPOS)}")
    repo, saida = sys.argv[1], sys.argv[2]
    titulo, sub, botoes = REPOS[repo]
    os.makedirs(saida, exist_ok=True)
    for nome_tema, t in TEMAS.items():
        pecas = {"banner": banner_repo(t, titulo, sub)}
        for texto, arquivo, rotulo in botoes:
            pecas[arquivo] = botao(t, texto, rotulo)
        for peca, conteudo in pecas.items():
            with open(os.path.join(saida, f"{peca}-{nome_tema}.svg"), "w", encoding="utf-8") as fh:
                fh.write(conteudo)
    print(f"{repo}: {', '.join(sorted({p for p in pecas}))} (dark e light)")
