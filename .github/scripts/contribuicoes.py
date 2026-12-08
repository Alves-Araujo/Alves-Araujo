"""Le o calendario publico de contribuicoes do GitHub (o mesmo do perfil).
Sem dependencias externas e sem token: e a pagina publica."""
import html as _html
import re
import subprocess
import sys
from datetime import date


def buscar(user):
    """Lista de dias: dict(row, col, date, level, count). row 0 = domingo,
    col = semana dentro do ultimo ano, level = 0 a 4 como no GitHub."""
    url = f"https://github.com/users/{user}/contributions"
    try:
        page = subprocess.run(
            ["curl", "-sL", "--max-time", "40", "-H", "User-Agent: Mozilla/5.0", url],
            capture_output=True, text=True, check=True).stdout
    except Exception as exc:                       # noqa: BLE001
        sys.exit(f"falha ao buscar contribuicoes: {exc}")

    dias = []
    for td in re.findall(r"<td[^>]*data-date=[^>]*>", page):
        gid = re.search(r'id="contribution-day-component-(\d+)-(\d+)"', td)
        dt = re.search(r'data-date="(\d{4})-(\d{2})-(\d{2})"', td)
        lv = re.search(r'data-level="(\d)"', td)
        if not (gid and dt and lv):
            continue
        dias.append(dict(row=int(gid.group(1)), col=int(gid.group(2)),
                         date=date(*map(int, dt.groups())), level=int(lv.group(1))))
    if not dias:
        sys.exit("nenhum dia encontrado - o HTML do GitHub mudou?")

    # so os tooltips por dia; o cabecalho da pagina traz o mesmo total e
    # seria contado duas vezes por uma regex ampla
    contagem = {}
    for r, c, tip in re.findall(
            r"<tool-tip[^>]*for=\"contribution-day-component-(\d+)-(\d+)\"[^>]*>(.*?)</tool-tip>",
            page, re.S):
        n = re.match(r"\s*(\d+|No)\s+contribution", _html.unescape(tip))
        if n:
            contagem[(int(r), int(c))] = 0 if n.group(1) == "No" else int(n.group(1))
    for d in dias:
        d["count"] = contagem.get((d["row"], d["col"]), 0)
    return dias
