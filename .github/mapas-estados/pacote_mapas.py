"""Prepara os arquivos de mapa para publicar e grava um .json com os dados que as páginas do site mostram.

  python pacote_mapas.py mapa <arquivo.map> <data AAAA-MM-DD>
      V3: um mapa só. Grava <arquivo>.json com nome, tamanho, MD5, SHA-256 e a data dos dados.

  python pacote_mapas.py zip <pasta com os BR*.map> <saida.zip> <data AAAA-MM-DD>
      V1 e V2: junta os mapas dos estados num .zip com um MD5.txt e grava <saida>.json,
      que também traz o MD5 de cada estado (para a lista "Estados e MD5" e o botão do map_md5_list.cfg).

  python pacote_mapas.py estados <pasta com os BR*.map> <saida.json>
      V3: grava <saida.json> com a data dos dados e o arquivo, o tamanho e o MD5 de cada estado.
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
                   "mapas": por_estado, "tamanhos": {m.name: m.stat().st_size for m in mapas}})


def estados(pasta, saida):
    mapas, datas = [], set()
    for m in sorted(pathlib.Path(pasta).glob("BR*.map")):
        if m.stat().st_size < 1 << 20:
            sys.exit(f"{m.name}: mapa pequeno demais ({m.stat().st_size} bytes)")
        mapas.append({"arquivo": m.name, "bytes": m.stat().st_size, "md5": hashes(m)[0]})
        datas.add(f"20{m.name[6:8]}-{m.name[8:10]}-{m.name[10:12]}")          # BR2400 + AAMMDD + ...
        print(f"| {m.name} | {m.stat().st_size / 1048576:.0f} MB | {mapas[-1]['md5'].upper()} |")
    if len({m["arquivo"][:6] for m in mapas}) != len(mapas):
        sys.exit("dois mapas do mesmo estado")
    if len(datas) != 1:
        sys.exit(f"esperava estados com a mesma data, achei: {datas}")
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
