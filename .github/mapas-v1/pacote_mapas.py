"""Prepara os arquivos de mapa para publicar e grava um .json com os dados que as páginas do site mostram.

  python pacote_mapas.py mapa <arquivo.map> <data AAAA-MM-DD>
      V3: um mapa só. Grava <arquivo>.json com nome, tamanho, MD5, SHA-256 e a data dos dados.

  python pacote_mapas.py zip <pasta com os BR*.map> <saida.zip> <data AAAA-MM-DD>
      V1 e V2: junta os mapas dos estados num .zip com um MD5.txt e grava <saida>.json,
      que também traz o MD5 de cada estado (para a lista "Estados e MD5" e o botão do map_md5_list.cfg).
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


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "mapa":
        mapa(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "zip":
        pacote(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        sys.exit(__doc__)
