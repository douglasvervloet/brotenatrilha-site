"""Prepara os arquivos de mapa para publicar e grava um .json com os dados que as páginas do site mostram.

  python pacote_mapas.py mapa <arquivo.map> <data AAAA-MM-DD>
      V3: um mapa só. Grava <arquivo>.json com nome, tamanho, MD5, SHA-256 e a data dos dados.

  python pacote_mapas.py zip <pasta com os BR*.map> <saida.zip> <data AAAA-MM-DD>
      V1 e V2: junta os mapas dos estados num .zip com um MD5.txt e grava <saida>.json,
      que também traz o MD5 de cada estado (para a lista "Estados e MD5" e o botão do map_md5_list.cfg).

  python pacote_mapas.py estados <pasta> <saida.json>
      V3 por estado: a pasta tem uma subpasta por estado (mapa-v3-BR2400/BR0000....map, como o GitHub Actions baixa
      os artefatos; o nome BR0000 não diz o estado). Grava <saida.json> com código, arquivo, tamanho e MD5 de cada um.
"""
import hashlib
import json
import pathlib
import sys
import zipfile


def hashes(caminho):
    """MD5 e SHA-256 lendo o arquivo em pedaços (o mapa do Brasil tem mais de 1 GB)."""
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(8 << 20), b""):
            md5.update(bloco)
            sha.update(bloco)
    return md5.hexdigest(), sha.hexdigest()


def gravar(destino, info):
    pathlib.Path(str(destino) + ".json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{info['arquivo']}: {info['bytes']} bytes, MD5 {info['md5']}")


def mapa(arquivo, data):
    arquivo = pathlib.Path(arquivo)
    md5, sha = hashes(arquivo)
    gravar(arquivo, {"arquivo": arquivo.name, "bytes": arquivo.stat().st_size, "md5": md5, "sha256": sha, "data": data})


def pacote(pasta, saida, data):
    mapas = sorted(pathlib.Path(pasta).glob("BR*.map"))
    if len(mapas) != 27:
        sys.exit(f"esperava 27 mapas de estado em {pasta}, achei {len(mapas)}")
    por_estado = {m.name: hashes(m)[0] for m in mapas}
    saida = pathlib.Path(saida)
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for m in mapas:
            z.write(m, m.name)
        z.writestr("MD5.txt", "".join(f"{v}  {k}\n" for k, v in por_estado.items()))
    md5, sha = hashes(saida)
    gravar(saida, {"arquivo": saida.name, "bytes": saida.stat().st_size, "md5": md5, "sha256": sha, "data": data,
                   "mapas": por_estado})


def estados(pasta, saida):
    mapas, datas = [], set()
    for sub in sorted(pathlib.Path(pasta).iterdir()):
        arquivos = list(sub.glob("BR0000*.map"))
        if len(arquivos) != 1:
            sys.exit(f"{sub.name}: esperava um mapa BR0000, achei {len(arquivos)}")
        m = arquivos[0]
        if m.stat().st_size < 1 << 20:
            sys.exit(f"{sub.name}: mapa pequeno demais ({m.stat().st_size} bytes)")
        codigo = sub.name.split("-")[-1]                     # mapa-v3-BR2400 -> BR2400
        mapas.append({"codigo": codigo, "arquivo": m.name, "bytes": m.stat().st_size, "md5": hashes(m)[0]})
        datas.add("20" + m.name[6:8] + "-" + m.name[8:10] + "-" + m.name[10:12])   # BR0000 + AAMMDD + ...
        print(f"| {codigo} | {m.name} | {m.stat().st_size / 1048576:.0f} MB | {mapas[-1]['md5'].upper()} |")
    if len({m["arquivo"] for m in mapas}) != len(mapas):
        sys.exit("dois estados com o mesmo nome de arquivo")
    if len(datas) != 1:
        sys.exit(f"estados com datas diferentes: {datas}")
    pathlib.Path(saida).write_text(json.dumps({"data": datas.pop(), "mapas": mapas}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "mapa":
        mapa(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "zip":
        pacote(sys.argv[2], sys.argv[3], sys.argv[4])
    elif len(sys.argv) == 4 and sys.argv[1] == "estados":
        estados(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
