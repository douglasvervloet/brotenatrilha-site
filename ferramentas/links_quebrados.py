"""Procura links quebrados nas páginas do site (roda toda semana na Manutenção semanal).

Links internos: confere se o arquivo existe no repositório (ou se há um redirecionamento no _redirects).
Links para fora: abre cada endereço uma vez (vídeos do YouTube pela consulta oEmbed, que responde 400 ou 404 para vídeo que não existe).
Só conta como quebrado o que responde 404/410 ou não responde, duas vezes seguidas;
403, 429 e erros 5xx (sites que barram robôs ou estão instáveis) não entram.

Uso: python3 ferramentas/links_quebrados.py [arquivo.sql]
  Mostra os quebrados e, com o arquivo, escreve o SQL que grava a lista no D1 (tabela links_quebrados),
  lida pela agenda no resumo semanal (.github/agenda/relatorio.js).
"""
import concurrent.futures
import html
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "brotenatrilha.com.br"
IGNORAR_PASTAS = {".git", ".github", "functions", "node_modules", "ferramentas"}
# caminhos respondidos pelas funções do servidor (functions/), sem arquivo no repositório
DO_SERVIDOR = ("/api/", "/r/", "/mapa/", "/cdn-cgi/")
NAVEGADOR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LINK = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.I)
SCRIPT = re.compile(r"<script\b.*?</script>", re.I | re.S)   # links montados pelo JavaScript ficam de fora (estão pela metade)


def paginas():
    for pasta, subpastas, arquivos in os.walk(RAIZ):
        subpastas[:] = [s for s in subpastas if s not in IGNORAR_PASTAS]
        for a in arquivos:
            if a.endswith(".html"):
                yield os.path.join(pasta, a)


def endereco_da_pagina(arquivo):
    """D:/.../pedais/x/index.html → /pedais/x/"""
    rel = os.path.relpath(arquivo, RAIZ).replace(os.sep, "/")
    return "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)


def redirecionamentos():
    """origens do _redirects: as exatas e as com * no fim"""
    exatas, prefixos = set(), []
    caminho = os.path.join(RAIZ, "_redirects")
    if os.path.exists(caminho):
        for linha in open(caminho, encoding="utf-8"):
            partes = linha.split()
            if not partes or partes[0].startswith("#"):
                continue
            if partes[0].endswith("*"):
                prefixos.append(partes[0][:-1])
            else:
                exatas.add(partes[0])
    return exatas, prefixos


def interno_existe(caminho, exatas, prefixos):
    if caminho.startswith(DO_SERVIDOR) or caminho in exatas or any(caminho.startswith(p) for p in prefixos):
        return True
    local = os.path.join(RAIZ, urllib.parse.unquote(caminho).lstrip("/"))
    if caminho.endswith("/"):
        return os.path.isfile(os.path.join(local, "index.html"))
    return os.path.isfile(local) or os.path.isfile(os.path.join(local, "index.html"))


def codigo_do_youtube(url):
    """o código do vídeo, ou None se não for link de um vídeo"""
    u = urllib.parse.urlsplit(url)
    host = u.netloc.lower().removeprefix("www.").removeprefix("m.")
    if host == "youtu.be":
        return u.path.strip("/").split("/")[0] or None
    if host in ("youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            return urllib.parse.parse_qs(u.query).get("v", [None])[0]
        m = re.match(r"/(?:embed|shorts|live)/([A-Za-z0-9_-]{11})$", u.path)
        if m and m.group(1) == "videoseries":    # /embed/videoseries?list=... é playlist, não vídeo
            return None
        return m.group(1) if m else None
    return None


def problema_de(url):
    """"" se o link responde (ou não dá para saber), senão o problema"""
    video = codigo_do_youtube(url)
    alvo = ("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + video)) if video else url
    pedido = urllib.request.Request(alvo, headers={"User-Agent": NAVEGADOR, "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with urllib.request.urlopen(pedido, timeout=25):
            return ""
    except urllib.error.HTTPError as e:
        if video and e.code in (400, 404):         # o oEmbed responde 400 (código que não existe) ou 404 (apagado/privado)
            return "vídeo apagado ou privado"
        if e.code in (404, 410):
            return f"responde {e.code}"
        return ""                                   # 403, 429, 5xx...: não dá para afirmar que quebrou
    except Exception as e:                          # nome que não existe mais, conexão recusada, tempo esgotado
        motivo = getattr(e, "reason", e)
        return f"não responde ({str(motivo)[:80]})"


def conferir(url):
    problema = problema_de(url)
    if problema:                                    # confirma depois de um tempo: pode ter sido instabilidade
        time.sleep(30)
        problema = problema_de(url)
    return url, problema


def main():
    exatas, prefixos = redirecionamentos()
    quebrados = {}                                  # endereço → (problema, páginas onde aparece)
    externos = {}                                   # endereço → páginas
    for arquivo in paginas():
        pagina = endereco_da_pagina(arquivo)
        for bruto in LINK.findall(SCRIPT.sub("", open(arquivo, encoding="utf-8", errors="ignore").read())):
            link = html.unescape(bruto).strip()
            if not link or link.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "blob:")) or "${" in link or "{{" in link:
                continue
            absoluto = urllib.parse.urljoin("https://" + SITE + pagina, link)
            u = urllib.parse.urlsplit(absoluto)
            if u.scheme not in ("http", "https"):
                continue
            if u.netloc.lower().removeprefix("www.") == SITE:
                if not interno_existe(u.path or "/", exatas, prefixos):
                    quebrados.setdefault(u.path, ["página não existe", set()])[1].add(pagina)
            else:
                externos.setdefault(absoluto.split("#")[0], set()).add(pagina)

    print(f"{len(externos)} links para fora a conferir")
    with concurrent.futures.ThreadPoolExecutor(8) as grupo:
        for url, problema in grupo.map(conferir, sorted(externos)):
            if problema:
                quebrados[url] = [problema, externos[url]]

    for endereco, (problema, onde) in sorted(quebrados.items()):
        print(f"QUEBRADO {endereco}  ({problema})  em {', '.join(sorted(onde)[:3])}")
    print(f"{len(quebrados)} links quebrados")

    if len(sys.argv) > 1:
        def texto(s):
            return "'" + s.replace("'", "''") + "'"
        sql = ["CREATE TABLE IF NOT EXISTS links_quebrados (endereco TEXT PRIMARY KEY, problema TEXT, paginas TEXT);",
               "CREATE TABLE IF NOT EXISTS agenda_estado (nome TEXT PRIMARY KEY, valor INTEGER NOT NULL);",
               "DELETE FROM links_quebrados;"]
        for endereco, (problema, onde) in sorted(quebrados.items()):
            sql.append(f"INSERT INTO links_quebrados VALUES ({texto(endereco)}, {texto(problema)}, {texto(' '.join(sorted(onde)))});")
        # quando foi a procura: o resumo semanal só mostra a lista se ela é desta semana
        sql.append(f"INSERT INTO agenda_estado (nome, valor) VALUES ('links_verificados', {int(time.time() * 1000)}) "
                   "ON CONFLICT(nome) DO UPDATE SET valor = excluded.valor;")
        open(sys.argv[1], "w", encoding="utf-8").write("\n".join(sql) + "\n")


if __name__ == "__main__":
    main()
