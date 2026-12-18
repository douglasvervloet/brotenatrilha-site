"""Gera as imagens de compartilhamento fixas do site e os ícones, em alta qualidade (rode na raiz do site):

    python ferramentas/gerar_imagens_do_site.py

Grava: compartilhar.jpg (início e páginas gerais), planejar-pedal/compartilhar.jpg (imagem padrão dos links de rota /r/; 1200x630, JPEG 4:4:4 para as bordas
do logo não ficarem borradas), logo.webp, favicon.png, favicon.ico, icone-192.png, icone-512.png, icone-maskable-512.png e apple-touch-icon.png (a partir do logo.png).
As imagens de cada pedal vêm do gerar_pedais.py.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONTES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes")
L, A = 1200, 630
FUNDO_ESCURO = (16, 35, 27)    # #10231b, a mesma cor da borda externa do logo


def fonte(tamanho, negrito=True):
    return ImageFont.truetype(os.path.join(FONTES, "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"), tamanho)


def fundo_degrade():
    tela = Image.new("RGB", (L, A), (15, 34, 24))
    d = ImageDraw.Draw(tela)
    for y in range(A):
        k = y / A
        d.line([(0, y), (L, y)], fill=(int(30 - 15 * k), int(74 - 40 * k), int(48 - 24 * k)))
    return tela


def linhas(desenho, texto, f, largura):
    saida, atual = [], ""
    for palavra in texto.split():
        teste = (atual + " " + palavra).strip()
        if desenho.textlength(teste, font=f) <= largura or not atual:
            atual = teste
        else:
            saida.append(atual)
            atual = palavra
    return saida + ([atual] if atual else [])


def salvar(tela, caminho):
    tela.save(caminho, "JPEG", quality=95, subsampling=0, optimize=True, progressive=True)
    print(f"  {os.path.relpath(caminho, RAIZ)}: {round(os.path.getsize(caminho) / 1024)} KB")


def rodape(tela, x, largura_max, logo):
    """O logo pequeno, centralizado sobre o endereço, no canto de baixo da coluna de texto."""
    d = ImageDraw.Draw(tela)
    texto = "brotenatrilha.com.br"
    tam = 28
    while tam > 16 and d.textlength(texto, font=fonte(tam)) > largura_max:
        tam -= 1
    f = fonte(tam)
    larg = d.textlength(texto, font=f)
    marca = logo.resize((84, 84), Image.LANCZOS)
    tela.paste(marca, (int(x + (larg - 84) / 2), A - 44 - tam - 12 - 84), marca)
    d.text((x, A - 44 - tam), texto, font=f, fill=(255, 255, 255))


def imagem_inicial(logo):
    tela = Image.new("RGB", (L, A), FUNDO_ESCURO)
    marca = logo.resize((512, 512), Image.LANCZOS)                     # o logo em 512 px, qualquer que seja o tamanho do logo.png
    tela.paste(marca, ((L - 512) // 2, (A - 512) // 2), marca)
    salvar(tela, os.path.join(RAIZ, "compartilhar.jpg"))


def imagem_planejar(logo):
    tela = fundo_degrade()
    previa = Image.open(os.path.join(RAIZ, "planejar-pedal", "previa.webp")).convert("RGB")
    largura = 660
    previa = previa.resize((largura, round(previa.height * largura / previa.width)), Image.LANCZOS)
    ss = 2
    mascara = Image.new("L", (previa.width * ss, previa.height * ss), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, previa.width * ss - 1, previa.height * ss - 1), radius=24 * ss, fill=255)
    mascara = mascara.resize(previa.size, Image.LANCZOS)
    y = (A - previa.height) // 2
    tela.paste(previa, (40, y), mascara)
    d = ImageDraw.Draw(tela)
    d.rounded_rectangle((40, y, 40 + previa.width, y + previa.height), radius=24, outline=(255, 255, 255), width=2)
    x = 40 + largura + 40
    d.text((x, 70), "Planejar pedal", font=fonte(50), fill=(255, 255, 255))
    yy = 150
    for linha in linhas(d, "Desenhe a rota do seu pedal e veja subidas, terreno, vento e a previsão do tempo.", fonte(26, False), L - x - 40):
        d.text((x, yy), linha, font=fonte(26, False), fill=(224, 238, 228))
        yy += 40
    rodape(tela, x, L - x - 40, logo)
    salvar(tela, os.path.join(RAIZ, "planejar-pedal", "compartilhar.jpg"))


def icones(logo):
    def pasta(nome):
        return os.path.join(RAIZ, nome)

    def tamanho_kb(nome):
        return round(os.path.getsize(pasta(nome)) / 1024)

    logo.resize((512, 512), Image.LANCZOS).save(pasta("logo.webp"), "WEBP", quality=92, method=6)    # mantém a transparência
    print(f"  logo.webp: {tamanho_kb('logo.webp')} KB")
    logo.resize((512, 512), Image.LANCZOS).quantize(colors=256, method=Image.FASTOCTREE).save(pasta("icone-512.png"), optimize=True)
    print(f"  icone-512.png: {tamanho_kb('icone-512.png')} KB")
    # Ícone maskable (Android recorta em círculo/squircle): fundo sólido da cor da borda do logo e logo em 440 px (~86%, dentro da safe zone)
    maskable = Image.new("RGB", (512, 512), FUNDO_ESCURO)
    marca = logo.resize((440, 440), Image.LANCZOS)
    maskable.paste(marca, ((512 - 440) // 2, (512 - 440) // 2), marca)
    maskable.save(pasta("icone-maskable-512.png"), optimize=True)
    print(f"  icone-maskable-512.png: {tamanho_kb('icone-maskable-512.png')} KB")
    for nome, lado in (("icone-192.png", 192), ("apple-touch-icon.png", 180), ("favicon.png", 48)):    # RGBA, com fundo transparente
        logo.resize((lado, lado), Image.LANCZOS).save(pasta(nome), optimize=True)
        print(f"  {nome}: {tamanho_kb(nome)} KB")
    logo.save(pasta("favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("  favicon.ico: ok")


if __name__ == "__main__":
    logo = Image.open(os.path.join(RAIZ, "logo.png")).convert("RGBA")
    imagem_inicial(logo)
    imagem_planejar(logo)
    icones(logo)
    sys.exit(0)
