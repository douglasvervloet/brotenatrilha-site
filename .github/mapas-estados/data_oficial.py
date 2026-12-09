"""Mostra a data dos dados do mapa oficial da iGPSPORT (AAAA-MM-DD), para a página dizer "oficial: junho de 2026".

  python data_oficial.py v1|v3

Consulta o catálogo público do suporte da iGPSPORT, como o TKlerx/igpsport-map-updater, e lê dos .zip oficiais só o
começo de cada mapa, onde está a data dos dados (a do nome do arquivo é a da publicação). Vale a do mapa mais novo.
"""
import datetime
import io
import json
import re
import struct
import sys
import urllib.error
import urllib.request
import zipfile

CATALOGO = "https://prod.en.igpsport.com/service/web/api/Map/MapInfoList?language=en&mapVersionId="
VERSOES = {"v1": "1f504832-9c67-11ef-a0af-000c29d603cc", "v3": "a959751a-21b5-44a3-b713-bc12ebb208ef"}


def abrir(url, **cabecalhos):
    pedido = urllib.request.Request(url, headers={"User-Agent": "igpsport-map-updater", **cabecalhos})
    return urllib.request.urlopen(pedido, timeout=60)


class ArquivoRemoto(io.RawIOBase):
    """Arquivo no servidor lido aos pedaços (HTTP Range), para o zipfile não baixar o .zip inteiro."""
    def __init__(self, url):
        self.url, self.pos = url, 0
        with abrir(url, Range="bytes=0-0") as r:
            self.tamanho = int(r.headers["Content-Range"].split("/")[1])

    def seekable(self):
        return True

    def seek(self, n, de=0):
        self.pos = n + (0, self.pos, self.tamanho)[de]
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        fim = self.tamanho if n < 0 else min(self.pos + n, self.tamanho)
        if fim <= self.pos:
            return b""
        with abrir(self.url, Range=f"bytes={self.pos}-{fim - 1}") as r:
            dados = r.read()
        self.pos += len(dados)
        return dados


def links(nos):
    for no in nos:
        url = (no.get("mapPathUrl") or "").strip().replace("\\", "/")
        if re.search(r"/BR\d{2,4}\.zip$", url):
            yield url
        yield from links(no.get("subList") or [])


def datas_dos_mapas(url):
    """Datas gravadas no cabeçalho dos mapas do .zip (milissegundos desde 1970, no byte 36)."""
    with zipfile.ZipFile(ArquivoRemoto(url)) as z:
        for nome in z.namelist():
            if re.search(r"BR\d{4}\d{6}[0-9A-Z]{12}\.map$", nome):      # não a visão geral nem as curvas de nível
                with z.open(nome) as mapa:
                    milissegundos = struct.unpack(">q", mapa.read(44)[36:])[0]
                yield datetime.datetime.fromtimestamp(milissegundos / 1000, datetime.timezone.utc).date()


if __name__ == "__main__":
    with abrir(CATALOGO + VERSOES[sys.argv[1]]) as r:
        urls = sorted(set(links(json.load(r)["data"])))
    datas = []
    for url in urls:
        try:
            datas += datas_dos_mapas(url)
        except urllib.error.HTTPError as e:
            if e.code != 404:                     # o catálogo do V1 lista um BR0000.zip que não existe
                raise
    if not datas:
        sys.exit("não achei a data do mapa oficial")
    print(max(datas))
