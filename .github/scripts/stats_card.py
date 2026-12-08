#!/usr/bin/env python3
"""Gera o painel de atividade do perfil (repositorios, contribuicoes, grafico
de contribuicoes e linguagens mais usadas) em SVG, nos temas escuro e claro,
com a paleta do tema.py. Sem dependencias externas."""
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse

# a regra de contagem das contribuicoes privadas vive no private_stats.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from private_stats import CONSULTA_PRIVADAS, contar_contribuicoes_privadas  # noqa: E402
from contribuicoes import buscar as buscar_contribuicoes  # noqa: E402
from tema import TEMAS  # noqa: E402
from collections import Counter

USER  = os.environ.get("GH_USER", "Alves-Araujo")
# gera activity-dark.svg e activity-light.svg nesta pasta
OUT_DIR = os.environ.get("OUT_DIR", "assets")
# Dois papeis diferentes:
#  - TOKEN_PRIVADO: token pessoal (escopo repo e read:user). So ele enxerga os
#    repositorios privados e as contribuicoes privadas.
#  - TOKEN: qualquer token serve para autenticar as chamadas comuns e sair do
#    limite anonimo de 60 por hora, que na Actions e compartilhado entre
#    runners. O GITHUB_TOKEN padrao faz esse papel.
TOKEN_PRIVADO = os.environ.get("METRICS_TOKEN", "")
TOKEN = TOKEN_PRIVADO or os.environ.get("GITHUB_TOKEN", "")

# Linguagens que o Flutter/CMake geram sozinhos nas pastas de plataforma.
# Nao foram escritas por voce, entao nao contam. Edite a vontade.
# HTML ja esteve aqui, mas saiu: o Flutter gera um pouco dele no hive, so que
# ele e escrito de verdade em varios outros repositorios.
IGNORED = {"CMake", "Swift", "Objective-C", "Kotlin", "C", "Ruby", "Batchfile", "Shell"}
# Contam no numero de linguagens, mas nao aparecem na lista: a lista mostra
# linguagens de programacao. Deixe vazio para mostrar tudo.
FORA_DA_BARRA = {"HTML"}
MAX_LANGS = 5

# o grafico mostra desde a primeira contribuicao (a conta e de ago/2026); quando
# isso passar de MAX_SEMANAS, mostra so as ultimas MAX_SEMANAS
MAX_SEMANAS = 26

W   = 873
PAD = 24
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def api(path):
    cmd = ["curl", "-sL", "--max-time", "40", f"https://api.github.com{path}"]
    if TOKEN:
        cmd += ["-H", f"Authorization: Bearer {TOKEN}"]
    try:
        return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    except Exception:                                  # noqa: BLE001
        return None


def graphql(consulta):
    """GraphQL so responde autenticado. Devolve None se nao der."""
    if not TOKEN_PRIVADO:
        return None
    try:
        r = subprocess.run(
            ["curl", "-s", "--max-time", "40", "https://api.github.com/graphql",
             "-H", f"Authorization: Bearer {TOKEN_PRIVADO}",
             "-H", "Content-Type: application/json",
             "-d", json.dumps({"query": consulta})],
            capture_output=True, text=True, check=True).stdout
        d = json.loads(r)
        return d.get("data")
    except Exception:                                  # noqa: BLE001
        return None


def privados_do_arquivo():
    """Numeros privados guardados em disco, para quando nao ha token.

    Assim o workflow continua atualizando os numeros publicos todo dia sem
    precisar de nenhuma credencial guardada: o que ele nao consegue ver
    sozinho vem daqui. O arquivo tem so dois inteiros agregados, a mesma
    informacao que o card ja mostra. Regere com:
        python3 .github/scripts/private_stats.py
    """
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "private-stats.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:                                  # noqa: BLE001
        return {}


def contribuicoes_privadas():
    """Quantas contribuicoes sairam de repositorios privados, sem revelar quais.
    Exige um token com escopo read:user; sem ele a API devolve so o publico."""
    try:
        n = contar_contribuicoes_privadas(graphql(CONSULTA_PRIVADAS))
        if isinstance(n, int) and n > 0:
            return n
    except Exception:                                  # noqa: BLE001
        pass
    n = privados_do_arquivo().get("contribuicoes")
    return n if isinstance(n, int) and n > 0 else None


def listar_repos(user):
    """Com token: /user/repos enxerga publicos e privados. Sem token: so os publicos.
    Pagina ate o fim para nao travar em 100 silenciosamente."""
    # /user/repos so funciona com token pessoal. O GITHUB_TOKEN da Actions nao
    # serve nele, entao nem tentamos: isso evita uma chamada que sempre falha.
    publico = f"/users/{user}/repos?type=owner"
    base = "/user/repos?affiliation=owner&visibility=all" if TOKEN_PRIVADO else publico
    while True:
        todos, pagina = [], 1
        while True:
            lote = api(f"{base}&per_page=100&page={pagina}")
            if not isinstance(lote, list):
                break
            todos += lote
            if len(lote) < 100:
                return todos
            pagina += 1
        # erro da API vem como dicionario. Se foi o token que falhou (expirado,
        # revogado), ainda da para montar o card so com os repositorios publicos.
        if base != publico:
            print("aviso: o METRICS_TOKEN nao listou os repositorios; "
                  "usando so os publicos", file=sys.stderr)
            # se ele estiver expirado, nao adianta seguir usando: volta para o
            # GITHUB_TOKEN, que ao menos tira as chamadas do limite anonimo
            global TOKEN
            TOKEN = os.environ.get("GITHUB_TOKEN", "")
            base = publico
            continue
        sys.exit(f"API nao devolveu a lista de repositorios: {lote}")


def bytes_de_notebooks(full_name):
    """Tamanho dos notebooks do repositorio sem as saidas: so as celulas de
    codigo e de texto. None se nao conseguir ler algum deles."""
    arvore = api(f"/repos/{full_name}/git/trees/HEAD?recursive=1")
    if not isinstance(arvore, dict) or "tree" not in arvore:
        return None
    total = 0
    for item in arvore["tree"]:
        if item.get("type") != "blob" or not item["path"].endswith(".ipynb"):
            continue
        url = (f"https://raw.githubusercontent.com/{full_name}/HEAD/"
               + urllib.parse.quote(item["path"]))
        cmd = ["curl", "-sL", "--max-time", "40", url]
        if TOKEN:
            cmd += ["-H", f"Authorization: Bearer {TOKEN}"]
        try:
            nb = json.loads(subprocess.run(cmd, capture_output=True, text=True,
                                           check=True).stdout)
        except Exception:                              # noqa: BLE001
            return None
        total += sum(len("".join(c.get("source", [])).encode())
                     for c in nb.get("cells", []))
    return total


def total_de_contribuicoes(dias):
    """Devolve (total, privadas). A pagina publica de contribuicoes so traz as
    publicas enquanto a opcao "Include private contributions" estiver desligada
    no perfil, como estava em dez/2026; por isso o total e a soma das duas. Se um
    dia essa opcao for ligada, a pagina passa a trazer as privadas tambem e esta
    soma conta em dobro: ai e so devolver (publicas, privadas)."""
    publicas = sum(d["count"] for d in dias)
    privadas = contribuicoes_privadas()
    return publicas + (privadas or 0), privadas


def gather(user):
    dias = buscar_contribuicoes(user)
    repos = listar_repos(user)
    # fora so os forks. O repositorio do perfil entra: o GitHub conta ele na aba
    # Repositories, ao lado do card, e um numero diferente ali parece erro.
    repos = [r for r in repos if not r.get("fork")]
    langs = Counter()
    for r in repos:
        data = api(f"/repos/{r['full_name']}/languages")
        if not isinstance(data, dict):
            continue
        # Notebook guarda os graficos dentro do arquivo, como imagem: no
        # c11-python isso e 90% dos bytes. Mede so o codigo e o texto.
        if "Jupyter Notebook" in data:
            sem_saidas = bytes_de_notebooks(r["full_name"])
            if sem_saidas is not None:
                data["Jupyter Notebook"] = sem_saidas
        for name, size in data.items():
            # ignora payload de erro, onde o valor e uma string
            if name not in IGNORED and isinstance(size, int) and size > 0:
                langs[name] += size
    privados = sum(1 for r in repos if r.get("private"))
    if not privados:
        # sem token a listagem so traz publicos; o numero de privados vem do arquivo
        guardado = privados_do_arquivo().get("repos")
        if isinstance(guardado, int) and guardado > 0:
            privados = guardado
            repos_total = len(repos) + guardado
            return repos_total, privados, langs, *total_de_contribuicoes(dias), dias
    return len(repos), privados, langs, *total_de_contribuicoes(dias), dias


def semanas_do_grafico(dias):
    """Colunas do grafico: da semana da primeira contribuicao ate hoje, no
    maximo MAX_SEMANAS. Devolve (colunas, desde_o_inicio)."""
    ultima = max(d["col"] for d in dias)
    ativos = [d["col"] for d in dias if d["count"] > 0 or d["level"] > 0]
    primeira = min(ativos) if ativos else ultima
    if ultima - primeira + 1 > MAX_SEMANAS:
        return list(range(ultima - MAX_SEMANAS + 1, ultima + 1)), False
    return list(range(primeira, ultima + 1)), True


def build(n_repos, n_privados, langs, contribs, contribs_privadas, dias, t):
    esc = lambda v: html.escape(str(v), quote=True)  # noqa: E731
    out = []

    # ---- numeros ----
    # o detalhe publico/privado so aparece quando ha privados a contar
    det_repos = f"{n_repos - n_privados} public · {n_privados} private" if n_privados else ""
    det_contrib = (f"{contribs - contribs_privadas} public · {contribs_privadas} private"
                   if contribs_privadas else "")
    for i, (valor, rotulo, det) in enumerate([(n_repos, "Repositories", det_repos),
                                              (contribs, "Contributions", det_contrib),
                                              (len(langs), "Languages", "")]):
        x = PAD + i * 283
        # o separador fica no texto pai: espaco no inicio de um tspan e
        # descartado na renderizacao, e o detalhe colaria no rotulo
        extra = f' · <tspan fill="{t["texto3"]}">{det}</tspan>' if det else ""
        out.append(f'<text x="{x}" y="58" fill="{t["texto"]}" font-family="{SANS}" font-size="28" '
                   f'font-weight="600">{valor}</text>'
                   f'<text x="{x}" y="80" fill="{t["texto2"]}" font-family="{SANS}" font-size="12.5">'
                   f'{rotulo}{extra}</text>')
    out.append(f'<text x="{W - PAD}" y="34" text-anchor="end" fill="{t["texto3"]}" font-family="{MONO}" '
               f'font-size="11">last 12 months</text>')
    out.append(f'<rect x="{PAD}" y="102" width="{W - 2 * PAD}" height="1" fill="{t["linha"]}"/>')

    # ---- grafico de contribuicoes, a esquerda ----
    cols, desde_o_inicio = semanas_do_grafico(dias)
    por_col = {}
    for d in dias:
        if d["col"] in cols:
            por_col.setdefault(d["col"], []).append(d)
    x0, topo, limite = PAD + 30, 162, 516
    passo = min(22.0, (limite - x0) / len(cols))
    vao = round(passo * 0.18, 2)
    cel = round(passo - vao, 2)
    altura = 7 * passo - vao

    inicio = min(por_col[cols[0]], key=lambda d: d["row"])["date"]
    sub = (f"since {MESES[inicio.month - 1]} {inicio.year}" if desde_o_inicio
           else f"last {round(MAX_SEMANAS * 7 / 30.44)} months")
    out.append(f'<text x="{PAD}" y="136" fill="{t["texto3"]}" font-family="{MONO}" font-size="11" '
               f'letter-spacing="1">CONTRIBUTIONS <tspan fill="{t["texto3"]}" opacity=".75">· {sub}</tspan></text>')

    # rotulo do mes na primeira semana em que ele aparece; a primeira coluna
    # sempre ganha o seu, a menos que outro venha logo em seguida
    rotulos, vistos = [], set()
    for i, c in enumerate(cols):
        semana = sorted(por_col.get(c, []), key=lambda d: d["row"])
        if not semana:
            continue
        for d in semana:
            chave = (d["date"].year, d["date"].month)
            if chave not in vistos and (d["date"].day <= 7 or i == 0):
                vistos.add(chave)
                rotulos.append((i, MESES[d["date"].month - 1]))
                break
    if len(rotulos) > 1 and rotulos[0][0] == 0 and rotulos[1][0] <= 2:
        rotulos.pop(0)
    for i, nome in rotulos:
        out.append(f'<text x="{x0 + i * passo:.1f}" y="{topo - 9}" fill="{t["texto3"]}" font-family="{SANS}" '
                   f'font-size="10.5">{nome}</text>')
    for r, nome in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="{PAD}" y="{topo + r * passo + cel / 2 + 3.5:.1f}" fill="{t["texto3"]}" '
                   f'font-family="{SANS}" font-size="10.5">{nome}</text>')
    for i, c in enumerate(cols):
        for d in por_col.get(c, []):
            out.append(f'<rect x="{x0 + i * passo:.1f}" y="{topo + d["row"] * passo:.1f}" width="{cel}" '
                       f'height="{cel}" rx="{round(cel * 0.18, 1)}" fill="{t["calor"][d["level"]]}"/>')

    # ---- linguagens, a direita ----
    top = Counter({k: v for k, v in langs.items() if k not in FORA_DA_BARRA}).most_common(MAX_LANGS)
    total = sum(v for _, v in top) or 1
    linhas = [(nome, tam / total * 100) for nome, tam in top]
    lx, lw = 560, W - PAD - 560
    out.append(f'<text x="{lx}" y="136" fill="{t["texto3"]}" font-family="{MONO}" font-size="11" '
               f'letter-spacing="1">TOP LANGUAGES</text>')
    maior = linhas[0][1] if linhas else 1
    degrau = altura / max(len(linhas), 1)
    for i, (nome, pct) in enumerate(linhas):
        y = topo + i * degrau
        out.append(f'<text x="{lx}" y="{y + 11:.1f}" fill="{t["texto"]}" font-family="{SANS}" '
                   f'font-size="12.5">{esc(nome)}</text>'
                   f'<text x="{W - PAD}" y="{y + 11:.1f}" text-anchor="end" fill="{t["texto2"]}" '
                   f'font-family="{MONO}" font-size="11.5">{pct:.1f}%</text>'
                   f'<rect x="{lx}" y="{y + 18:.1f}" width="{lw}" height="4" rx="2" fill="{t["linha"]}"/>'
                   # a barra mais longa e a da linguagem mais usada; o numero
                   # ao lado continua sendo a porcentagem real
                   f'<rect x="{lx}" y="{y + 18:.1f}" width="{max(lw * pct / maior, 4):.1f}" height="4" '
                   f'rx="2" fill="{t["acento"]}"/>')

    H = round(topo + altura + 26)
    resumo = (f"{n_repos} repositories{f' ({det_repos})' if det_repos else ''}, "
              f"{contribs} contributions{f' ({det_contrib})' if det_contrib else ''}, "
              f"{len(langs)} languages. Top: " + ", ".join(f"{n} {p:.1f}%" for n, p in linhas))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'role="img" aria-label="{esc(resumo)}"><title>{esc(resumo)}</title>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["fundo"]}" '
            f'stroke="{t["borda"]}"/>{"".join(out)}</svg>\n')


if __name__ == "__main__":
    n, n_priv, langs, contribs, contribs_priv, dias = gather(USER)
    if not langs:
        sys.exit("nenhuma linguagem encontrada")
    os.makedirs(OUT_DIR, exist_ok=True)
    for nome_tema, t in TEMAS.items():
        svg = build(n, n_priv, langs, contribs, contribs_priv, dias, t)
        caminho = os.path.join(OUT_DIR, f"activity-{nome_tema}.svg")
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{caminho} | {len(svg)} bytes")
    print(f"{n} repos ({n_priv} privados) | {contribs} contribs "
          f"({contribs_priv if contribs_priv else 0} privadas) | "
          + ", ".join(f"{k} {v/sum(langs.values())*100:.1f}%" for k, v in langs.most_common(5)))
