"""Atualiza as páginas de mapas do site com os dados de uma geração nova (os .json do pacote_mapas.py).

  python atualizar_paginas.py <pasta do site> [--v1 <pacote.zip.json>] [--v3-estados <estados.json>]
                               [--conferir-v3-estados <estados.json>] [--oficial AAAA-MM-DD] [--hoje AAAA-MM-DD]

Nas duas páginas, refaz a lista de estados por região (entre <!-- estados --> e <!-- /estados -->) e a data dos dados.
No V1, também o .zip com os 27 estados (nome, tamanho, MD5 e SHA-256). Põe a data de hoje no sitemap.xml e no
gerar_pedais.py (que regera o sitemap). No fim imprime "ANTIGOS: ..." com os arquivos que saíram do site,
para apagar do R2 depois que a página nova estiver no ar.
No R2 e na página, os mapas do V3 têm "v3-" na frente: o V1 e o V3 de um estado têm o mesmo nome de arquivo.
--oficial é a data do mapa oficial (data_oficial.py); vazia, a página fica com a que já tem.
--conferir-v3-estados só confere se cada estado tem tamanho parecido com o do ar.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys
import unicodedata

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]

# Códigos dos estados (os mesmos do catálogo oficial do iGS630S)
NOMES = {"BR0100": "Distrito Federal", "BR0200": "Goiás", "BR0300": "Mato Grosso", "BR0400": "Mato Grosso do Sul",
         "BR0500": "Acre", "BR0600": "Amapá", "BR0700": "Amazonas", "BR0800": "Pará", "BR0900": "Rondônia",
         "BR1000": "Roraima", "BR1100": "Tocantins", "BR1200": "Alagoas", "BR1300": "Bahia", "BR1400": "Ceará",
         "BR1500": "Maranhão", "BR1600": "Paraíba", "BR1700": "Pernambuco", "BR1800": "Piauí",
         "BR1900": "Rio Grande do Norte", "BR2000": "Sergipe", "BR2100": "Paraná", "BR2200": "Rio Grande do Sul",
         "BR2300": "Santa Catarina", "BR2400": "Espírito Santo", "BR2500": "Minas Gerais", "BR2600": "Rio de Janeiro",
         "BR2700": "São Paulo"}
# Regiões do IBGE, na ordem da página
REGIOES = {"Sudeste": ["BR2400", "BR2500", "BR2600", "BR2700"],
           "Sul": ["BR2100", "BR2200", "BR2300"],
           "Centro-Oeste": ["BR0100", "BR0200", "BR0300", "BR0400"],
           "Nordeste": ["BR1200", "BR1300", "BR1400", "BR1500", "BR1600", "BR1700", "BR1800", "BR1900", "BR2000"],
           "Norte": ["BR0500", "BR0600", "BR0700", "BR0800", "BR0900", "BR1000", "BR1100"]}
PAGINA_V1 = "mapas/igpsport-v1/index.html"
PAGINA_V3 = "mapas/igpsport-v3/index.html"


def trocar(texto, padrao, novo, onde):
    """Troca o padrão (regex) e falha se não achar: a página mudou e o script precisa ser revisto."""
    texto, n = re.subn(padrao, novo, texto, flags=re.S)
    if n == 0:
        sys.exit(f"{onde}: não achei {padrao!r}")
    return texto


def no_ar(texto):
    """Estados da lista da página: {código: (arquivo, bytes)}."""
    return {re.search(r"BR\d{4}", a).group(): (a, int(b)) for a, b in
            re.findall(r'<li data-arquivo="((?:v3-)?BR\w+\.map)"[^>]* data-bytes="(\d+)"', texto)}


def por_lista(texto, mapas, prefixo, onde):
    """Refaz a lista de estados, por região e em ordem alfabética. mapas: [{arquivo, bytes, md5}], um por estado."""
    por_codigo = {m["arquivo"][:6]: m for m in mapas}
    if len(mapas) != 27 or set(por_codigo) != set(NOMES):
        sys.exit(f"{onde}: esperava os 27 estados, recebi {len(mapas)} mapas")

    def item(codigo):
        m = por_codigo[codigo]
        return (f'<li data-arquivo="{prefixo}{m["arquivo"]}" data-md5="{m["md5"]}" data-bytes="{m["bytes"]}"><label><input type="checkbox">'
                f'<span class="nome">{NOMES[codigo]}</span><span class="tam">{m["bytes"] / 1048576:.0f} MB</span></label>'
                f'<span class="detalhe"><code>{codigo}</code> MD5 {m["md5"].upper()}</span></li>')

    def sem_acento(codigo):                                  # para Amapá ficar antes de Amazonas
        return unicodedata.normalize("NFD", NOMES[codigo]).encode("ascii", "ignore").lower()
    blocos = "\n".join(
        f'      <div class="regiao"><label class="titulo"><input type="checkbox"><span class="nome">{regiao}</span></label>'
        f'<ul class="estados">{"".join(item(c) for c in sorted(codigos, key=sem_acento))}</ul></div>'
        for regiao, codigos in REGIOES.items())
    return trocar(texto, r"(<!-- estados -->).*?( *<!-- /estados -->)", rf"\g<1>\n{blocos}\n\g<2>", onde)


def mes_e_ano(iso):
    data = datetime.date.fromisoformat(iso)
    return f"{MESES[data.month - 1]} de {data.year}"


def por_data(texto, iso, oficial, onde):
    """Data dos dados no quadro; na lista "O que muda", o mês dos nossos dados e o do mapa oficial."""
    data = datetime.date.fromisoformat(iso)
    texto = trocar(texto, r"(<span>Dados do OpenStreetMap de</span><b>)[^<]+(</b>)", rf"\g<1>{data:%d/%m/%Y}\g<2>", onde)
    texto = trocar(texto, r"(<li>Dados de )\S+ de \d{4}( \(oficial)", rf"\g<1>{mes_e_ano(iso)}\g<2>", onde)
    if oficial and f"(oficial: {mes_e_ano(oficial)})" not in texto:
        texto = trocar(texto, r"\(oficial: \S+ de \d{4}\)", f"(oficial: {mes_e_ano(oficial)})", onde)
        print(f"::warning::A iGPSPORT atualizou o mapa oficial ({mes_e_ano(oficial)}): rever a lista \"O que muda\" de {onde.parent.name}.")
    return texto


def pagina_v1(site, info, oficial):
    p = site / PAGINA_V1
    texto = p.read_text(encoding="utf-8")
    antigos = [re.search(r'data-arquivo="(mapas-igpsport-v1-\w+\.zip)"', texto).group(1)] + [a for a, _ in no_ar(texto).values()]
    texto = texto.replace(antigos[0], info["arquivo"])
    texto = trocar(texto, r"(<span>Tamanho</span><b>)[^<]+(</b>)", rf"\g<1>{info['bytes'] / 1048576:.0f} MB\g<2>", p)
    texto = trocar(texto, r"(MD5 do \.zip<code>)[0-9A-F]{32}", rf"\g<1>{info['md5'].upper()}", p)
    texto = trocar(texto, r"(SHA-256 do \.zip<code>)[0-9A-F]{64}", rf"\g<1>{info['sha256'].upper()}", p)
    mapas = [{"arquivo": a, "md5": md5, "bytes": info["tamanhos"][a]} for a, md5 in info["mapas"].items()]
    texto = por_data(por_lista(texto, mapas, "", p), info["data"], oficial, p)
    p.write_text(texto, encoding="utf-8", newline="")
    return antigos


def pagina_v3(site, info, oficial):
    p = site / PAGINA_V3
    texto = p.read_text(encoding="utf-8")
    antigos = [a for a, _ in no_ar(texto).values()]
    texto = por_data(por_lista(texto, info["mapas"], "v3-", p), info["data"], oficial, p)
    p.write_text(texto, encoding="utf-8", newline="")
    return antigos


def conferir_v3(site, info):
    """Cada estado novo entre 70% e 150% do que está no ar (sinal de geração com problema). Na 1ª vez não há o que comparar."""
    atuais = no_ar((site / PAGINA_V3).read_text(encoding="utf-8"))
    erros = []
    for m in info["mapas"]:
        codigo = m["arquivo"][:6]
        if codigo in atuais and not 0.7 <= m["bytes"] / atuais[codigo][1] <= 1.5:
            erros.append(f"{codigo}: {m['bytes'] >> 20} MB (no ar: {atuais[codigo][1] >> 20} MB)")
    if erros:
        sys.exit("Tamanho fora do esperado: " + "; ".join(erros))
    print(f"Tamanhos conferidos ({len(atuais)} estados no ar).")


def datas(site, paginas, hoje):
    """Data de hoje no sitemap.xml e no gerar_pedais.py (que regera o sitemap) para as páginas atualizadas."""
    for nome in ("sitemap.xml", "ferramentas/gerar_pedais.py"):
        p = site / nome
        texto = p.read_text(encoding="utf-8")
        for pagina in paginas:
            url = re.escape(f"https://brotenatrilha.com.br/mapas/{pagina}/")
            texto = trocar(texto, rf"({url}</loc><lastmod>|{url}\", \")\d{{4}}-\d{{2}}-\d{{2}}", rf"\g<1>{hoje}", nome)
        p.write_text(texto, encoding="utf-8", newline="")


def ler(arquivo):
    return json.loads(pathlib.Path(arquivo).read_text(encoding="utf-8"))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("site")
    a.add_argument("--v1")
    a.add_argument("--v3-estados")
    a.add_argument("--conferir-v3-estados")
    a.add_argument("--oficial", default="")
    a.add_argument("--hoje", default=datetime.date.today().isoformat())
    args = a.parse_args()
    site = pathlib.Path(args.site)
    if args.conferir_v3_estados:
        conferir_v3(site, ler(args.conferir_v3_estados))
        sys.exit(0)
    antigos, paginas = [], []
    if args.v1:
        antigos += pagina_v1(site, ler(args.v1), args.oficial)
        paginas.append("igpsport-v1")
    if args.v3_estados:
        antigos += pagina_v3(site, ler(args.v3_estados), args.oficial)
        paginas.append("igpsport-v3")
    datas(site, paginas, args.hoje)
    print("ANTIGOS:", " ".join(antigos))
