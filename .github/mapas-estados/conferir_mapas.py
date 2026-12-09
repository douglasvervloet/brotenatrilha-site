"""Confere os mapas gerados e grava um .json com o que as páginas do site mostram.

  python conferir_mapas.py <pasta com os BR*.map> <saida.json>

O .json tem a data dos dados e o arquivo, o tamanho e o MD5 de cada estado.
"""
import hashlib
import json
import pathlib
import sys


def conferir(pasta, saida):
    mapas, datas = [], set()
    for m in sorted(pathlib.Path(pasta).glob("BR*.map")):
        if m.stat().st_size < 1 << 20:
            sys.exit(f"{m.name}: mapa pequeno demais ({m.stat().st_size} bytes)")
        md5 = hashlib.md5(m.read_bytes()).hexdigest()
        mapas.append({"arquivo": m.name, "bytes": m.stat().st_size, "md5": md5})
        datas.add(f"20{m.name[6:8]}-{m.name[8:10]}-{m.name[10:12]}")          # BR2400 + AAMMDD + ...
        print(f"| {m.name} | {m.stat().st_size / 1048576:.0f} MB | {md5.upper()} |")
    if len({m["arquivo"][:6] for m in mapas}) != len(mapas):
        sys.exit("dois mapas do mesmo estado")
    if len(datas) != 1:
        sys.exit(f"esperava estados com a mesma data, achei: {datas}")
    pathlib.Path(saida).write_text(json.dumps({"data": datas.pop(), "mapas": mapas}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    conferir(sys.argv[1], sys.argv[2])
