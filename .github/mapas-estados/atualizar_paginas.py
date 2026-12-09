"""Atualiza as páginas de mapas do site com os dados de uma geração nova (os .json do pacote_mapas.py).

  python atualizar_paginas.py <pasta do site> [--v3 <mapa.map.json>] [--v1 <pacote.zip.json>]
                               [--v3-estados <estados.json>] [--conferir-v3-estados <estados.json>] [--hoje AAAA-MM-DD]

Troca, em cada página: nome do arquivo (botão, quadro e comando do MD5), tamanho, data dos dados, MD5, SHA-256,
o mês em "Dados de <mês> de <ano>" e, no V1 e V2, a lista "Estados e MD5". Põe a data de hoje no sitemap.xml
e no gerar_pedais.py (que regera o sitemap). No fim imprime "ANTIGOS: ..." com os arquivos que saíram do site,
para apagar do R2 depois que a página nova estiver no ar.
--v3-estados refaz a seção "Por estado" da página V3 (entre <!-- estados-v3 --> e <!-- /estados-v3 -->), com o
.json do "pacote_mapas.py estados". --conferir-v3-estados só confere se cada estado tem tamanho parecido com o do ar.
"""
import argparse
import datetime
import json
import pathlib
import re
import sys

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
SECAO_V3 = re.compile(r"(<!-- estados-v3 -->)(.*?)(<!-- /estados-v3 -->)", re.S)
SETA = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>')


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


def no_ar_v3_estados(texto):
    """Estados que estão na página V3 agora: {código: (arquivo, bytes)}."""
    return {c: (a, int(b)) for a, b, c in
            re.findall(r'<option value="(BR0000\w+\.map)" data-bytes="(\d+)"[^>]*data-codigo="(BR\d{4})"', texto)}


def conferir_v3_estados(site, info):
    """Cada estado novo entre 70% e 150% do que está no ar (sinal de geração com problema). Na 1ª vez não há o que comparar."""
    no_ar = no_ar_v3_estados((site / "mapas/igpsport-v3/index.html").read_text(encoding="utf-8"))
    erros = [f"{m['codigo']}: {m['bytes'] >> 20} MB (no ar: {no_ar[m['codigo']][1] >> 20} MB)" for m in info["mapas"]
             if m["codigo"] in no_ar and not 0.7 <= m["bytes"] / no_ar[m["codigo"]][1] <= 1.5]
    if erros:
        sys.exit("Tamanho fora do esperado: " + "; ".join(erros))
    print(f"Tamanhos conferidos ({len(no_ar)} estados no ar).")


def pagina_v3_estados(site, info):
    p = site / "mapas/igpsport-v3/index.html"
    texto = p.read_text(encoding="utf-8")
    antigos = [a for a, _ in no_ar_v3_estados(texto).values()]
    data = datetime.date.fromisoformat(info["data"])
    opcoes = "".join(
        f'<option value="{m["arquivo"]}" data-bytes="{m["bytes"]}" data-tamanho="{m["bytes"] / 1048576:.0f} MB" '
        f'data-md5="{m["md5"].upper()}" data-codigo="{m["codigo"]}">{NOMES[m["codigo"]]}</option>'
        for m in sorted(info["mapas"], key=lambda m: NOMES[m["codigo"]]))
    secao = f"""
  <h2>Por estado</h2>
  <div class="painel">
    <p class="nota" style="margin:0 0 12px">Um estado só, no lugar do mapa do Brasil: arquivo menor e cópia mais rápida.</p>
    <select class="escolha" aria-label="Estado"><option value="">Escolha o estado</option>{opcoes}</select>
    <div class="numeros">
      <div class="nome"><span>Arquivo</span><b class="e-arquivo">—</b></div>
      <div><span>Tamanho do estado</span><b class="e-tamanho">—</b></div>
      <div><span>Dados de</span><b>{data:%d/%m/%Y}</b></div>
    </div>
    <button type="button" class="botao" data-arquivo="" disabled>Baixar o estado{SETA}</button>
    <p class="situacao" role="status" aria-live="polite"></p>
    <div class="hash">MD5 do estado<code class="e-md5">—</code></div>
  </div>
  """
    texto, n = SECAO_V3.subn(lambda m: m.group(1) + secao + m.group(3), texto)
    if n != 1:
        sys.exit(f"{p.name}: não achei os marcadores <!-- estados-v3 -->")
    p.write_text(texto, encoding="utf-8", newline="")
    return antigos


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
    a.add_argument("--v3-estados")
    a.add_argument("--conferir-v3-estados")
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
    if args.conferir_v3_estados:
        conferir_v3_estados(site, json.loads(pathlib.Path(args.conferir_v3_estados).read_text(encoding="utf-8")))
        sys.exit(0)
    if args.v3_estados:
        antigos += pagina_v3_estados(site, json.loads(pathlib.Path(args.v3_estados).read_text(encoding="utf-8")))
        if "igpsport-v3" not in paginas:
            paginas.append("igpsport-v3")
    if paginas:
        datas(site, paginas, args.hoje)
    print("ANTIGOS:", " ".join(antigos))
