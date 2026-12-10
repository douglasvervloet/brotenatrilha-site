#!/usr/bin/env python3
"""
Atualiza mapas/firmwares.json, a lista de versões de firmware por aparelho do formulário "Testou no seu aparelho?"
(mapas/igpsport-v1/ e -v3/). Roda uma vez por dia em estatisticas.yml.

A página de suporte da iGPSPORT só mostra a versão mais nova. Por isso cada versão nova entra no começo da lista e as antigas
ficam. Se a consulta de um aparelho falhar, a lista dele fica como está.

Uso:  python ferramentas/gerar_firmwares.py
"""
import json
import pathlib
import urllib.request

ARQUIVO = pathlib.Path(__file__).resolve().parent.parent / "mapas" / "firmwares.json"
CONSULTA = "https://prod.en.igpsport.com/service/sportg/device4j/soft-version/deviceFirmwareDetails?language=en&softTypeId="
# o número de cada aparelho no catálogo da iGPSPORT (o mesmo da página /support/product/firmware?id=...)
APARELHOS = {"iGS630S": 1049, "iGS630": 34, "BSC300T": 1059, "BSC300": 1047, "BiNavi": 1063, "BiNavi Air": 1072, "iGS800": 1054, "BSC500": 1076}


def versao_mais_nova(aparelho):
    pedido = urllib.request.Request(CONSULTA + str(APARELHOS[aparelho]), headers={"User-Agent": "brotenatrilha.com.br"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        dados = json.load(r)["data"]
    if dados["deviceName"].strip() != aparelho:
        raise ValueError(f"veio outro aparelho: {dados['deviceName']}")
    return dados["verName"].strip()


def main():
    versoes = json.loads(ARQUIVO.read_text(encoding="utf-8")) if ARQUIVO.exists() else {}
    for aparelho in APARELHOS:
        lista = versoes.setdefault(aparelho, [])
        try:
            nova = versao_mais_nova(aparelho)
        except Exception as e:                           # site fora do ar ou resposta diferente: não derruba o robô
            print(f"::warning::Firmware do {aparelho} não atualizado: {e}")
            continue
        if nova and nova not in lista:
            lista.insert(0, nova)
            print(f"{aparelho}: {nova}")
    ARQUIVO.write_text(json.dumps(versoes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
