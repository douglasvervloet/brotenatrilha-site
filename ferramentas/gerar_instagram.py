"""Guarda no próprio site as publicações do Instagram @brotenatrilha e monta a seção "No Instagram" da página inicial (as 6 últimas) e a
página /fotos/ (todas).

Usa a API do Instagram (conta profissional). Com INSTAGRAM_USER_ID (login unificado da Meta: token de usuário do sistema, que não expira)
lê {id}/media em graph.facebook.com; sem ele, o login do Instagram antigo (token de 60 dias, renovado a cada rodada) lê /me/media em
graph.instagram.com. Lê as mídias (página por página) e grava cada miniatura em instagram/<id>.webp (horizontal 16:9, 800 x 450 px), para as páginas não dependerem
dos endereços de imagem do Instagram (que expiram). A seção da inicial fica entre os marcadores <!--INSTAGRAM--> e <!--/INSTAGRAM--> do
index.html e usa no celular as versões de 480 px de instagram/pequenas/; a página /fotos/ é feita de ferramentas/modelo_fotos.tpl. Sem token ou sem mídias, nada aparece. O token vem do segredo
INSTAGRAM_TOKEN (ferramentas/instagram_token.ps1) e nunca é gravado em arquivo.

Uso:  python ferramentas/gerar_instagram.py [index.html] [PASTA_DAS_MINIATURAS] [PAGINA_DE_FOTOS]        (precisa do Pillow)
Variáveis: INSTAGRAM_TOKEN; INSTAGRAM_USER_ID (login unificado); NA_INICIAL (padrão 6); TETO (padrão 1000 publicações); INSTAGRAM_API (só para teste).
"""
import html
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image

USUARIO = os.environ.get("INSTAGRAM_USER_ID", "").strip()   # com ele: login unificado (graph.facebook.com, token que não expira)
API = os.environ.get("INSTAGRAM_API", "https://graph.facebook.com/v23.0" if USUARIO else "https://graph.instagram.com").rstrip("/")
PERFIL = "https://www.instagram.com/brotenatrilha/"
LARGURA, ALTURA = 800, 450   # miniatura horizontal 16:9 (as fotos do canal são horizontais)
PEQUENA = (480, 270)         # versão leve, só para a página inicial
AGENTE = "brotenatrilha.com.br (contato@brotenatrilha.com.br)"
CAMPOS = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp"
RAIZ_DO_SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pedir(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def pedir_json(url):
    try:
        return json.loads(pedir(url).decode("utf-8"))
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code}: {corpo}") from None


def renovar(token):
    """Renova o token (só renova se tem 24 h ou mais; antes disso devolve o mesmo). Devolve o token a usar."""
    url = f"{API}/refresh_access_token?grant_type=ig_refresh_token&access_token={urllib.parse.quote(token)}"
    try:
        novo = pedir_json(url).get("access_token") or token
    except RuntimeError as e:
        print(f"::warning::Não foi possível renovar o token do Instagram ({e}). Se a leitura abaixo falhar, gere outro token (instagram_token.ps1).")
        return token
    if novo != token:
        print("::warning::O Instagram devolveu um token diferente na renovação: gere o segredo de novo (instagram_token.ps1) antes de o atual vencer.")
        return novo
    print("Token do Instagram renovado (mais 60 dias).")
    return token


def ler_midias(token, teto):
    """Todas as mídias, da mais nova para a mais antiga, seguindo as páginas da API (100 por vez) até o teto."""
    url = f"{API}/{USUARIO or 'me'}/media?fields={CAMPOS}&limit=100&access_token={urllib.parse.quote(token)}"
    midias = []
    while url and len(midias) < teto:
        pagina = pedir_json(url)
        midias += pagina.get("data", [])
        url = (pagina.get("paging") or {}).get("next")
    return midias[:teto]


def endereco_da_imagem(m):
    """A imagem de uma mídia: o vídeo usa a miniatura dele; foto e carrossel, a própria imagem (a do carrossel é a primeira)."""
    return m.get("thumbnail_url") if m.get("media_type") == "VIDEO" else m.get("media_url")


def gravar_miniatura(dados, caminho):
    """Corta a imagem para 16:9 (foto horizontal quase não perde nada; vertical perde cima e baixo, com um pouco mais de peso no alto) e reduz."""
    imagem = Image.open(io.BytesIO(dados)).convert("RGB")
    largura, altura = imagem.size
    if largura * ALTURA >= altura * LARGURA:   # mais larga que 16:9: corta os lados, no centro
        nova = round(altura * LARGURA / ALTURA)
        esq, topo, caixa_l, caixa_a = (largura - nova) // 2, 0, nova, altura
    else:                                      # mais alta que 16:9: corta cima e baixo
        nova = round(largura * ALTURA / LARGURA)
        esq, topo, caixa_l, caixa_a = 0, round((altura - nova) * 0.4), largura, nova
    imagem.crop((esq, topo, esq + caixa_l, topo + caixa_a)).resize((LARGURA, ALTURA), Image.LANCZOS).save(caminho, "WEBP", quality=80, method=6)


def atualizar_pequenas(ids, pasta):
    """Deixa em <pasta>/pequenas/ só a versão leve das publicações da página inicial."""
    pequenas = os.path.join(pasta, "pequenas")
    os.makedirs(pequenas, exist_ok=True)
    for i in ids:
        destino = os.path.join(pequenas, f"{i}.webp")
        if not os.path.exists(destino):
            Image.open(os.path.join(pasta, f"{i}.webp")).resize(PEQUENA, Image.LANCZOS).save(destino, "WEBP", quality=80, method=6)
    for arquivo in os.listdir(pequenas):
        if arquivo[:-5] not in ids:
            os.remove(os.path.join(pequenas, arquivo))


def legenda_curta(texto, limite=110):
    um_espaco = " ".join((texto or "").split())
    return um_espaco if len(um_espaco) <= limite else um_espaco[: limite - 1].rstrip() + "…"


def azulejos(midias, pasta, com_pequena=False):
    """Os <a> da grade: a miniatura (com a versão leve, se houver), a marca de reel ou carrossel e a legenda (aparece com o mouse)."""
    itens = []
    for m in midias:
        legenda = legenda_curta(m.get("caption"))
        texto = html.escape(legenda or "Publicação no Instagram", quote=True)
        marca = '<span class="tipo">▶ Reel</span>' if m.get("media_type") == "VIDEO" else '<span class="tipo">⧉</span>' if m.get("media_type") == "CAROUSEL_ALBUM" else ""
        legenda_html = f'<span class="legenda">{html.escape(legenda)}</span>' if legenda else ""
        imagem = f'/{pasta}/{m["id"]}.webp'
        leve = (f' srcset="/{pasta}/pequenas/{m["id"]}.webp {PEQUENA[0]}w, {imagem} {LARGURA}w" sizes="(max-width: 600px) 46vw, 350px"'
                if com_pequena else "")
        itens.append(
            f'<a href="{html.escape(m["permalink"], quote=True)}" target="_blank" rel="noopener noreferrer" aria-label="{texto}">'
            f'<img src="{imagem}"{leve} width="{LARGURA}" height="{ALTURA}" loading="lazy" alt="{texto}">{marca}{legenda_html}</a>'
        )
    return "\n        ".join(itens)


def secao_da_inicial(midias, pasta):
    return f"""<section id="instagram">
    <div class="miolo">
      <h2 class="titulo">No Instagram</h2>
      <p class="lead">Fotos e bastidores dos pedais no @brotenatrilha.</p>
      <div class="insta-grade">
        {azulejos(midias, pasta, com_pequena=True)}
      </div>
      <div class="insta-rodape"><a class="botao principal" href="/fotos/">Ver todas as fotos</a> <a class="botao contorno" href="{PERFIL}" target="_blank" rel="noopener">Seguir no Instagram</a></div>
    </div>
  </section>"""


def escrever_na_inicial(caminho_da_pagina, bloco):
    texto = open(caminho_da_pagina, encoding="utf-8").read()
    padrao = re.compile(r"(<!--INSTAGRAM-->).*?(<!--/INSTAGRAM-->)", re.S)
    if not padrao.search(texto):
        raise RuntimeError("faltam os marcadores <!--INSTAGRAM--> e <!--/INSTAGRAM--> no index.html")
    novo = padrao.sub(lambda m: f"{m.group(1)}\n  {bloco}\n  {m.group(2)}", texto, count=1)
    if novo != texto:
        open(caminho_da_pagina, "w", encoding="utf-8", newline="").write(novo)
        return True
    return False


def escrever_pagina_de_fotos(caminho, midias, pasta):
    modelo = open(os.path.join(RAIZ_DO_SITE, "ferramentas", "modelo_fotos.tpl"), encoding="utf-8").read()
    # a navegação do site (menu e rodapé) é aplicada na publicação, sobre o que este arquivo traz
    pagina = modelo.replace("{{GRADE}}", azulejos(midias, pasta))
    antigo = open(caminho, encoding="utf-8").read() if os.path.exists(caminho) else ""
    if antigo.replace("\r\n", "\n") == pagina.replace("\r\n", "\n"):
        return False
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    open(caminho, "w", encoding="utf-8", newline="").write(pagina)
    return True


def main():
    pagina = sys.argv[1] if len(sys.argv) > 1 else "index.html"
    pasta = sys.argv[2] if len(sys.argv) > 2 else "instagram"
    fotos = sys.argv[3] if len(sys.argv) > 3 else os.path.join("fotos", "index.html")
    token = os.environ.get("INSTAGRAM_TOKEN", "").strip()
    if not token:
        print("Segredo INSTAGRAM_TOKEN ainda não cadastrado: nada a fazer (a seção e a página de fotos ficam de fora).")
        return 0
    if not USUARIO:   # o token do login unificado não vence; só o do login do Instagram é renovado
        token = renovar(token)
    try:
        midias = ler_midias(token, int(os.environ.get("TETO", "1000")))
    except RuntimeError as e:
        print(f"::error::Não consegui ler as publicações do Instagram: {e}. Gere outro token (ferramentas/instagram_token.ps1).")
        return 1
    midias = [m for m in midias if endereco_da_imagem(m) and m.get("permalink")]
    if not midias:
        print("O Instagram não devolveu publicações com imagem: as páginas ficam como estão.")
        return 0
    os.makedirs(pasta, exist_ok=True)
    novas = 0
    for m in midias:
        destino = os.path.join(pasta, f'{m["id"]}.webp')
        if not os.path.exists(destino):   # a miniatura de uma publicação não muda: só baixa a nova
            try:
                gravar_miniatura(pedir(endereco_da_imagem(m)), destino)
                novas += 1
            except (urllib.error.URLError, OSError) as e:
                print(f'::warning::Miniatura de {m["id"]} não baixou ({e}); entra na próxima rodada.')
    midias = [m for m in midias if os.path.exists(os.path.join(pasta, f'{m["id"]}.webp'))]   # sem miniatura, sem quadrado quebrado
    for arquivo in os.listdir(pasta):   # sai o que deixou de existir no Instagram
        if arquivo.endswith(".webp") and arquivo[:-5] not in {m["id"] for m in midias}:
            os.remove(os.path.join(pasta, arquivo))
    registro = [{"id": m["id"], "tipo": m.get("media_type"), "data": m.get("timestamp"), "link": m["permalink"]} for m in midias]
    open(os.path.join(pasta, "publicacoes.json"), "w", encoding="utf-8").write(json.dumps(registro, ensure_ascii=False, indent=1) + "\n")
    nome_da_pasta = os.path.basename(pasta.rstrip("/\\"))
    da_inicial = midias[: int(os.environ.get("NA_INICIAL", "6"))]
    atualizar_pequenas([m["id"] for m in da_inicial], pasta)
    inicial = escrever_na_inicial(pagina, secao_da_inicial(da_inicial, nome_da_pasta))
    todas = escrever_pagina_de_fotos(fotos, midias, nome_da_pasta)
    print(f"{len(midias)} publicações ({novas} miniaturas novas); inicial {'atualizada' if inicial else 'igual'}, página de fotos {'atualizada' if todas else 'igual'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
