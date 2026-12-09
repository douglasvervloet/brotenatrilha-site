"""Atualiza as páginas de mapas do site com os dados de uma geração nova (os .json do pacote_mapas.py).

  python atualizar_paginas.py <pasta do site> [--v3 <mapa.map.json>] [--v1 <pacote.zip.json>] [--hoje AAAA-MM-DD]

Troca, em cada página: nome do arquivo (botão, quadro e comando do MD5), tamanho, data dos dados, MD5, SHA-256,
o mês em "Dados de <mês> de <ano>" e, no V1 e V2, a lista "Estados e MD5". Põe a data de hoje no sitemap.xml
e no gerar_pedais.py (que regera o sitemap). No fim imprime "ANTIGOS: ..." com os arquivos que saíram do site,
para apagar do R2 depois que a página nova estiver no ar.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


def trocar(texto, padrao, novo, onde):
    """Troca o padrão (regex) e falha se não achar: a página mudou e o script precisa ser revisto."""
    texto, n = re.subn(padrao, novo, texto)
    if n == 0:
        sys.exit(f"{onde}: não achei {padrao!r}")
    return texto


def comuns(texto, info, tamanho, rotulo, onde):
    """O que as duas páginas têm igual: tamanho, data dos dados, MD5, SHA-256 e o mês do "O que muda"."""
    data = datetime.date.fromisoformat(info["data"])
    texto = trocar(texto, r"(<span>Tamanho</span><b>)[^<]+(</b>)", rf"\g<1>{tamanho}\g<2>", onde)
    texto = trocar(texto, r"(<span>Dados do OpenStreetMap de</span><b>)[^<]+(</b>)",
                   rf"\g<1>{data:%d/%m/%Y}\g<2>", onde)
    # rotulo: "" no V3 ("MD5<code>") ou " do .zip" no V1 ("MD5 do .zip<code>")
    texto = trocar(texto, rf"(MD5{re.escape(rotulo)}<code>)[0-9A-Fa-f]{{32}}(</code>)", rf"\g<1>{info['md5'].upper()}\g<2>", onde)
    texto = trocar(texto, rf"(SHA-256{re.escape(rotulo)}<code>)[0-9A-Fa-f]{{64}}(</code>)",
                   rf"\g<1>{info['sha256'].upper()}\g<2>", onde)
    texto = trocar(texto, r"(<li>Dados de )\S+ de \d{4}( \(oficial)", rf"\g<1>{MESES[data.month - 1]} de {data.year}\g<2>",
                   onde)
    return texto


def pagina_v3(site, info):
    p = site / "mapas/igpsport-v3/index.html"
    texto = p.read_text(encoding="utf-8")
    antigo = re.search(r'data-arquivo="(BR0000\w+\.map)"', texto).group(1)
    texto = texto.replace(antigo, info["arquivo"])          # botão, quadro do arquivo e comando do MD5
    gb = f"{info['bytes'] / 1024 ** 3:.2f}".replace(".", ",") + " GB"
    texto = comuns(texto, info, gb, "", p.name)
    p.write_text(texto, encoding="utf-8", newline="")
    return antigo


def pagina_v1(site, info):
    p = site / "mapas/igpsport-v1/index.html"
    texto = p.read_text(encoding="utf-8")
    antigo = re.search(r'data-arquivo="(mapas-igpsport-v1-\w+\.zip)"', texto).group(1)
    texto = texto.replace(antigo, info["arquivo"])
    texto = comuns(texto, info, f"{info['bytes'] / 1048576:.0f} MB", " do .zip", p.name)

    # lista "Estados e MD5": arquivo e MD5 de cada estado (o data-md5 alimenta o botão do map_md5_list.cfg)
    def estado(m):
        codigo, nome = m.group(1), m.group(2)
        arquivo = next(k for k in info["mapas"] if k.startswith(codigo))
        md5 = info["mapas"][arquivo]
        return f'<li data-arquivo="{arquivo}" data-md5="{md5}"><code>{codigo}</code> {nome}<span class="md5">{md5.upper()}</span></li>'
    texto, n = re.subn(r'<li data-arquivo="(BR\d{4})[^"]*" data-md5="[^"]*"><code>BR\d{4}</code> ([^<]+)<span class="md5">[^<]*</span></li>',
                       estado, texto)
    if n != 27:
        sys.exit(f"{p.name}: esperava 27 estados na lista, achei {n}")
    p.write_text(texto, encoding="utf-8", newline="")
    return antigo


def datas(site, paginas, hoje):
    """Data de hoje no sitemap.xml e no gerar_pedais.py (que regera o sitemap) para as páginas atualizadas."""
    for nome in ("sitemap.xml", "ferramentas/gerar_pedais.py"):
        p = site / nome
        texto = p.read_text(encoding="utf-8")
        for pagina in paginas:
            url = re.escape(f"https://brotenatrilha.com.br/mapas/{pagina}/")
            texto = trocar(texto, rf"({url}</loc><lastmod>|{url}\", \")\d{{4}}-\d{{2}}-\d{{2}}", rf"\g<1>{hoje}", nome)
        p.write_text(texto, encoding="utf-8", newline="")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("site")
    a.add_argument("--v3")
    a.add_argument("--v1")
    a.add_argument("--hoje", default=datetime.date.today().isoformat())
    args = a.parse_args()
    site = pathlib.Path(args.site)
    antigos, paginas = [], []
    if args.v3:
        antigos.append(pagina_v3(site, json.loads(pathlib.Path(args.v3).read_text(encoding="utf-8"))))
        paginas.append("igpsport-v3")
    if args.v1:
        antigos.append(pagina_v1(site, json.loads(pathlib.Path(args.v1).read_text(encoding="utf-8"))))
        paginas.append("igpsport-v1")
    if paginas:
        datas(site, paginas, args.hoje)
    print("ANTIGOS:", " ".join(antigos))
