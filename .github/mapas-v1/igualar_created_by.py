"""Troca o campo "created_by" do cabeçalho de um mapa Mapsforge gerado pelo do mapa oficial da iGPSPORT
("mapsforge-map-writer-0.16.Q"), como o patch do projeto TKlerx/igpsport-map-updater (patch_mapsforge_header.py)
faz para o iGS630, que segundo ele pode recusar ou travar com mapas de outro gerador.

O TKlerx só troca quando os dois textos têm o mesmo tamanho. O nosso gerador grava "mapsforge-map-writer-master-SNAPSHOT",
que é maior; para o arquivo não mudar de tamanho (os endereços dos subarquivos são absolutos), a sobra vira um comentário
no cabeçalho ("comment", campo opcional que vem logo antes do created_by). Se já houver comentário, ele cresce.

Uso: python igualar_created_by.py <mapa.map> [<mapa.map> ...]      (altera os arquivos no lugar)
"""
import sys

OFICIAL = b"mapsforge-map-writer-0.16.Q"


def ler_texto(b, p):
    """Lê um texto do cabeçalho (tamanho em VBE-U + bytes). Os textos aqui têm menos de 128 bytes: tamanho em 1 byte."""
    n = b[p]
    if n & 0x80:
        raise SystemExit("texto longo demais no cabeçalho")
    return b[p + 1:p + 1 + n], p + 1 + n


def igualar(caminho):
    with open(caminho, "r+b") as f:
        cab = bytearray(f.read(4096))
        i = cab.find(b"Mercator")
        if i < 0:
            raise SystemExit(f"{caminho}: não achei a projeção no cabeçalho")
        pos_flags = i + len(b"Mercator")
        flags = cab[pos_flags]
        p = pos_flags + 1
        if flags & 0x40: p += 8                      # posição inicial
        if flags & 0x20: p += 1                      # zoom inicial
        if flags & 0x10: _, p = ler_texto(cab, p)    # idioma
        inicio = p                                   # daqui em diante: [comentário] [created_by]
        comentario = b""
        if flags & 0x08: comentario, p = ler_texto(cab, p)
        if not flags & 0x04:
            raise SystemExit(f"{caminho}: sem created_by")
        criado, fim = ler_texto(cab, p)
        if criado == OFICIAL:
            print(f"{caminho}: já está como o oficial")
            return

        # o bloco [comentário][created_by] tem de continuar com o mesmo número de bytes
        tamanho = fim - inicio
        resto = tamanho - (1 + len(OFICIAL))         # bytes para o comentário (1 do tamanho + o texto)
        if resto < 1 or resto - 1 > 127:
            raise SystemExit(f"{caminho}: não cabe (bloco de {tamanho} bytes)")
        texto = (comentario + b" " if comentario else b"") + b"Gerado do OpenStreetMap"
        texto = texto[:resto - 1].ljust(resto - 1, b" ")
        novo = bytes([len(texto)]) + texto + bytes([len(OFICIAL)]) + OFICIAL
        assert len(novo) == tamanho
        cab[pos_flags] = flags | 0x08
        cab[inicio:fim] = novo
        f.seek(0)
        f.write(cab[:fim])
    print(f"{caminho}: created_by {criado.decode()} -> {OFICIAL.decode()}")


if __name__ == "__main__":
    for c in sys.argv[1:]:
        igualar(c)
