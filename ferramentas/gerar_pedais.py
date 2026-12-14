#!/usr/bin/env python3
"""
Gera as páginas de pedais do site (a lista /pedais/, uma página por pedal, o "Último pedal" da página inicial e o sitemap)
a partir do Strava e do canal do YouTube.

- Busca no Strava as atividades públicas cujo nome começa com "Brote na Trilha" (precisa de STRAVA_CLIENT_ID,
  STRAVA_CLIENT_SECRET e STRAVA_REFRESH_TOKEN; o escopo activity:read já deixa de fora as zonas de privacidade).
- Casa cada pedal com o vídeo do canal pelo título (e pelo link do YouTube na descrição do Strava, se houver)
  (precisa de YOUTUBE_API_KEY; sem a chave, os cartões saem sem vídeo).
- Desenha o traçado em SVG, SEM o começo e o fim: os primeiros e os últimos 800 m são cortados, para não mostrar de onde
  o pedal sai (a casa de quem pedala).
- Grava o GPX de cada pedal (pedais/gpx) com a altitude corrigida pelo relevo, pela mesma conta do BNT Editor: o gráfico de
  altimetria e a subida das páginas saem dele e batem com os do vídeo (sem a correção, vale a subida que o Strava informa).
- Grava pedais/index.html, pedais/<data-título>/index.html, o bloco 'Último pedal' do index.html e o sitemap.xml
  (páginas estáticas; só a busca e os filtros da lista usam JavaScript).

Uso:  python ferramentas/gerar_pedais.py            (usa as variáveis de ambiente)
      python ferramentas/gerar_pedais.py --teste dados.json --saida pasta/index.html
"""
import argparse
import difflib
import html
import io
import json
import math
import os
import re
import shutil
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import time
from datetime import datetime, timedelta, timezone

import feed_rss                                      # o feed RSS (ferramentas/feed_rss.py)
from canal import AUTOR_DO_VIDEO                     # o canal como autor dos vídeos (ferramentas/canal.py)
import mapa_geral                                    # o mapa com todos os pedais (ferramentas/mapa_geral.py)

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
except ImportError:                                  # sem Pillow o robô desenha só o traçado, sem o mapa de fundo
    Image = None
    ImageEnhance = None
    ImageDraw = None
    ImageFont = None

CANAL_UPLOADS = "UU2uS9f0ACz0LZC7HwZWVBPQ"          # lista de envios do canal (UC... vira UU...)
PREFIXO = re.compile(r"^\s*brote\s+na\s+trilha\s*[-–—:]*\s*", re.I)
CORTE_METROS = 800                                   # tirado do começo e do fim do traçado
MAX_PONTOS = 260
CORRECOES = {"estradrões": "estradões"}              # erros de digitação nos nomes do Strava
MAPA_PREENCHE = 0.92                               # quanto da imagem o traçado ocupa (o resto é margem)
MAPA_L, MAPA_A = 800, 480                           # tamanho da imagem do mapa (5:3)
URL_TILE = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"   # o mapa de ruas, o mesmo padrão da Planejar pedal
AGENTE = "brotenatrilha.com.br (contato@brotenatrilha.com.br)"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


# ----------------------------------------------------------------------------- rede
def http_json(url, dados=None, cabecalhos=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados is not None else None
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos or {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


_token_strava = None                                 # preenchido ao buscar as atividades (usado para baixar o traçado detalhado)


def entrar_no_strava():
    """Troca o refresh token por um token de acesso (guardado em _token_strava). False sem as credenciais (STRAVA_*)."""
    cid, segredo, refresh = (os.environ.get(k, "") for k in ("STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET", "STRAVA_REFRESH_TOKEN"))
    if not (cid and segredo and refresh):
        return False
    tk = http_json("https://www.strava.com/oauth/token", {"client_id": cid, "client_secret": segredo,
                                                        "grant_type": "refresh_token", "refresh_token": refresh})
    if tk.get("refresh_token") and tk["refresh_token"] != refresh:
        # o Strava pode trocar o refresh token a cada renovação: o robô grava o novo (ver pedais.yml)
        with open(os.environ.get("NOVO_REFRESH_ARQUIVO", "novo_refresh.txt"), "w") as f:
            f.write(tk["refresh_token"])
    global _token_strava
    _token_strava = tk["access_token"]
    return True


def listar_atividades(depois=None):
    """As atividades do Strava, da mais nova para a mais antiga; com "depois" (época em segundos), só as que começaram depois."""
    cab = {"Authorization": "Bearer " + _token_strava}
    filtro = f"&after={int(depois)}" if depois else ""
    todas, pagina = [], 1
    while True:
        lote = http_json(f"https://www.strava.com/api/v3/athlete/activities?per_page=200&page={pagina}{filtro}", None, cab)
        if not lote:
            break
        todas += lote
        pagina += 1
    return todas


def atividade_por_numero(numero):
    return http_json(f"https://www.strava.com/api/v3/activities/{numero}", None, {"Authorization": "Bearer " + _token_strava})


# ----------------------------------------------------------------------------- o que já foi lido nas rodadas anteriores
# Cada rodada só lê no Strava as atividades novas (e as dos últimos dias, para pegar o que foi enviado ou editado depois). O
# resto vem de ferramentas/cache_pedais.json, que guarda por pedal só o que o site já mostra: os dados da atividade, o
# traçado SEM o começo e o fim (já cortado), as cidades e os bairros. NUNCA o traçado bruto nem coordenadas (o repositório é público).
VERSAO_CACHE = 1
MARGEM_DIAS = 7                                      # relê os últimos dias a cada rodada (envios atrasados, nomes editados)
CAMPOS_DA_ATIVIDADE = ("id", "name", "sport_type", "type", "start_date", "start_date_local", "distance", "moving_time",
                       "elapsed_time", "total_elevation_gain")
CAMPOS_DERIVADOS = ("_cortado", "_mapa", "_svg", "_sai", "_chega", "_passa", "_lugares")


def caminho_cache_pedais():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache_pedais.json")


def carregar_cache_pedais():
    try:
        dados = json.load(open(caminho_cache_pedais(), encoding="utf-8"))
        return dados if dados.get("versao") == VERSAO_CACHE and dados.get("pedais") else {}
    except (OSError, ValueError):
        return {}


def epoca(iso_utc):
    """Época em segundos de um horário "2026-10-12T09:00:00Z" do Strava (0 se não der para ler)."""
    try:
        return int(datetime.strptime(iso_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except (TypeError, ValueError):
        return 0


def registro_do_pedal(p):
    """O que guardar do pedal para a próxima rodada. 'pendente' = falta lugares ou clima: a atividade é lida de novo."""
    return {"a": {k: p[k] for k in CAMPOS_DA_ATIVIDADE if k in p},
            "d": {k: p.get(k) for k in CAMPOS_DERIVADOS},
            "lugares_incompletos": bool(p.get("_incompleto")),
            "pendente": bool(p.get("_incompleto") or not p.get("_clima"))}


def pedal_do_registro(registro):
    p = dict(registro["a"])
    p.update(registro["d"])
    p["_incompleto"] = registro.get("lugares_incompletos", False)
    return p


def guardar_cache_pedais(pedais, lidas, ultima_antes, sem_video=()):
    """Grava cache_pedais.json: um registro por pedal e a época da atividade mais nova já vista.
    Os pedais sem vídeo (fora do site) ficam no cache, marcados, para a atividade ser lida de novo até o vídeo sair."""
    ultima = max([ultima_antes] + [epoca(a.get("start_date")) for a in lidas])
    registros = {str(p["id"]): registro_do_pedal(p) for p in pedais}
    for p in sem_video:
        registros[str(p["id"])] = dict(registro_do_pedal(p), sem_video=True, pendente=True)
    dados = {"versao": VERSAO_CACHE, "ultima": ultima, "pedais": registros}
    with open(caminho_cache_pedais(), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def videos_do_canal():
    chave = os.environ.get("YOUTUBE_API_KEY", "")
    if not chave:
        return []
    itens, token = [], ""
    while True:
        url = ("https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=50&playlistId=" + CANAL_UPLOADS
               + "&key=" + chave + (("&pageToken=" + token) if token else ""))
        r = http_json(url)
        itens += r.get("items", [])
        token = r.get("nextPageToken", "")
        if not token:
            break
    videos = []
    for i in range(0, len(itens), 50):
        ids = ",".join(x["snippet"]["resourceId"]["videoId"] for x in itens[i:i + 50])
        r = http_json("https://www.googleapis.com/youtube/v3/videos?part=snippet&id=" + ids + "&key=" + chave)
        for v in r.get("items", []):
            s = v["snippet"]
            miniaturas = s.get("thumbnails", {})
            capa = next((miniaturas[k]["url"] for k in ("maxres", "standard", "high", "medium", "default") if k in miniaturas), "")
            videos.append({"id": v["id"], "titulo": s["title"], "descricao": s.get("description", ""),
                           "data": s["publishedAt"][:10], "publicado": s["publishedAt"], "capa": capa})
    return videos


# ----------------------------------------------------------------------------- texto
def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def normalizar(t):
    t = PREFIXO.sub("", t)
    t = sem_acento(t.lower())
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def titulo_do_pedal(nome):
    t = PREFIXO.sub("", nome).strip()
    for errado, certo in CORRECOES.items():
        t = t.replace(errado, certo)
    return t[:1].upper() + t[1:] if t else nome


def titulo_exibido(p):
    """O título do pedal na lista, na página e no endereço: o do vídeo do canal, quando há um ligado; sem vídeo, o nome da atividade do Strava."""
    video = p.get("_video")
    if video and video.get("titulo", "").strip():
        return video["titulo"].strip()
    return titulo_do_pedal(p["name"])


def atividade_do_link(url, cache):
    """Número da atividade do Strava a partir de um link da descrição (strava.com/activities/N ou strava.app.link/xxxx)."""
    m = re.search(r"strava\.com/activities/(\d+)", url)
    if m:
        return m.group(1)
    if url in cache:
        return cache[url]
    achado = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            corpo = r.read(400000).decode("utf-8", "ignore")
        m = re.search(r"strava\.com/activities/(\d+)", corpo)
        achado = m.group(1) if m else None
    except Exception:
        pass
    cache[url] = achado
    time.sleep(0.2)
    return achado


def atividades_dos_videos(videos):
    """{número da atividade: vídeo} pelos links do Strava que o próprio canal põe na descrição de cada vídeo."""
    cache, mapa = {}, {}
    for v in videos:
        for url in re.findall(r"https?://(?:strava\.app\.link|(?:www\.)?strava\.com/activities)/[^\s)\"'<>]+", v["descricao"]):
            ativ = atividade_do_link(url.rstrip(".,;"), cache)
            if ativ and ativ not in mapa:
                mapa[ativ] = v
    return mapa


def nota_do_par(pedal, video):
    """0 a 1: quanto o vídeo parece ser deste pedal (título, descrição do Strava e data de publicação)."""
    dia = datetime.strptime(pedal["start_date_local"][:10], "%Y-%m-%d")
    pub = datetime.strptime(video["data"], "%Y-%m-%d")
    if not (dia - timedelta(days=1) <= pub <= dia + timedelta(days=150)):
        return 0.0
    alvo, outro = normalizar(pedal["name"]), normalizar(video["titulo"])
    a, b = set(alvo.split()), set(outro.split())
    if not a or not b:
        return 0.0
    n = 0.6 * difflib.SequenceMatcher(None, alvo, outro).ratio() + 0.4 * (len(a & b) / len(a | b))
    if a <= b:                                   # todas as palavras do nome do pedal estão no título do vídeo
        n = max(n, 0.9)
    elif len(a & b) / len(a) >= 0.8:
        n = max(n, 0.7)
    desc = normalizar(pedal.get("description") or "")
    if len(desc) >= 8 and desc in normalizar(video["titulo"] + " " + video["descricao"]):
        n += 0.4                                 # ex.: "São Gabriel x Águia Branca" escrito nos dois
    return n


def casar_videos(pedais, videos, ajustes):
    """Um vídeo para cada pedal (e um pedal para cada vídeo): as melhores notas primeiro; ajustes manuais valem mais."""
    por_id = {v["id"]: v for v in videos}
    for p in pedais:
        p["_video"] = None
    usados = set()
    por_link = atividades_dos_videos(videos)      # 0) o link do Strava na descrição do vídeo: casamento exato
    for p in pedais:
        v = por_link.get(str(p["id"]))
        if v and v["id"] not in usados:
            p["_video"] = v
            usados.add(v["id"])
    for p in pedais:                              # 1) o link do YouTube na descrição do Strava e os ajustes manuais
        if p["_video"] is not None:
            continue
        m = re.search(r"(?:youtu\.be/|v=)([A-Za-z0-9_-]{11})", p.get("description") or "")
        escolha = ajustes.get(str(p["id"]), m.group(1) if m else "")
        if escolha == "-":                        # "-" no arquivo de ajustes: este pedal não tem vídeo
            p["_video"] = False
        elif escolha in por_id:
            p["_video"] = por_id[escolha]
            usados.add(escolha)
    pares = sorted(((nota_do_par(p, v), i, v["id"]) for i, p in enumerate(pedais) if p["_video"] is None for v in videos
                    if v["id"] not in usados), reverse=True)
    for nota, i, vid in pares:                    # 2) o resto, pela melhor nota
        if nota < 0.55:
            break
        if pedais[i]["_video"] is None and vid not in usados:
            pedais[i]["_video"] = por_id[vid]
            usados.add(vid)
    for p in pedais:
        p["_video"] = p["_video"] or None


def data_longa(iso):
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def duracao(seg):
    h, m = divmod(int(seg) // 60, 60)
    return f"{h}h{m:02d}" if h else f"{m} min"


def num(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ----------------------------------------------------------------------------- mapa
def decodificar(poli):
    pontos, i, lat, lon = [], 0, 0, 0
    while i < len(poli):
        for eixo in (0, 1):
            deslocamento, resultado = 0, 0
            while True:
                b = ord(poli[i]) - 63
                i += 1
                resultado |= (b & 0x1F) << deslocamento
                deslocamento += 5
                if b < 0x20:
                    break
            delta = ~(resultado >> 1) if resultado & 1 else resultado >> 1
            if eixo == 0:
                lat += delta
            else:
                lon += delta
        pontos.append((lat / 1e5, lon / 1e5))
    return pontos


def metros(a, b):
    k = 111320.0
    dy = (b[0] - a[0]) * k
    dx = (b[1] - a[1]) * k * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


RAIO_CASA_M = 500                                    # "perto de casa": saída ou chegada a até 500 m do ponto de CASA_COORD


def coordenada_de_casa():
    """(lat, lon) lida do segredo CASA_COORD ("lat,lon"). A coordenada NÃO fica no repositório (que é público)."""
    try:
        lat, lon = (float(x) for x in os.environ.get("CASA_COORD", "").split(","))
        return lat, lon
    except ValueError:
        return None


def perto_de_casa(pontos):
    """True se o pedal sai ou chega perto de casa. Sem CASA_COORD, vale True: na dúvida, corta (mais seguro)."""
    casa = coordenada_de_casa()
    if casa is None or not pontos:
        return True
    return metros(casa, pontos[0]) <= RAIO_CASA_M or metros(casa, pontos[-1]) <= RAIO_CASA_M


def cortar_pontas(pontos, corte=None):
    """Tira o começo e o fim do traçado (CORTE_METROS), mas só nos pedais que saem de perto de casa."""
    if corte is None:
        corte = CORTE_METROS if perto_de_casa(pontos) else 0
    if len(pontos) < 4:
        return []
    acum = [0.0]
    for p, q in zip(pontos, pontos[1:]):
        acum.append(acum[-1] + metros(p, q))
    total = acum[-1]
    if total < 4 * corte:
        return []
    return [p for p, d in zip(pontos, acum) if corte <= d <= total - corte]


def svg_do_tracado(poli, w=400, h=240, margem=14):
    pontos = cortar_pontas(decodificar(poli)) if poli else []
    if len(pontos) < 5:
        return None
    if len(pontos) > MAX_PONTOS:
        passo = len(pontos) / MAX_PONTOS
        pontos = [pontos[int(i * passo)] for i in range(MAX_PONTOS)] + [pontos[-1]]
    lat0 = sum(p[0] for p in pontos) / len(pontos)
    c = math.cos(math.radians(lat0))
    xs = [p[1] * c for p in pontos]
    ys = [-p[0] for p in pontos]
    dx, dy = max(xs) - min(xs) or 1e-9, max(ys) - min(ys) or 1e-9
    esc = min((w - 2 * margem) / dx, (h - 2 * margem) / dy)
    ox = (w - dx * esc) / 2 - min(xs) * esc
    oy = (h - dy * esc) / 2 - min(ys) * esc
    d = "M" + " L".join(f"{x * esc + ox:.1f} {y * esc + oy:.1f}" for x, y in zip(xs, ys))
    return (f'<svg class="mapa" viewBox="0 0 {w} {h}" role="img" aria-label="Traçado do percurso, sem o começo e o fim">'
            f'<path d="{d}"/></svg>')


# ----------------------------------------------------------------------------- mapa de relevo (como o resumo do BNT Editor)
def pixel_global(lat, lon, z):
    n = 256 * 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


_tiles = {}


def baixar_tile(z, x, y, pasta_cache):
    chave = (z, x, y)
    if chave in _tiles:
        return _tiles[chave]
    arq = os.path.join(pasta_cache, f"{z}_{x}_{y}.png")
    if os.path.exists(arq):
        img = Image.open(arq).convert("RGB")
    else:
        for tentativa in range(3):
            try:
                req = urllib.request.Request(URL_TILE.format(z=z, x=x, y=y), headers={"User-Agent": AGENTE})
                with urllib.request.urlopen(req, timeout=30) as r:
                    dados = r.read()
                os.makedirs(pasta_cache, exist_ok=True)
                with open(arq, "wb") as f:
                    f.write(dados)
                img = Image.open(arq).convert("RGB")
                time.sleep(0.3)                      # sem pressa: o servidor de mapas é comunitário
                break
            except urllib.error.HTTPError as erro:
                if erro.code == 404:                 # o servidor não tem esse quadro: fica o fundo liso no lugar dele
                    img = Image.new("RGB", (256, 256), (242, 239, 233))
                    break
                time.sleep(1.5 * (tentativa + 1))
            except Exception:
                time.sleep(1.5 * (tentativa + 1))
        else:
            raise RuntimeError(f"tile {z}/{x}/{y} indisponível")
    _tiles[chave] = img
    return img


def gerar_mapa(pedal_id, pontos, pasta_mapas, pasta_cache):
    """Monta o mapa de fundo (WebP) deste pedal, se ainda não existir, e devolve o SVG do traçado por cima dele."""
    lats = [p[0] for p in pontos]
    lons = [p[1] for p in pontos]
    # zoom fracionário em que o traçado ocupa MAPA_PREENCHE da imagem; os quadros vêm no zoom inteiro logo acima e são reduzidos
    x0, y1 = pixel_global(min(lats), min(lons), 14)
    x1, y0 = pixel_global(max(lats), max(lons), 14)
    largura, altura = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    zf = 14 + math.log2(min(MAPA_L * MAPA_PREENCHE / largura, MAPA_A * MAPA_PREENCHE / altura))
    zf = max(8.0, min(16.0, zf))
    z = min(17, math.ceil(zf))
    escala = 2 ** (zf - z)                           # 0,5 a 1: quanto o mapa do zoom z é reduzido na imagem final
    larg_z, alt_z = MAPA_L / escala, MAPA_A / escala  # tamanho da imagem final em pixels do zoom z
    x0, y1 = pixel_global(min(lats), min(lons), z)
    x1, y0 = pixel_global(max(lats), max(lons), z)
    ox = int((x0 + x1) / 2 - larg_z / 2)             # canto do recorte, em pixels globais do zoom z
    oy = int((y0 + y1) / 2 - alt_z / 2)
    arquivo = os.path.join(pasta_mapas, f"{pedal_id}.webp")
    if os.environ.get("REFAZER_MAPAS") == "1" or not os.path.exists(arquivo):      # REFAZER_MAPAS=1 troca os mapas de fundo que já existem
        tela = Image.new("RGB", (int(larg_z) + 1, int(alt_z) + 1), (207, 224, 196))
        for tx in range(ox // 256, (ox + int(larg_z)) // 256 + 1):
            for ty in range(oy // 256, (oy + int(alt_z)) // 256 + 1):
                if 0 <= tx < 2 ** z and 0 <= ty < 2 ** z:
                    tela.paste(baixar_tile(z, tx, ty, pasta_cache), (tx * 256 - ox, ty * 256 - oy))
        tela = tela.crop((0, 0, int(larg_z), int(alt_z))).resize((MAPA_L, MAPA_A), Image.LANCZOS)
        tela = ImageEnhance.Color(ImageEnhance.Brightness(tela).enhance(0.74)).enhance(0.85)      # o mesmo tom do mapa de ruas do Planejar pedal
        os.makedirs(pasta_mapas, exist_ok=True)
        tela.save(arquivo, "WEBP", quality=80, method=6)
    if len(pontos) > MAX_PONTOS:
        passo = len(pontos) / MAX_PONTOS
        pontos = [pontos[int(i * passo)] for i in range(MAX_PONTOS)] + [pontos[-1]]
    coords = []
    for lat, lon in pontos:
        x, y = pixel_global(lat, lon, z)
        coords.append(f"{(x - ox) * escala:.1f} {(y - oy) * escala:.1f}")
    d = "M" + " L".join(coords)
    return (f'<svg viewBox="0 0 {MAPA_L} {MAPA_A}" role="img" aria-label="Traçado do percurso sobre o mapa, sem o começo e o fim">'
            f'<path class="halo" d="{d}"/><path class="linha" d="{d}"/></svg>')


# ----------------------------------------------------------------------------- imagem de compartilhamento (WhatsApp, Instagram, redes)
COMPARTILHAR_L, COMPARTILHAR_A = 1200, 630
SITE_ENDERECO = "brotenatrilha.com.br"
VERSAO_IMAGEM = 2                                    # sobe quando o desenho da imagem muda: o robô refaz todas
CARTAO_L, CARTAO_A, CARTAO_ROTA_A = 660, 550, 400    # o cartão do mapa e a altura da parte de cima, onde a rota fica (embaixo vai a altimetria)


def fonte_da_imagem(tamanho, negrito=True):
    """A fonte DejaVu que vai junto no repositório (ferramentas/fontes): tem os acentos e é a mesma em qualquer máquina, então a imagem sai igual no robô e aqui."""
    arquivo = "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"
    return ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fontes", arquivo), tamanho)


def quebrar_em_linhas(desenho, texto, fonte, largura, max_linhas):
    """O texto em linhas que cabem na largura; None se passar de max_linhas."""
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = (atual + " " + palavra).strip()
        if desenho.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas if len(linhas) <= max_linhas else None


def pontos_do_gpx(caminho):
    """[(lat, lon, altitude)] do GPX do pedal (o traçado já sem o começo e o fim perto de casa)."""
    with open(caminho, encoding="utf-8") as f:
        texto = f.read()
    return [(float(a), float(b), float(c) if c else None)
            for a, b, c in re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)">\s*(?:<ele>([-\d.]+)</ele>)?', texto)]


def mapa_do_cartao(pontos, pasta_cache):
    """O mapa de ruas (escurecido) do tamanho do cartão, com a rota na parte de cima, e a rota em pixels do cartão."""
    lats, lons = [p[0] for p in pontos], [p[1] for p in pontos]
    x0, y1 = pixel_global(min(lats), min(lons), 14)
    x1, y0 = pixel_global(max(lats), max(lons), 14)
    zf = 14 + math.log2(min(CARTAO_L * 0.88 / max(x1 - x0, 1.0), CARTAO_ROTA_A * 0.88 / max(y1 - y0, 1.0)))
    zf = max(8.0, min(16.0, zf))
    z = min(17, math.ceil(zf))
    escala = 2 ** (zf - z)
    x0, y1 = pixel_global(min(lats), min(lons), z)
    x1, y0 = pixel_global(max(lats), max(lons), z)
    larg_z, alt_z = CARTAO_L / escala, CARTAO_A / escala
    ox = (x0 + x1) / 2 - larg_z / 2                      # a rota fica no centro da parte de cima do cartão
    oy = (y0 + y1) / 2 - (CARTAO_ROTA_A / 2) / escala
    tela = Image.new("RGB", (int(larg_z) + 2, int(alt_z) + 2), (207, 224, 196))
    for tx in range(int(ox) // 256, int(ox + larg_z) // 256 + 1):
        for ty in range(int(oy) // 256, int(oy + alt_z) // 256 + 1):
            if 0 <= tx < 2 ** z and 0 <= ty < 2 ** z:
                tela.paste(baixar_tile(z, tx, ty, pasta_cache), (int(tx * 256 - ox), int(ty * 256 - oy)))
    mapa = tela.crop((0, 0, int(larg_z), int(alt_z))).resize((CARTAO_L, CARTAO_A), Image.LANCZOS)
    mapa = Image.eval(mapa, lambda v: int(v * 0.74))     # o mesmo tom escurecido do mapa do Planejar pedal
    xy = []
    for lat, lon, _ in pontos:
        x, y = pixel_global(lat, lon, z)
        xy.append(((x - ox) * escala, (y - oy) * escala))
    return mapa, xy


def gerar_compartilhar(p, pasta_saida, pasta_gpx, pasta_cache, logo, assinaturas):
    """Grava pedais/compartilhar/<id>.jpg (1200x630): o mapa com o traçado e a altimetria dentro dele, o título, os números, o logo e o endereço.
    Só refaz quando o título ou os números mudaram (ou REFAZER_MAPAS=1). True se a imagem existe."""
    arq_gpx = os.path.join(pasta_gpx, f"{p['id']}.gpx")
    if not os.path.exists(arq_gpx):
        return False
    km, media = numeros(p)
    titulo = titulo_exibido(p)
    assinatura = f"{VERSAO_IMAGEM}|{titulo}|{km:.1f}|{subida_do_pedal(p)}|{p['moving_time']}"
    destino = os.path.join(pasta_saida, f"{p['id']}.jpg")
    if os.path.exists(destino) and assinaturas.get(str(p["id"])) == assinatura and os.environ.get("REFAZER_MAPAS") != "1":
        return True
    pontos = pontos_do_gpx(arq_gpx)
    if len(pontos) < 5:
        return False
    mapa, xy = mapa_do_cartao(pontos, pasta_cache)
    ss = 2                                               # desenha em dobro e reduz: linhas sem serrilhado
    camada = Image.new("RGBA", (CARTAO_L * ss, CARTAO_A * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    grande = [(x * ss, y * ss) for x, y in xy]
    d.line(grande, fill=(255, 255, 255, 255), width=8 * ss, joint="curve")
    d.line(grande, fill=(214, 0, 79, 255), width=int(4.5 * ss), joint="curve")
    camada = camada.resize((CARTAO_L, CARTAO_A), Image.LANCZOS)
    mapa = mapa.convert("RGBA")
    mapa.alpha_composite(camada)

    altitudes = [p3[2] for p3 in pontos if p3[2] is not None]          # a altimetria numa faixa escura dentro do mapa, embaixo
    faixa_x, faixa_a = 14, 122
    faixa_y = CARTAO_A - 14 - faixa_a
    painel = Image.new("RGBA", (CARTAO_L, CARTAO_A), (0, 0, 0, 0))
    dp = ImageDraw.Draw(painel)
    dp.rounded_rectangle((faixa_x, faixa_y, CARTAO_L - faixa_x, faixa_y + faixa_a), radius=16, fill=(10, 20, 14, 200))
    if len(altitudes) > 5:
        passo = max(1, len(altitudes) // 320)
        alt = altitudes[::passo]
        mn, mx = min(alt), max(alt)
        faixa = max(mx - mn, 20.0)
        gx, gw, gy, gh = faixa_x + 16, CARTAO_L - 2 * faixa_x - 32, faixa_y + 32, faixa_a - 54
        curva = [(gx + gw * i / max(len(alt) - 1, 1), gy + gh - gh * (v - mn) / faixa) for i, v in enumerate(alt)]
        dp.polygon(curva + [(gx + gw, gy + gh), (gx, gy + gh)], fill=(127, 176, 122, 153))
        dp.line(curva, fill=(207, 233, 200, 255), width=2)
        dp.text((gx, faixa_y + 10), f"Altimetria · máx. {round(mx)} m", font=fonte_da_imagem(14, False), fill=(255, 255, 255, 230))
        dp.text((gx, faixa_y + faixa_a - 26), "0 km", font=fonte_da_imagem(14, False), fill=(255, 255, 255, 230))
        rotulo = f"{num(km, 0)} km"
        dp.text((gx + gw - dp.textlength(rotulo, font=fonte_da_imagem(14, False)), faixa_y + faixa_a - 26), rotulo, font=fonte_da_imagem(14, False), fill=(255, 255, 255, 230))
    credito = "© OpenStreetMap contributors"
    dp.text((CARTAO_L - 14 - dp.textlength(credito, font=fonte_da_imagem(12, False)), 10), credito, font=fonte_da_imagem(12, False), fill=(255, 255, 255, 220))
    mapa.alpha_composite(painel)

    mascara = Image.new("L", (CARTAO_L * ss, CARTAO_A * ss), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, CARTAO_L * ss - 1, CARTAO_A * ss - 1), radius=24 * ss, fill=255)
    mascara = mascara.resize((CARTAO_L, CARTAO_A), Image.LANCZOS)

    tela = Image.new("RGB", (COMPARTILHAR_L, COMPARTILHAR_A), (15, 34, 24))
    degrade = ImageDraw.Draw(tela)
    for y in range(COMPARTILHAR_A):                      # o verde do site, mais escuro embaixo
        k = y / COMPARTILHAR_A
        degrade.line([(0, y), (COMPARTILHAR_L, y)], fill=(int(30 - 15 * k), int(74 - 40 * k), int(48 - 24 * k)))
    x_mapa = y_mapa = 40
    tela.paste(mapa.convert("RGB"), (x_mapa, y_mapa), mascara)
    pincel = ImageDraw.Draw(tela)
    pincel.rounded_rectangle((x_mapa, y_mapa, x_mapa + CARTAO_L, y_mapa + CARTAO_A), radius=24, outline=(255, 255, 255), width=2)

    x_texto = x_mapa + CARTAO_L + 40
    largura_texto = COMPARTILHAR_L - x_texto - 40
    linhas, tam = None, 44
    while linhas is None and tam >= 26:                  # o maior tamanho em que o título cabe em até 4 linhas
        linhas = quebrar_em_linhas(pincel, titulo, fonte_da_imagem(tam), largura_texto, 4)
        if linhas is None:
            tam -= 3
    if linhas is None:
        linhas = quebrar_em_linhas(pincel, titulo[:50] + "…", fonte_da_imagem(26), largura_texto, 4) or [titulo[:24]]
        tam = 26
    y = 62
    for linha in linhas:
        pincel.text((x_texto, y), linha, font=fonte_da_imagem(tam), fill=(255, 255, 255))
        y += int(tam * 1.22)
    y = max(y + 24, 340)
    pincel.text((x_texto, y), f"{num(km, 1)} km", font=fonte_da_imagem(50), fill=(232, 163, 61))
    pincel.text((x_texto, y + 62), f"{num(subida_do_pedal(p))} m de subida  ·  {duracao(p['moving_time'])}", font=fonte_da_imagem(24, False), fill=(224, 238, 228))
    texto_end = SITE_ENDERECO + "/planejar-pedal"
    tam_end = 26
    while tam_end > 16 and pincel.textlength(texto_end, font=fonte_da_imagem(tam_end)) > largura_texto:      # o endereço cabe na coluna
        tam_end -= 1
    fonte_end = fonte_da_imagem(tam_end)
    larg_end = pincel.textlength(texto_end, font=fonte_end)
    if logo is not None:                                 # o logo, pequeno e centralizado, acima do endereço
        marca = logo.resize((78, 78), Image.LANCZOS)
        tela.paste(marca, (int(x_texto + (larg_end - 78) / 2), COMPARTILHAR_A - 40 - tam_end - 12 - 78), marca)
    pincel.text((x_texto, COMPARTILHAR_A - 40 - tam_end), texto_end, font=fonte_end, fill=(255, 255, 255))
    os.makedirs(pasta_saida, exist_ok=True)
    tela.save(destino, "JPEG", quality=84, optimize=True, progressive=True)
    assinaturas[str(p["id"])] = assinatura
    return True


# ----------------------------------------------------------------------------- página
ESTATICAS = [("https://brotenatrilha.com.br/privacidade/", "2026-12-10"), ("https://brotenatrilha.com.br/analises/", "2026-11-16"),
            ("https://brotenatrilha.com.br/pedais/mapa/", "2026-11-16"), ("https://brotenatrilha.com.br/ferramentas/", "2026-11-16"),
            ("https://brotenatrilha.com.br/ferramentas/relacao-de-marchas/", "2026-11-16"),
            ("https://brotenatrilha.com.br/ferramentas/categoria-de-subida/", "2026-11-16"),
            ("https://brotenatrilha.com.br/ferramentas/calculadora-de-raios/", "2026-11-16"),
            ("https://brotenatrilha.com.br/ferramentas/pressao-dos-pneus/", "2026-11-17"),
            ("https://brotenatrilha.com.br/ferramentas/tamanho-do-quadro/", "2026-12-14"),
            ("https://brotenatrilha.com.br/ferramentas/o-que-levo-no-pedal/", "2026-12-14"),
            ("https://brotenatrilha.com.br/mapas/", "2026-12-08"), ("https://brotenatrilha.com.br/mapas/igpsport-v3/", "2026-12-10"), ("https://brotenatrilha.com.br/mapas/igpsport-v1/", "2026-12-10"),
            ("https://brotenatrilha.com.br/planejar-pedal/", "2026-11-17"),
            ("https://brotenatrilha.com.br/sobre/", "2026-11-17")]


# ----------------------------------------------------------------------------- cidades por onde o pedal passa
_municipios = None


def carregar_municipios():
    """Limites dos municípios do Espírito Santo (IBGE), em ferramentas/municipios_es.json."""
    global _municipios
    if _municipios is None:
        caminho = os.path.join(os.path.dirname(__file__), "municipios_es.json")
        bruto = json.load(open(caminho, encoding="utf-8")) if os.path.exists(caminho) else {}
        _municipios = []
        for nome, poligonos in bruto.items():
            lons = [pt[0] for pol in poligonos for anel in pol for pt in anel]
            lats = [pt[1] for pol in poligonos for anel in pol for pt in anel]
            _municipios.append((nome, (min(lons), min(lats), max(lons), max(lats)), poligonos))
    return _municipios


def dentro_do_anel(lon, lat, anel):
    dentro, j = False, len(anel) - 1
    for i in range(len(anel)):
        xi, yi = anel[i]
        xj, yj = anel[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def municipio_do_ponto(lat, lon):
    for nome, (x0, y0, x1, y1), poligonos in carregar_municipios():
        if not (x0 <= lon <= x1 and y0 <= lat <= y1):
            continue
        for pol in poligonos:
            if dentro_do_anel(lon, lat, pol[0]) and not any(dentro_do_anel(lon, lat, buraco) for buraco in pol[1:]):
                return nome
    return None


def cidades_do_percurso(pontos, minimo_m=500):
    """(cidade de saída, cidade de chegada, [cidades por onde passa, na ordem]) a partir do traçado completo; passar de
    raspão (menos de 500 m dentro do município) não conta."""
    if len(pontos) < 2 or not carregar_municipios():
        return None, None, []
    nomes = [municipio_do_ponto(la, lo) for la, lo in pontos]
    sai = next((n for n in nomes if n), None)
    chega = next((n for n in reversed(nomes) if n), None)
    dist, ordem = {}, []
    for (a, b), n in zip(zip(pontos, pontos[1:]), nomes):
        if not n:
            continue
        if n not in dist:
            dist[n] = 0.0
            ordem.append(n)
        dist[n] += metros(a, b)
    return sai, chega, [n for n in ordem if dist[n] >= minimo_m or n in (sai, chega)]


def slug_texto(t):
    return re.sub(r"[^a-z0-9]+", "-", sem_acento(t.lower())).strip("-")


MINIMO_PEDAIS_POR_CIDADE = 2                         # a cidade só ganha página (pedais/cidade/...) com 2 pedais ou mais
CIDADES_COM_PAGINA = set()                           # preenchido no main, antes de escrever as páginas


def definir_cidades_com_pagina(pedais):
    contagem = {}
    for p in pedais:
        for c in {c for c in list(p.get("_passa", [])) + [p.get("_sai"), p.get("_chega")] if c}:
            contagem[c] = contagem.get(c, 0) + 1
    CIDADES_COM_PAGINA.clear()
    CIDADES_COM_PAGINA.update(c for c, n in contagem.items() if n >= MINIMO_PEDAIS_POR_CIDADE)


def nome_da_cidade(c):
    """O nome da cidade, com o link para a página dela quando existe."""
    if c in CIDADES_COM_PAGINA:
        return f'<a href="/pedais/cidade/{slug_texto(c)}/">{html.escape(c)}</a>'
    return html.escape(c)


def linha_cidades(p, limite=4):
    sai, chega = p.get("_sai"), p.get("_chega")
    passa = [c for c in p.get("_passa", []) if c not in (sai, chega)]
    partes = []
    if sai:
        partes.append(f"Sai de <b>{nome_da_cidade(sai)}</b>")
    if chega and chega != sai:
        partes.append(f"chega em <b>{nome_da_cidade(chega)}</b>")
    if passa:
        mostra = passa[:limite]
        resto = len(passa) - len(mostra)
        partes.append("passa por " + ", ".join(nome_da_cidade(c) for c in mostra) + (f" e mais {resto}" if resto > 0 else ""))
    return f'<p class="cidades">{" · ".join(partes)}</p>' if partes else ""


# ----------------------------------------------------------------------------- altitude corrigida pelo relevo (a conta do BNT Editor)
# O barômetro do aparelho erra a altitude da largada e deriva com a pressão do ar ao longo do dia (dezenas de metros num pedal longo).
# A conta compara a altitude gravada com a do relevo em até 300 pontos do pedal e tira só esse erro lento (uma curva suave no tempo):
# as subidas e descidas ficam. É a mesma do BNT Editor (AltitudePeloRelevo.cs), para o site mostrar a altitude e a subida do vídeo.
URL_RELEVO = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"   # metros = R·256 + G + B/256 − 32768
ZOOM_RELEVO = 13                                     # uns 19 m por pixel aqui
AMOSTRAS_RELEVO = 300                                # pontos do pedal comparados com o relevo
MINIMO_DE_AMOSTRAS = 30                              # com menos que isso a correção não é confiável
INCLINACAO_DO_PLANO = 5                              # terreno até 5% conta como plano (na encosta o pixel mistura a estrada com o morro)...
MINIMO_DE_PLANOS = 40                                # ...e, havendo 40 pontos planos, só eles entram na conta
MAIOR_ERRO_M = 200                                   # correção maior que isso é erro de leitura: melhor não corrigir
LIMIAR_SUBIDA_M = 0.5                                # a subida só conta quando a altitude passa disto (como no BNT Editor)

_relevo = {}


def quadrado_do_relevo(x, y, pasta_cache):
    """O quadrado do relevo (imagem de 256x256), guardado em disco. Levanta erro se não der para baixar."""
    chave = (x, y)
    if chave not in _relevo:
        arq = os.path.join(pasta_cache, f"relevo_{ZOOM_RELEVO}_{x}_{y}.png")
        if not os.path.exists(arq):
            req = urllib.request.Request(URL_RELEVO.format(z=ZOOM_RELEVO, x=x, y=y), headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=30) as r:
                dados = r.read()
            os.makedirs(pasta_cache, exist_ok=True)
            with open(arq, "wb") as f:
                f.write(dados)
        _relevo[chave] = Image.open(arq).convert("RGB")
    return _relevo[chave]


def relevo_no_ponto(lat, lon, pasta_cache):
    """(altitude do relevo em metros, inclinação do terreno em %) no ponto."""
    x, y = pixel_global(lat, lon, ZOOM_RELEVO)
    quadrado = quadrado_do_relevo(int(x // 256), int(y // 256), pasta_cache)
    px, py = int(x % 256), int(y % 256)

    def em(i, j):                                    # na borda do quadrado, o próprio pixel faz de vizinho
        r, g, b = quadrado.getpixel((min(max(i, 0), 255), min(max(j, 0), 255)))
        return r * 256 + g + b / 256 - 32768

    metros_por_pixel = 40075016.686 * math.cos(math.radians(lat)) / (256 * 2 ** ZOOM_RELEVO)
    gx = (em(px + 1, py) - em(px - 1, py)) / (2 * metros_por_pixel)
    gy = (em(px, py + 1) - em(px, py - 1)) / (2 * metros_por_pixel)
    return em(px, py), math.hypot(gx, gy) * 100


def curva(pontos, grau):
    """Mínimos quadrados de grau 0, 1 ou 2: os coeficientes [a, b, c] de a + b·h + c·h² que melhor passam pelos (h, diferença)."""
    n = grau + 1
    m = [[0.0] * (n + 1) for _ in range(n)]          # as equações normais
    for h, d in pontos:
        for i in range(n):
            for j in range(n):
                m[i][j] += h ** (i + j)
            m[i][n] += h ** i * d
    for col in range(n):                             # eliminação de Gauss com troca de linhas
        pivo = max(range(col, n), key=lambda linha: abs(m[linha][col]))
        m[col], m[pivo] = m[pivo], m[col]
        for linha in range(n):
            if linha != col and m[col][col] != 0:
                fator = m[linha][col] / m[col][col]
                m[linha] = [a - fator * b for a, b in zip(m[linha], m[col])]
    return [m[i][n] / m[i][i] if i < n and m[i][i] != 0 else 0.0 for i in range(3)]


def erro_em(coef, horas):
    """O erro da altitude gravada, pela curva, tantas horas depois da largada."""
    return coef[0] + coef[1] * horas + coef[2] * horas * horas


def pontos_como_no_app(pontos, altitudes, segundos):
    """Os pontos do pedal como o BNT Editor os vê: numa parada (mais de 5 s sem ponto, a menos de 100 m) ele repete o ponto 1 s depois,
    a cada 10 s e 1 s antes do seguinte. Sem isso os pontos comparados com o relevo seriam outros e a correção sairia uns metros diferente da do vídeo."""
    todos = []
    for i, ponto in enumerate(zip(pontos, altitudes, segundos)):
        todos.append(ponto)
        if i + 1 < len(pontos):
            buraco = segundos[i + 1] - segundos[i]
            if buraco > 5 and metros(pontos[i], pontos[i + 1]) <= 100:
                instantes = [segundos[i] + 1] + [segundos[i] + s for s in range(10, math.ceil(buraco - 1), 10)] + [segundos[i + 1] - 1]
                todos += [(pontos[i], altitudes[i], s) for s in instantes]
    return todos


def erro_da_altitude(pontos, altitudes, segundos, pasta_cache):
    """A curva do erro da altitude gravada: [a, b, c] de a + b·h + c·h² (h em horas desde a largada); None se não dá para corrigir."""
    todos = pontos_como_no_app(pontos, altitudes, segundos)
    if len(todos) < MINIMO_DE_AMOSTRAS:
        return None
    passo = max(1, len(todos) // AMOSTRAS_RELEVO)        # pontos espalhados pelo pedal inteiro
    comparacoes = []                                     # (horas, altitude gravada − relevo, inclinação do terreno)
    for (lat, lon), altitude, s in todos[::passo]:
        relevo, inclinacao = relevo_no_ponto(lat, lon, pasta_cache)
        comparacoes.append((s / 3600, altitude - relevo, inclinacao))
    planos = [c for c in comparacoes if c[2] <= INCLINACAO_DO_PLANO]
    usadas = [(h, d) for h, d, _ in (planos if len(planos) >= MINIMO_DE_PLANOS else comparacoes)]
    if len(usadas) < MINIMO_DE_AMOSTRAS:
        return None
    duracao = max(h for h, _ in usadas) - min(h for h, _ in usadas)
    grau = 2 if duracao >= 2 else 1 if duracao >= 1 else 0   # pedal curto: só o erro da largada; médio: a reta; longo: a curva
    coef = curva(usadas, grau)
    # Uma segunda passada sem os pontos muito fora da curva (ponte, viaduto, túnel, um pixel errado do relevo)
    restos = [d - erro_em(coef, h) for h, d in usadas]
    desvio = math.sqrt(sum(r * r for r in restos) / len(restos))
    dentro = [c for c, r in zip(usadas, restos) if abs(r) <= max(2.5 * desvio, 10)]
    if len(dentro) >= MINIMO_DE_AMOSTRAS:
        coef = curva(dentro, grau)
    fim = max(c[0] for c in comparacoes)
    if any(abs(erro_em(coef, fim * i / 10)) > MAIOR_ERRO_M for i in range(11)):
        return None
    return coef


def subida_acumulada(altitudes):
    """A subida somada com folga: só conta quando a altitude passa da referência em mais de LIMIAR_SUBIDA_M."""
    subida, referencia = 0.0, altitudes[0]
    for a in altitudes:
        if a > referencia + LIMIAR_SUBIDA_M:
            subida += a - referencia
            referencia = a
        elif a < referencia - LIMIAR_SUBIDA_M:
            referencia = a
    return subida


def subida_do_pedal(p):
    """A subida mostrada no site: a do pedal com a altitude corrigida pelo relevo (anotada no GPX); sem ela, a do Strava."""
    subida = p.get("_subida")
    return subida if subida is not None else p["total_elevation_gain"]


# ----------------------------------------------------------------------------- GPX para baixar (sem o começo e o fim)
PASSO_GPX_M = 15                                     # um ponto a cada 15 m: arquivo leve e traçado fiel
ANOTACAO_SUBIDA = "Subida do pedal inteiro: "        # no <desc> do GPX: é ela que diz que a altitude já foi conferida com o relevo
_strava_limitou = False                              # depois de um 429 (limite de consultas) o robô para de pedir; amanhã continua


def caminho_gpx(pasta_gpx, pedal_id):
    return os.path.join(pasta_gpx, f"{pedal_id}.gpx")


def subida_do_gpx(caminho):
    """A subida do pedal inteiro anotada no GPX; None num GPX de antes da correção pelo relevo."""
    with open(caminho, encoding="utf-8") as f:
        achada = re.search(ANOTACAO_SUBIDA + r"(\d+) m", f.read(2000))
    return int(achada.group(1)) if achada else None


def montar_gpx(titulo, pontos, altitudes, cortado, notas=""):
    """GPX só com o miolo do percurso (sem horários, para não dizer a que horas alguém saiu/chegou)."""
    trk = []
    for (lat, lon), alt in zip(pontos, altitudes):
        ele = f"<ele>{alt:.1f}</ele>" if alt is not None else ""
        trk.append(f'      <trkpt lat="{lat:.5f}" lon="{lon:.5f}">{ele}</trkpt>')
    nome = html.escape(titulo)
    aviso = f"Percurso sem os primeiros e os últimos {CORTE_METROS} m. " if cortado else ""
    cabecalho = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="Brote na Trilha (brotenatrilha.com.br)" xmlns="http://www.topografix.com/GPX/1/1">',
        f'  <metadata><name>{nome}</name><desc>{aviso}{notas}brotenatrilha.com.br</desc></metadata>',
        '  <trk>',
        f'    <name>{nome}</name>',
        '    <trkseg>',
    ]
    return "\n".join(cabecalho + trk + ['    </trkseg>', '  </trk>', '</gpx>', ''])


def gerar_gpx(p, pasta_gpx, pasta_cache):
    """Baixa o traçado detalhado do Strava, corrige a altitude pelo relevo, corta o começo e o fim, afina os pontos e grava
    pedais/gpx/ID.gpx. Põe em p["_subida"] a subida do pedal inteiro com a altitude corrigida (None se o GPX não a traz).
    Devolve True se o arquivo existe (já estava lá ou foi criado agora). O GPX de antes da correção é refeito; se não der, fica o que havia."""
    global _strava_limitou
    destino = caminho_gpx(pasta_gpx, p["id"])
    existe = os.path.exists(destino)
    p["_subida"] = subida_do_gpx(destino) if existe else None
    if p["_subida"] is not None or not _token_strava or _strava_limitou:
        return existe
    try:
        fluxos = http_json(f"https://www.strava.com/api/v3/activities/{p['id']}/streams?keys=latlng,altitude,time&key_by_type=true",
                           None, {"Authorization": "Bearer " + _token_strava})
    except urllib.error.HTTPError as erro:
        if erro.code == 429:
            _strava_limitou = True
        print("  sem GPX:", p["name"], "- HTTP", erro.code)
        return existe
    except Exception as erro:
        print("  sem GPX:", p["name"], "-", erro)
        return existe
    if isinstance(fluxos, list):                       # key_by_type=false devolve lista; garante o formato de dicionário
        fluxos = {f["type"]: f for f in fluxos}
    brutos = [tuple(x) for x in (fluxos.get("latlng") or {}).get("data", [])]
    alts = (fluxos.get("altitude") or {}).get("data", [])
    segundos = (fluxos.get("time") or {}).get("data", [])   # desde a largada: só para a correção, não vai para o arquivo
    if len(brutos) < 4:
        return existe
    notas = ""
    if len(alts) != len(brutos):
        alts = [None] * len(brutos)
    else:
        try:
            coef = erro_da_altitude(brutos, alts, segundos, pasta_cache) if len(segundos) == len(brutos) else None
            if coef:
                alts = [a - erro_em(coef, s / 3600) for a, s in zip(alts, segundos)]
                notas = "Altitude corrigida pelo relevo. "
            p["_subida"] = round(subida_acumulada(alts))
            notas += f"{ANOTACAO_SUBIDA}{p['_subida']} m. "
        except Exception as erro:                      # sem o relevo agora: o GPX fica sem a anotação e é refeito na próxima rodada
            print("  sem o relevo:", p["name"], "-", erro)
            if existe:
                return True
    acum = [0.0]
    for a, b in zip(brutos, brutos[1:]):
        acum.append(acum[-1] + metros(a, b))
    total = acum[-1]
    cortado = perto_de_casa(brutos)
    corte = CORTE_METROS if cortado else 0
    if total < 4 * corte:
        return existe
    pontos, altitudes, ultimo = [], [], None
    for ponto, alt, d in zip(brutos, alts, acum):
        if d < corte or d > total - corte:
            continue
        if ultimo is None or metros(ultimo, ponto) >= PASSO_GPX_M:
            pontos.append(ponto)
            altitudes.append(alt)
            ultimo = ponto
    if len(pontos) < 5:
        return existe
    os.makedirs(pasta_gpx, exist_ok=True)
    with open(destino, "w", encoding="utf-8", newline="\n") as f:
        f.write(montar_gpx(titulo_do_pedal(p["name"]), pontos, altitudes, cortado, notas))
    time.sleep(0.5)
    return True


# ----------------------------------------------------------------------------- perfil de altimetria (abaixo do mapa)
PERFIL_L, PERFIL_A = 800, 220                        # tamanho do gráfico (o SVG se ajusta à largura da página)
PERFIL_MARGEM = {"esq": 46, "dir": 14, "topo": 14, "base": 28}
PERFIL_MAX_PONTOS = 300                              # basta para o gráfico; mais pontos só engordam a página
PERFIL_SUAVIZAR = 3                                  # média móvel de ±3 pontos (~45 m): tira o serrilhado da altitude do GPS


def ler_perfil_do_gpx(caminho):
    """[(km, altitude)] do GPX do pedal (já sem o começo e o fim); [] se o arquivo não tem altitude."""
    pontos = re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)"><ele>([-\d.]+)</ele>', open(caminho, encoding="utf-8").read())
    perfil, acumulado, anterior = [], 0.0, None
    for lat, lon, ele in pontos:
        atual = (float(lat), float(lon))
        if anterior is not None:
            acumulado += metros(anterior, atual)
        perfil.append((acumulado / 1000, float(ele)))
        anterior = atual
    return perfil


def passo_bonito(intervalo, alvo):
    """Passo redondo (1, 2, 5, 10...) que dá perto de `alvo` marcas no intervalo."""
    bruto = intervalo / alvo
    base = 10 ** math.floor(math.log10(bruto))
    return min((m * base for m in (1, 2, 5, 10)), key=lambda x: abs(x - bruto))


def perfil_svg(caminho, subidas=None):
    """Gráfico de altimetria em SVG (distância x altitude), com as subidas (área na cor da categoria e o número); '' se não há altitude suficiente."""
    perfil = ler_perfil_do_gpx(caminho)
    if len(perfil) < 10 or perfil[-1][0] < 1:
        return ""
    alts = [a for _, a in perfil]
    n = len(alts)
    suave = [sum(alts[max(0, i - PERFIL_SUAVIZAR):i + PERFIL_SUAVIZAR + 1]) / len(alts[max(0, i - PERFIL_SUAVIZAR):i + PERFIL_SUAVIZAR + 1])
             for i in range(n)]
    passo = max(1, math.ceil(n / PERFIL_MAX_PONTOS))
    indices = list(range(0, n, passo))
    if indices[-1] != n - 1:
        indices.append(n - 1)
    kms = [perfil[i][0] for i in indices]
    valores = [suave[i] for i in indices]

    m = PERFIL_MARGEM
    largura, altura = PERFIL_L - m["esq"] - m["dir"], PERFIL_A - m["topo"] - m["base"]
    degrau_y = passo_bonito(max(max(valores) - min(valores), 20), 4)
    y_min = math.floor(min(valores) / degrau_y) * degrau_y
    y_max = max(math.ceil(max(valores) / degrau_y) * degrau_y, y_min + degrau_y)
    km_total = kms[-1]

    def x(km):
        return m["esq"] + km / km_total * largura

    def y(alt):
        return m["topo"] + (1 - (alt - y_min) / (y_max - y_min)) * altura

    linha = " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in zip(kms, valores))
    base_y = m["topo"] + altura
    area = f"{m['esq']:.1f},{base_y:.1f} {linha} {x(km_total):.1f},{base_y:.1f}"
    grade = []
    alt = y_min
    while alt <= y_max + 1e-6:
        grade.append(f'<line class="grade" x1="{m["esq"]}" x2="{PERFIL_L - m["dir"]}" y1="{y(alt):.1f}" y2="{y(alt):.1f}"/>'
                     f'<text class="eixo" x="{m["esq"] - 6}" y="{y(alt) + 4:.1f}" text-anchor="end">{num(alt)} m</text>')
        alt += degrau_y
    degrau_x = passo_bonito(km_total, 6)
    km = 0.0
    while km <= km_total + 1e-6:
        grade.append(f'<text class="eixo" x="{x(km):.1f}" y="{PERFIL_A - 8}" text-anchor="middle">{num(km)} km</text>')
        km += degrau_x
    areas_subidas, numeros_subidas = subidas_no_perfil(subidas or [], kms, valores, x, y, base_y, largura)
    # a área embaixo da linha, em trechos da cor da inclinação (média numa janela de uns 4 pontos, para o ruído do relevo não piscar)
    def inclinacao(i):
        a, b = max(0, i - 2), min(len(kms) - 1, i + 2)
        return 0 if kms[b] == kms[a] else (valores[b] - valores[a]) / ((kms[b] - kms[a]) * 1000) * 100
    pedacos, ini = [], 0
    cores = [cor_da_inclinacao(max(0, inclinacao(i))) for i in range(len(kms))]
    for i in range(1, len(kms) + 1):
        if i == len(kms) or cores[i] != cores[ini]:
            fim = min(i, len(kms) - 1)
            pontos = " ".join(f"{x(kms[j]):.1f},{y(valores[j]):.1f}" for j in range(ini, fim + 1))
            pedacos.append(f'<polygon class="inclinacao" fill="{cores[ini]}" points="{x(kms[ini]):.1f},{base_y:.1f} {pontos} {x(kms[fim]):.1f},{base_y:.1f}"/>')
            ini = i
    legenda = "".join(f'<span><i style="background:{cor}"></i>{rotulo}</span>' for _, cor, rotulo in FAIXAS_INCLINACAO)
    # O botão troca a cor do gráfico: pela inclinação (o padrão) ou pelas subidas (a área na cor da categoria); só há botão se há subida
    categorias = [c for _, c in CATEGORIAS_SUBIDA] + ["Sem categoria"]
    presentes = [c for c in categorias if any(s["categoria"] == c for s in subidas or [])]
    legenda_subidas = "".join(f'<span><i style="background:{CORES_CATEGORIA[c][0]}"></i>{c}</span>' for c in presentes)
    botao = ('<div class="vistas" role="group" aria-label="Cores do gráfico" hidden>'
             '<button type="button" data-vista="inclinacao" aria-pressed="true">Inclinação</button>'
             '<button type="button" data-vista="subidas" aria-pressed="false">Subidas</button></div>') if presentes else ""
    legendas = f'<div class="legenda-inclinacao v-incl">{legenda}</div>' + (f'<div class="legenda-inclinacao v-sub">{legenda_subidas}</div>' if presentes else "")
    # Os dados vão no próprio SVG: o script da página (modelo_pedal.tpl) os lê para mostrar a posição no mapa quando o mouse passa no gráfico
    dados = (f'data-km="{",".join(f"{k:.2f}" for k in kms)}" data-alt="{",".join(f"{v:.1f}" for v in valores)}" '
             f'data-x0="{m["esq"]}" data-largura="{largura}" data-y0="{m["topo"]}" data-altura="{altura}" data-ymin="{y_min}" data-ymax="{y_max}"')
    return (f'<figure class="perfil" data-vista="inclinacao">{botao}<div class="rolagem"><svg viewBox="0 0 {PERFIL_L} {PERFIL_A}" role="img" {dados} '
            f'aria-label="Perfil de altimetria do percurso: altitude de {num(min(valores))} a {num(max(valores))} m em {num(km_total, 1)} km">'
            + "".join(grade) + '<g class="v-incl">' + "".join(pedacos) + f'</g><g class="v-sub"><polygon class="area" points="{area}"/>{areas_subidas}</g>'
            f'<polyline class="altitude" points="{linha}"/>{numeros_subidas}'
            f'<line class="cursor" y1="{m["topo"]}" y2="{base_y:.1f}" hidden/><circle class="ponto-perfil" r="5" hidden/></svg></div>'
            f'<div class="dica" hidden></div>{legendas}'
            '<figcaption>Altimetria do trecho mostrado no mapa. Passe o mouse (ou toque) no gráfico ou no traçado do mapa para ligar os dois.</figcaption></figure>')


# ----------------------------------------------------------------------------- subidas (a regra do Garmin ClimbPro e do Strava)
# Pontuação = comprimento (m) × inclinação média (%). Subida: 500 m ou mais, média de 3% ou mais e pontuação de 3.500 ou mais (as "médias e grandes"
# do ClimbPro). Categorias: Cat 4 a partir de 8.000, Cat 3 de 16.000, Cat 2 de 32.000, Cat 1 de 64.000 e HC de 80.000.
SUBIDA_PASSO_M = 20                                  # a altitude reamostrada a cada 20 m, suavizada em ±2 pontos
SUBIDA_TOLERANCIA_M = 10                             # uma descida de até 10 m no meio não corta a subida
SUBIDA_FUNDO_M = 3                                   # a subida começa no último ponto a até 3 m do fundo do trecho
CATEGORIAS_SUBIDA = [(80000, "HC"), (64000, "Cat 1"), (32000, "Cat 2"), (16000, "Cat 3"), (8000, "Cat 4")]
CORES_CATEGORIA = {"Sem categoria": ("#7fb07a", "#14301c"), "Cat 4": ("#1f8448", "#ffffff"), "Cat 3": ("#f2c14e", "#3a2a00"),
                   "Cat 2": ("#e8873a", "#2e1600"), "Cat 1": ("#c8452c", "#ffffff"), "HC": ("#6e1f2a", "#ffffff")}
FAIXAS_INCLINACAO = [(3, "#cfe3c3", "até 3%"), (6, "#f2c14e", "3 a 6%"), (9, "#e8873a", "6 a 9%"), (12, "#c8452c", "9 a 12%"), (999, "#6e1f2a", "mais de 12%")]


def cor_da_inclinacao(p):
    return next(cor for ate, cor, _ in FAIXAS_INCLINACAO if p < ate)


def subidas_do_perfil(perfil):
    """As subidas do perfil [(km, altitude)] do GPX, na ordem do percurso: início e fim (km), comprimento, ganho, média, máxima,
    altitudes, pontuação, categoria e a inclinação a cada 100 m."""
    if len(perfil) < 10:
        return []
    total = perfil[-1][0] * 1000
    alt, j = [], 0
    for k in range(int(total // SUBIDA_PASSO_M) + 1):
        x = k * SUBIDA_PASSO_M / 1000
        while j + 1 < len(perfil) - 1 and perfil[j + 1][0] < x:
            j += 1
        (k0, a0), (k1, a1) = perfil[j], perfil[j + 1]
        f = 0 if k1 == k0 else min(max((x - k0) / (k1 - k0), 0), 1)
        alt.append(a0 + (a1 - a0) * f)
    alt = [sum(alt[max(0, i - 2):i + 3]) / len(alt[max(0, i - 2):i + 3]) for i in range(len(alt))]
    subidas, i = [], 0
    while i < len(alt) - 1:
        ini = topo = k = i
        while k < len(alt) - 1:
            k += 1
            if alt[k] > alt[topo]:
                topo = k
            if alt[topo] - alt[k] > SUBIDA_TOLERANCIA_M:
                break
        # O começo da subida: entre os pontos de onde se chega ao topo com média de 3% ou mais, o último que está a até
        # SUBIDA_FUNDO_M da altitude mais baixa (onde a subida começa de fato). Sem isso, um trecho plano longo antes da subida
        # baixava a média e a subida inteira se perdia, como a Fonte Grande depois de 15 km de plano na Volta na Ilha.
        validos = [s for s in range(i, topo) if (topo - s) * SUBIDA_PASSO_M >= 500 and alt[topo] - alt[s] >= 0.03 * (topo - s) * SUBIDA_PASSO_M]
        fundo = min((alt[s] for s in validos), default=0)
        ini = max((s for s in validos if alt[s] <= fundo + SUBIDA_FUNDO_M), default=i)
        comp = (topo - ini) * SUBIDA_PASSO_M
        ganho = alt[topo] - alt[ini]
        media = ganho / comp * 100 if comp else 0
        pontos = comp * media
        if comp >= 500 and media >= 3 and pontos >= 3500:
            inclinacoes = []
            for a in range(ini, topo, 5):                # a cada 100 m
                b = min(a + 5, topo)
                inclinacoes.append(round((alt[b] - alt[a]) / ((b - a) * SUBIDA_PASSO_M) * 100, 1))
            categoria = next((nome for limite, nome in CATEGORIAS_SUBIDA if pontos >= limite), "Sem categoria")
            subidas.append({"inicio": ini * SUBIDA_PASSO_M / 1000, "fim": topo * SUBIDA_PASSO_M / 1000, "comprimento": comp, "ganho": ganho,
                            "media": media, "maxima": max(inclinacoes), "base": alt[ini], "topo": alt[topo], "pontos": pontos,
                            "categoria": categoria, "inclinacoes": inclinacoes, "alts": [alt[q] for q in range(ini, topo + 1, 5)] + [alt[topo]]})
            i = topo
        else:
            i = max(k, i + 1)
    for n, s in enumerate(subidas, 1):
        s["numero"] = n
    return subidas


# A ordem das categorias, para o filtro da lista de pedais (0 = sem subida com categoria)
NIVEL_DA_CATEGORIA = {"Sem categoria": 0, "Cat 4": 1, "Cat 3": 2, "Cat 2": 3, "Cat 1": 4, "HC": 5}


def nivel_da_subida(p):
    """A categoria da subida mais dura do pedal, como número (0 a 5), para o filtro da lista."""
    return max((NIVEL_DA_CATEGORIA[s["categoria"]] for s in p.get("_subidas") or []), default=0)


def subidas_no_perfil(subidas, kms, valores, x, y, base_y, largura):
    """O que o gráfico de altimetria ganha com as subidas: a área de cada uma na cor da categoria (por baixo da linha) e o número dela logo
    acima da curva, no começo da subida (dois números perto demais: o segundo sobe um degrau)."""
    areas, numeros = [], []
    anterior, degrau = -1e9, 0
    for s in subidas:
        cor, texto = CORES_CATEGORIA[s["categoria"]]
        dentro = [(k, v) for k, v in zip(kms, valores) if s["inicio"] <= k <= s["fim"]]
        if len(dentro) < 2:
            continue
        pts = " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in dentro)
        areas.append(f'<polygon class="subida" points="{x(dentro[0][0]):.1f},{base_y:.1f} {pts} {x(dentro[-1][0]):.1f},{base_y:.1f}" fill="{cor}"/>')
        cx = x(dentro[0][0])
        degrau = degrau + 1 if cx - anterior < 0.06 * largura else 0
        anterior = cx
        cy = max(12, y(dentro[0][1]) - 14 - degrau * 22)
        numeros.append(f'<g class="numero-subida"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="11" fill="{cor}"/>'
                       f'<text x="{cx:.1f}" y="{cy + 4.5:.1f}" text-anchor="middle" fill="{texto}">{s["numero"]}</text></g>')
    return "".join(areas), "".join(numeros)


def bloco_subidas(subidas):
    """A seção "Subidas" da página do pedal: um cartão por subida, com a categoria, o perfil (colunas pela inclinação a cada 100 m e a linha da
    altitude) e os números. '' se o pedal não tem subida."""
    if not subidas:
        return ""
    cats = sum(1 for s in subidas if s["categoria"] != "Sem categoria")
    resumo = f'{len(subidas)} subida{"s" if len(subidas) > 1 else ""}' + (f' · {cats} com categoria' if cats else "")
    cartoes = []
    for s in subidas:
        cor, texto = CORES_CATEGORIA[s["categoria"]]
        smin, smax = s["base"], max(s["alts"])
        faixa = max(1, smax - smin)
        n = len(s["inclinacoes"])

        def altura(a):
            return max(4, (a - smin) / faixa * 100)

        colunas = "".join(f'<span style="height:{altura(s["alts"][i + 1]):.1f}%;background:{cor_da_inclinacao(p)}"></span>'
                          for i, p in enumerate(s["inclinacoes"]))
        linha = " ".join([f"0,{100 - altura(s['alts'][0]):.1f}"] + [f"{(i + 0.5) / n * 100:.2f},{100 - altura(s['alts'][i + 1]):.1f}" for i in range(n)]
                         + [f"100,{100 - altura(s['alts'][n]):.1f}"])
        cartoes.append(
            f'<article class="subida"><div class="topo-subida"><span class="bola" style="background:{cor};color:{texto}">{s["numero"]}</span>'
            f'<div><h3>Subida {s["numero"]}</h3><p>do km {num(s["inicio"], 1)} ao km {num(s["fim"], 1)}</p></div>'
            f'<span class="categoria" style="background:{cor};color:{texto}">{s["categoria"]}</span></div>'
            f'<div class="grafico-subida" role="img" aria-label="Perfil da subida {s["numero"]}: de {num(s["base"])} a {num(s["topo"])} m em {num(s["comprimento"] / 1000, 1)} km">'
            f'<div class="colunas">{colunas}</div><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{linha}"/></svg></div>'
            f'<div class="numeros-subida"><div><span>Distância</span><b>{num(s["comprimento"] / 1000, 1)} km</b></div>'
            f'<div><span>Ganho</span><b>{num(s["ganho"])} m</b></div><div><span>Média</span><b>{num(s["media"], 1)}%</b></div>'
            f'<div><span>Máxima</span><b>{num(s["maxima"], 1)}%</b></div><div><span>Altitude</span><b>{num(s["base"])} → {num(s["topo"])} m</b></div>'
            f'<div><span>Pontuação</span><b>{num(s["pontos"])}</b></div></div></article>')
    legenda = "".join(f'<li><span style="background:{cor}"></span>{nome}</li>' for _, cor, nome in FAIXAS_INCLINACAO)
    return (f'<section class="subidas"><div class="titulo-subidas"><h2>Subidas</h2><span>{resumo}</span></div>{"".join(cartoes)}'
            f'<ul class="legenda-subidas" aria-label="Inclinação a cada 100 m">{legenda}</ul>'
            '<p class="nota-subidas">Categoria pela pontuação: comprimento (m) × inclinação média (%).</p></section>')


# ----------------------------------------------------------------------------- piso do percurso (OpenStreetMap)
# O piso de cada trecho de 200 m do GPX, pela via mais perto (até 25 m) com a marca de piso no OpenStreetMap (a mesma consulta do BNT Editor). As vias
# vêm do Overpass em telas fixas de 0,05° (baixadas na pasta temporária, não vão para o repositório); o resultado de cada pedal (só o piso ao longo
# da distância, sem coordenada) fica em ferramentas/cache_piso.json. Cada rodada baixa no máximo ORCAMENTO_PISO telas e completa o resto depois.
URL_OVERPASS = "https://overpass-api.de/api/interpreter"
PISO_TELA = 0.05
PISO_PASSO_M = 200
PISO_DISTANCIA_M = 25
PISOS = ["Asfalto", "Calçamento", "Terra", "Sem informação"]
CLASSE_PISO = {"Asfalto": "asfalto", "Calçamento": "calcamento", "Terra": "terra", "Sem informação": "sem-info"}
_cache_piso = None


def caminho_cache_piso():
    return os.path.join(os.path.dirname(__file__), "cache_piso.json")


def carregar_cache_piso():
    global _cache_piso
    if _cache_piso is None:
        _cache_piso = json.load(open(caminho_cache_piso(), encoding="utf-8")) if os.path.exists(caminho_cache_piso()) else {}
    return _cache_piso


def salvar_cache_piso():
    if _cache_piso is not None:
        with open(caminho_cache_piso(), "w", encoding="utf-8", newline="\n") as f:
            json.dump(_cache_piso, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def tipo_do_piso(superficie, via):
    """O grupo do piso pelas marcas da via (as mesmas do BNT Editor); None se as marcas não dizem."""
    s = (superficie or "").lower()
    if s in ("asphalt", "paved", "concrete", "concrete:plates", "concrete:lanes", "chipseal"):
        return "Asfalto"
    if s in ("paving_stones", "sett", "bricks", "brick", "unhewn_cobblestone", "cobblestone", "grass_paver"):
        return "Calçamento"
    if s in ("compacted", "fine_gravel", "pebblestone", "gravel", "unpaved", "ground", "dirt", "earth", "mud", "clay", "rock", "sand", "grass"):
        return "Terra"
    if not s and (via or "").lower() in ("track", "path", "bridleway"):
        return "Terra"
    return None


def tela_do_piso(linha, coluna, pasta, orcamento):
    """As vias de uma tela (lista de (lat1, lon1, lat2, lon2, piso)); baixa do Overpass se não está na pasta. None se não deu (sem orçamento ou falhou)."""
    arquivo = os.path.join(pasta, f"piso_{linha * PISO_TELA:.2f}_{coluna * PISO_TELA:.2f}.json")
    if not os.path.exists(arquivo):
        if orcamento["telas"] <= 0:
            return None
        area = f"({linha * PISO_TELA:.4f},{coluna * PISO_TELA:.4f},{(linha + 1) * PISO_TELA:.4f},{(coluna + 1) * PISO_TELA:.4f})"
        consulta = ('[out:json][timeout:60];(way["highway"]["highway"!~"^(footway|steps|pedestrian|corridor)$"]["surface"]' + area +
                    ';way["highway"~"^(track|path|bridleway)$"][!"surface"]' + area + ';);out tags geom;')
        orcamento["telas"] -= 1
        for tentativa in range(3):
            try:
                req = urllib.request.Request(URL_OVERPASS, data=urllib.parse.urlencode({"data": consulta}).encode(), headers={"User-Agent": AGENTE})
                with urllib.request.urlopen(req, timeout=90) as r:
                    dados = r.read()
                json.loads(dados)                        # só guarda se a resposta é um JSON inteiro
                os.makedirs(pasta, exist_ok=True)
                with open(arquivo, "wb") as f:
                    f.write(dados)
                time.sleep(1)                            # sem pressa: o serviço é comunitário
                break
            except Exception as erro:
                print("  piso: tela", linha, coluna, "tentativa", tentativa + 1, "-", erro)
                time.sleep(10 * (tentativa + 1))
        else:
            return None
    vias = []
    for el in json.load(open(arquivo, encoding="utf-8-sig")).get("elements", []):
        g, tags = el.get("geometry"), el.get("tags", {})
        if g:
            tipo = tipo_do_piso(tags.get("surface"), tags.get("highway"))
            vias.extend((a["lat"], a["lon"], b["lat"], b["lon"], tipo) for a, b in zip(g, g[1:]))
    return vias


def distancia_ao_segmento(lat, lon, s):
    mx = 111320 * math.cos(math.radians(lat))
    ax, ay, bx, by = (s[1] - lon) * mx, (s[0] - lat) * 111320, (s[3] - lon) * mx, (s[2] - lat) * 111320
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx, ay + t * dy)


def piso_do_pedal(p, caminho, pasta, orcamento):
    """O piso a cada 200 m do GPX do pedal (lista de nomes de PISOS), do cache ou calculado agora; None se faltam telas (fica para a próxima)."""
    cache = carregar_cache_piso()
    chave = str(p["id"])
    if chave in cache:
        return [nome for nome, vezes in cache[chave] for _ in range(vezes)]
    pontos = [(float(a), float(b)) for a, b in re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)">', open(caminho, encoding="utf-8").read())]
    if len(pontos) < 5:
        return None
    amostras, acumulado, alvo = [pontos[0]], 0.0, PISO_PASSO_M
    for a, b in zip(pontos, pontos[1:]):
        acumulado += metros(a, b)
        while acumulado >= alvo:
            amostras.append(b)
            alvo += PISO_PASSO_M
    telas = sorted({(math.floor(la / PISO_TELA), math.floor(lo / PISO_TELA)) for la, lo in amostras})
    grade = {}
    for linha, coluna in telas:
        vias = tela_do_piso(linha, coluna, pasta, orcamento)
        if vias is None:
            return None
        for s in vias:                                   # índice por células de 0,0005° (o ponto olha a dele e as vizinhas)
            for cx in range(math.floor(min(s[1], s[3]) / 0.0005), math.floor(max(s[1], s[3]) / 0.0005) + 1):
                for cy in range(math.floor(min(s[0], s[2]) / 0.0005), math.floor(max(s[0], s[2]) / 0.0005) + 1):
                    grade.setdefault((cx, cy), []).append(s)
    piso = []
    for la, lo in amostras:
        cx, cy = math.floor(lo / 0.0005), math.floor(la / 0.0005)
        perto = [s for dx in (-1, 0, 1) for dy in (-1, 0, 1) for s in grade.get((cx + dx, cy + dy), [])]
        melhor = min(perto, key=lambda s: distancia_ao_segmento(la, lo, s), default=None)
        perto_o_bastante = melhor is not None and distancia_ao_segmento(la, lo, melhor) <= PISO_DISTANCIA_M
        piso.append((melhor[4] if perto_o_bastante else None) or "Sem informação")
    corridas = []
    for nome in piso:
        if corridas and corridas[-1][0] == nome:
            corridas[-1][1] += 1
        else:
            corridas.append([nome, 1])
    cache[chave] = corridas
    return piso


def terreno_do_pedal(p):
    """O tipo de terreno do pedal, para o filtro da lista: "asfalto" (80% ou mais no asfalto), "terra" (metade ou mais na terra) ou "misto";
    "" enquanto o piso não foi lido."""
    piso = p.get("_piso")
    if not piso:
        return ""
    if piso.count("Asfalto") >= 0.8 * len(piso):
        return "asfalto"
    if piso.count("Terra") >= 0.5 * len(piso):
        return "terra"
    return "misto"


def bloco_piso(piso):
    """O resumo do piso embaixo do mapa: quanto de cada um, em % e km. '' sem piso."""
    if not piso:
        return ""
    itens = []
    for nome in PISOS:
        vezes = piso.count(nome)
        if vezes:
            itens.append(f'<li><span class="amostra piso-{CLASSE_PISO[nome]}"></span>{round(vezes / len(piso) * 100)}% {nome.lower()} '
                         f'({num(vezes * PISO_PASSO_M / 1000, 1)} km)</li>')
    return f'<div class="piso-resumo"><strong>Piso</strong><ul>{"".join(itens)}</ul></div>'


def tracado_com_piso(svg, piso):
    """O traçado do mapa em pedaços na cor do piso: cada pedaço da linha pega o piso da fração da distância em que está (a mesma ligação que o
    script da página usa entre o perfil e o mapa). O traçado inteiro (path.linha) continua por cima, transparente, para o mouse."""
    m = re.search(r'<path class="linha" d="M([^"]+)"/>', svg or "")
    if not piso or not m:
        return svg
    pts = [tuple(map(float, par.split())) for par in m.group(1).split(" L")]
    if len(pts) < 2:
        return svg
    trechos = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(trechos) or 1
    pedacos, andado = [], 0.0
    for i, t in enumerate(trechos):
        nome = piso[min(len(piso) - 1, int((andado + t / 2) / total * len(piso)))]
        andado += t
        a, b = f"{pts[i][0]:.1f} {pts[i][1]:.1f}", f"{pts[i + 1][0]:.1f} {pts[i + 1][1]:.1f}"
        if pedacos and pedacos[-1][0] == nome:
            pedacos[-1][1].append(b)
        else:
            pedacos.append((nome, [a, b]))
    caminhos = "".join(f'<path class="piso piso-{CLASSE_PISO[nome]}" d="M{" L".join(ps)}"/>' for nome, ps in pedacos)
    return svg.replace('<path class="linha"', caminhos + '<path class="linha"', 1)


NOTA_GPX = '<p class="nota-gpx">O GPX traz o percurso sem os primeiros e os últimos 800 m, para não mostrar de onde o pedal sai.</p>'


def nome_do_arquivo_gpx(p):
    """'Ciladinha de leve - Igreja Sao Jose do Queimado': o título, sem acentos e símbolos, até 46 letras.
    O app da iGPSPORT usa o nome do arquivo como nome da rota e aceita até 50 letras (com o '.gpx')."""
    texto = re.sub(r"[^A-Za-z0-9 -]+", " ", sem_acento(titulo_exibido(p)))
    texto = re.sub(r"\s+", " ", texto).strip()
    if len(texto) > 46:
        texto = texto[:47].rsplit(" ", 1)[0]          # corta numa palavra inteira
        texto = re.sub(r"( (e|a|o|de|do|da|dos|das|em|no|na|nos|nas|com|pelo|pela|-))+$", "", texto)      # e sem "e", "de"... sobrando no fim
    return texto.rstrip(" -")


def bloco_gpx(p):
    """Botão de download do GPX no fim da página do pedal (só se o arquivo existe)."""
    if not p.get("_gpx"):
        return ""
    nome = f"{nome_do_arquivo_gpx(p)}.gpx"
    return (f'<a class="botao claro" href="/pedais/gpx/{p["id"]}.gpx" download="{html.escape(nome)}">{ICONE_BAIXAR}Baixar GPX</a> '
            f'<a class="botao claro" href="/planejar-pedal/?pedal={p["id"]}">{ICONE_ROTA}Planejar este pedal</a>')


# ----------------------------------------------------------------------------- bairros e localidades (OpenStreetMap)
NAO_E_BAIRRO = re.compile(r"^(terminal|posto|rodovi|br-|es-|aeroporto|rodovi[aá]ria)", re.I)   # pontos de referência que o OSM marca como lugar
CHAVES_LUGAR = ["suburb", "neighbourhood", "quarter", "city_district", "village", "hamlet"]
CORTE_LUGARES_M = 2500        # não lista os primeiros e os últimos 2,5 km, nos pedais que saem/chegam perto de casa
LUGARES_VISIVEIS = 6           # a tabela de lugares mostra só os 6 primeiros; o botão abre o resto
JUNTAR_LUGARES_KM = 4           # mesmo bairro em dois municípios com até 4 km de distância (e nada no meio) = um bairro só, cortado pela divisa
PASSO_LUGARES_M = 1000        # um ponto a cada 1 km de percurso (a cada 3 km, bairros pequenos passavam batido)
_cache_lugares = None


def caminho_cache_lugares():
    return os.environ.get("CACHE_LUGARES_ARQUIVO") or os.path.join(os.path.dirname(__file__), "cache_lugares.json")


def carregar_cache_lugares():
    global _cache_lugares
    if _cache_lugares is None:
        caminho = caminho_cache_lugares()
        _cache_lugares = json.load(open(caminho, encoding="utf-8")) if os.path.exists(caminho) else {}
    return _cache_lugares


def salvar_cache_lugares():
    if _cache_lugares is not None:
        with open(caminho_cache_lugares(), "w", encoding="utf-8", newline="\n") as f:
            json.dump(_cache_lugares, f, ensure_ascii=False, sort_keys=True, indent=0)


def lugar_do_ponto(lat, lon, orcamento):
    """Bairro ou localidade do ponto (texto; "" se o OpenStreetMap não tem nenhum). None = ainda não deu para consultar."""
    cache = carregar_cache_lugares()
    chave = f"{lat:.3f},{lon:.3f}"
    if chave in cache:
        return cache[chave]
    if orcamento["consultas"] <= 0 or orcamento["falhas"] >= 5:
        return None
    url = (f"https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=14&addressdetails=1&accept-language=pt-BR"
           f"&lat={lat:.5f}&lon={lon:.5f}&email=contato@brotenatrilha.com.br")
    orcamento["consultas"] -= 1
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=30) as r:
            endereco = json.load(r).get("address", {})
        lugar = next((endereco[k] for k in CHAVES_LUGAR if endereco.get(k)), "")
        cache[chave] = lugar
        orcamento["falhas"] = 0
        time.sleep(1.1)                              # a regra do Nominatim: no máximo uma consulta por segundo
        return lugar
    except Exception:
        orcamento["falhas"] += 1
        time.sleep(5)
        return None


def amostras_do_percurso(pontos, distancia_m=None):
    """[(lat, lon, km)]: um ponto a cada 1 km. O km conta desde a largada de verdade (a distância do Strava ajusta o traçado simplificado)."""
    if len(pontos) < 4:
        return []
    acum = [0.0]
    for a, b in zip(pontos, pontos[1:]):
        acum.append(acum[-1] + metros(a, b))
    total = acum[-1]
    corte = CORTE_LUGARES_M if perto_de_casa(pontos) else 0   # mesma regra do mapa: só corta quem sai de perto de casa
    if total < 4 * corte:
        return []
    miolo = [(p, d) for p, d in zip(pontos, acum) if corte <= d <= total - corte]
    if len(miolo) < 2:
        return []
    escala = distancia_m / total if distancia_m and total else 1.0
    saida, ultimo = [miolo[0]], miolo[0][1]
    for ponto, d in miolo[1:]:
        if d - ultimo >= PASSO_LUGARES_M:
            saida.append((ponto, d))
            ultimo = d
    return [(p[0], p[1], d * escala / 1000) for p, d in saida]


def lugares_do_percurso(pontos, orcamento, distancia_m=None):
    """[[km, bairro ou localidade, município]] na ordem do percurso; km = onde o percurso entra no lugar. Só entra o que o OpenStreetMap conhece."""
    vistos, linhas = set(), []
    for lat, lon, km in amostras_do_percurso(pontos, distancia_m):
        cidade = municipio_do_ponto(lat, lon)
        lugar = lugar_do_ponto(lat, lon, orcamento)
        if lugar is None:
            orcamento["incompleto"] = True               # ainda não deu para consultar: a lista deste pedal fica para a próxima rodada
        if not cidade or not lugar or lugar == cidade or NAO_E_BAIRRO.match(lugar):
            continue
        if (cidade, lugar) not in vistos:
            vistos.add((cidade, lugar))
            linhas.append([round(km, 1), lugar, cidade])
    return linhas


def bloco_lugares(p):
    linhas = p.get("_lugares") or []
    if not linhas or len(linhas[0]) != 3:                # formato antigo (cidade + lista): a rodada completa refaz
        return ""
    juntas = []                                          # bairro cortado pela divisa: o mesmo nome em dois municípios, um logo após o outro, vira uma linha só
    for km, lugar, cidade in linhas:
        if juntas and juntas[-1][1] == lugar and km - juntas[-1][0] <= JUNTAR_LUGARES_KM:
            if cidade not in juntas[-1][2]:
                juntas[-1][2].append(cidade)
        else:
            juntas.append([km, lugar, [cidade]])
    corpo = "".join(f"<tr{' class=\"extra\"' if i >= LUGARES_VISIVEIS else ''}><td class=\"km\">{num(km, 1)}</td><td>{html.escape(lugar)}</td>"
                    f"<td>{html.escape(' / '.join(cidades))}</td></tr>" for i, (km, lugar, cidades) in enumerate(juntas))
    botao = (f'<button type="button" class="botao claro mais-lugares" data-total="{len(juntas)}" aria-expanded="false" hidden>Mostrar todos os {len(juntas)}{ICONE_BAIXO}</button>'
             if len(juntas) > LUGARES_VISIVEIS else "")   # sem JavaScript o botão fica escondido e a lista aparece inteira
    return ('<section class="lugares"><h2>Por onde passa</h2><table><thead><tr><th>Km</th><th>Bairro ou localidade</th><th>Município</th></tr></thead>'
            '<tbody>' + corpo + '</tbody></table>' + botao +
            '<p class="nota-lugares">O km é onde o percurso entra no lugar (conferido a cada 1 km). Bairros e localidades segundo o OpenStreetMap'
            + (' e sem o começo e o fim do pedal' if p.get('_cortado') else '') + '.</p></section>')


# ----------------------------------------------------------------------------- clima no início e no fim (Open-Meteo)
PONTOS_CARDEAIS = ["N", "NNE", "NE", "ENE", "L", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
_cache_clima = None
_horas = {}


def caminho_cache_clima():
    return os.environ.get("CACHE_CLIMA_ARQUIVO") or os.path.join(os.path.dirname(__file__), "cache_clima.json")


def carregar_cache_clima():
    global _cache_clima
    if _cache_clima is None:
        caminho = caminho_cache_clima()
        _cache_clima = json.load(open(caminho, encoding="utf-8")) if os.path.exists(caminho) else {}
    return _cache_clima


def salvar_cache_clima():
    if _cache_clima is not None:
        with open(caminho_cache_clima(), "w", encoding="utf-8", newline="\n") as f:
            json.dump(_cache_clima, f, ensure_ascii=False, sort_keys=True, indent=0)


def horas_do_dia(lat, lon, dia):
    """{hora: {temp, vento, dir, rajada}} do dia, para um ponto arredondado a ~11 km (o modelo não é mais fino que isso, e
    assim a coordenada exata de onde o pedal sai nunca vai para fora)."""
    lat, lon = round(lat, 1), round(lon, 1)
    chave = f"{lat},{lon},{dia}"
    if chave in _horas:
        return _horas[chave]
    campos = "temperature_2m,apparent_temperature,wind_speed_10m,wind_direction_10m,wind_gusts_10m,weather_code,precipitation,cloud_cover"
    urls = [f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={dia}&end_date={dia}&hourly={campos}&timezone=America%2FSao_Paulo",
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly={campos}&past_days=14&forecast_days=1&timezone=America%2FSao_Paulo"]
    for url in urls:                                  # o arquivo histórico atrasa uns dias: nos dias recentes vale a previsão com "dias passados"
        try:
            h = http_json(url, None, {"User-Agent": AGENTE})["hourly"]
            saida = {}
            for i, t in enumerate(h["time"]):
                if t.startswith(dia) and h["temperature_2m"][i] is not None:
                    saida[int(t[11:13])] = {"temp": h["temperature_2m"][i], "sens": h["apparent_temperature"][i], "vento": h["wind_speed_10m"][i],
                                           "dir": h["wind_direction_10m"][i], "rajada": h["wind_gusts_10m"][i],
                                           "codigo": h["weather_code"][i], "chuva": h["precipitation"][i] or 0,
                                           "nuvens": h["cloud_cover"][i]}
            if saida:
                _horas[chave] = saida
                time.sleep(0.3)
                return saida
        except Exception:
            continue
    return None


def clima_do_pedal(p, pontos, cache):
    """Temperatura e vento na hora mais próxima do começo e do fim do pedal (None se ainda não deu para obter)."""
    chave = str(p["id"])
    if cache.get(chave, {}).get("ok") and "serie" in cache[chave] and all("dir" in r for r in cache[chave]["serie"]):
        return cache[chave]
    if len(pontos) < 2:
        return None
    inicio = datetime.strptime(p["start_date_local"][:19], "%Y-%m-%dT%H:%M:%S")
    fim = inicio + timedelta(seconds=p.get("elapsed_time") or p["moving_time"])
    mesmo_dia = fim.date() == inicio.date()
    ultima = fim.hour if mesmo_dia else 23
    res = {"ok": False, "chuva_mm": 0.0}
    for rotulo, instante, ponto in (("inicio", inicio, pontos[0]), ("fim", fim, pontos[-1])):
        horas = horas_do_dia(ponto[0], ponto[1], instante.strftime("%Y-%m-%d"))
        hora = min(int(round(instante.hour + instante.minute / 60)), 23)
        if not horas or hora not in horas:
            return None
        res[rotulo] = {"hora": instante.strftime("%H:%M"), **horas[hora]}
        if rotulo == "inicio":                         # chuva somada das horas em que o pedal esteve na estrada (no dia da saída)
            res["chuva_mm"] = round(sum((horas.get(h2) or {}).get("chuva", 0) for h2 in range(inicio.hour, ultima + 1)), 1)
            # série hora a hora, de uma hora antes da saída a uma hora depois da chegada, para o gráfico
            res["serie"] = [{"h": h2, **{k: (horas[h2].get(k) or 0) for k in ("temp", "sens", "vento", "dir", "rajada", "chuva")}}
                            for h2 in range(max(0, inicio.hour - 1), min(23, ultima + 1) + 1) if h2 in horas]
            res["janela"] = [round(inicio.hour + inicio.minute / 60, 2),
                             round(fim.hour + fim.minute / 60, 2) if mesmo_dia else 24.0]
    res["ok"] = True
    cache[chave] = res
    return res


CEU = {0: "Céu limpo", 1: "Céu quase limpo", 2: "Parcialmente nublado", 3: "Nublado", 45: "Neblina", 48: "Neblina",
       51: "Garoa fraca", 53: "Garoa", 55: "Garoa forte", 56: "Garoa", 57: "Garoa", 61: "Chuva fraca", 63: "Chuva", 65: "Chuva forte",
       66: "Chuva", 67: "Chuva", 80: "Pancadas de chuva fracas", 81: "Pancadas de chuva", 82: "Pancadas de chuva fortes",
       95: "Trovoada", 96: "Trovoada com granizo", 99: "Trovoada com granizo"}


def descricao_ceu(d):
    return CEU.get(int(d.get("codigo") or 0), "Nublado" if (d.get("nuvens") or 0) > 60 else "Céu parcialmente nublado")


def rosa(graus):
    return PONTOS_CARDEAIS[int((graus % 360) / 22.5 + 0.5) % 16]


def descricao_vento(d):
    if d["vento"] < 2:
        return "vento calmo"
    t = f"vento de {rosa(d['dir'])}, {num(d['vento'])} km/h"
    if d["rajada"] >= 15 and d["rajada"] - d["vento"] >= 10:
        t += f" (rajadas de {num(d['rajada'])} km/h)"
    return t


MOSTRAR_GRAFICO_CLIMA = False                         # desligado a pedido: a página mostra só as colunas de início e fim


def grafico_clima(c):
    """Temperatura, sensação, vento e chuva hora a hora em torno do pedal (SVG); a faixa destacada é a duração do pedal."""
    serie = c.get("serie") or []
    if len(serie) < 2:
        return ""
    W, E, D = 600, 46, 14                                  # largura, margem esquerda e direita
    x0, x1 = serie[0]["h"], serie[-1]["h"]

    def X(h):                                              # 14 de folga em cada ponta para as barras não saírem do quadro
        return E + 14 + (h - x0) / (x1 - x0) * (W - E - D - 28)

    def escala(vmin, vmax, topo, base):
        return lambda v: base - (v - vmin) / ((vmax - vmin) or 1) * (base - topo)

    paineis = {"temp": (14, 116), "vento": (160, 244), "chuva": (318, 382)}
    banda = (f'<rect class="banda" x="{X(max(c["janela"][0], x0)):.1f}" y="6" width="{max(X(min(c["janela"][1], x1)) - X(max(c["janela"][0], x0)), 2):.1f}" '
             f'height="{paineis["chuva"][1] - 0}" rx="4"/>')
    partes = [banda]

    def grade(titulo, topo, base, vmin, vmax, y):
        ticks = {vmin, vmax, round((vmin + vmax) / 2, 1)}
        out = [f'<text class="titulo-painel" x="{E}" y="{topo - 3}">{titulo}</text>']
        for t in sorted(ticks):
            out.append(f'<line class="grade" x1="{E}" x2="{W - D}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                       f'<text class="eixo" x="{E - 6}" y="{y(t) + 4:.1f}" text-anchor="end">{num(t)}</text>')
        return out

    # painel 1: temperatura e sensação
    topo, base = paineis["temp"]
    todos = [v for r in serie for v in (r["temp"], r["sens"])]
    vmin, vmax = math.floor(min(todos)) - 1, math.ceil(max(todos)) + 1
    y = escala(vmin, vmax, topo, base)
    partes += grade("Temperatura (°C)", topo, base, vmin, vmax, y)
    for chave in ("sens", "temp"):
        pts = " ".join(f"{X(r['h']):.1f},{y(r[chave]):.1f}" for r in serie)
        partes.append(f'<polyline class="serie {chave}" points="{pts}"/>')
        for r in serie:
            partes.append(f'<circle class="ponto {chave}" cx="{X(r["h"]):.1f}" cy="{y(r[chave]):.1f}" r="3"><title>{r["h"]:02d}h: {num(r[chave])} °C '
                          f'({"temperatura" if chave == "temp" else "sensação"})</title></circle>')
    for r in serie:
        partes.append(f'<text class="valor" x="{X(r["h"]):.1f}" y="{y(r["temp"]) - 7:.1f}" text-anchor="middle">{num(r["temp"])}</text>')

    # painel 2: vento (barras) e rajadas (traço)
    topo, base = paineis["vento"]
    vmax = max(10, math.ceil(max(r["rajada"] for r in serie) / 10) * 10)
    y = escala(0, vmax, topo, base)
    partes += grade("Vento (km/h)", topo, base, 0, vmax, y)
    partes.append(f'<text class="eixo" x="{E - 6}" y="266" text-anchor="end">vem de</text>')
    larg = (W - E - D - 28) / max(1, (x1 - x0)) * 0.46
    for r in serie:
        x = X(r["h"])
        partes.append(f'<rect class="barra vento" x="{x - larg / 2:.1f}" y="{y(r["vento"]):.1f}" width="{larg:.1f}" height="{base - y(r["vento"]):.1f}" rx="2">'
                      f'<title>{r["h"]:02d}h: vento {num(r["vento"])} km/h, rajadas de {num(r["rajada"])} km/h</title></rect>')
        partes.append(f'<line class="rajada" x1="{x - larg / 2:.1f}" x2="{x + larg / 2:.1f}" y1="{y(r["rajada"]):.1f}" y2="{y(r["rajada"]):.1f}"/>')
        partes.append(f'<text class="valor" x="{x:.1f}" y="{y(max(r["vento"], r["rajada"])) - 5:.1f}" text-anchor="middle">{num(r["vento"])}</text>')
        # seta aponta para onde o vento sopra (a direção do modelo diz de onde ele vem), com a letra de onde vem embaixo
        partes.append(f'<g class="seta vento" transform="translate({x:.1f} 262) rotate({r["dir"] % 360:.0f})"><path d="M0,-8 V7 M-4,2 L0,7 L4,2"/>'
                      f'<title>{r["h"]:02d}h: vento de {rosa(r["dir"])}</title></g>')
        partes.append(f'<text class="eixo" x="{x:.1f}" y="288" text-anchor="middle">{rosa(r["dir"])}</text>')

    # painel 3: chuva
    topo, base = paineis["chuva"]
    vmax = max(2, math.ceil(max(r["chuva"] for r in serie)))
    y = escala(0, vmax, topo, base)
    partes += grade("Chuva (mm por hora)", topo, base, 0, vmax, y)
    for r in serie:
        if r["chuva"] > 0:
            partes.append(f'<rect class="barra chuva" x="{X(r["h"]) - larg / 2:.1f}" y="{y(r["chuva"]):.1f}" width="{larg:.1f}" height="{base - y(r["chuva"]):.1f}" rx="2">'
                          f'<title>{r["h"]:02d}h: {num(r["chuva"], 1)} mm</title></rect>')
    for r in serie:
        partes.append(f'<text class="eixo" x="{X(r["h"]):.1f}" y="402" text-anchor="middle">{r["h"]:02d}h</text>')

    resumo = (f'Gráfico do tempo hora a hora: temperatura entre {num(min(r["temp"] for r in serie))} e {num(max(r["temp"] for r in serie))} °C, '
              f'vento de até {num(max(r["vento"] for r in serie))} km/h e {"chuva" if c.get("chuva_mm", 0) >= 0.2 else "sem chuva"} durante o pedal.')
    legenda = ('<p class="legenda"><span class="l temp">Temperatura</span><span class="l sens">Sensação</span><span class="l vento">Vento</span>'
               '<span class="l rajada">Rajada</span><span class="l seta">Seta: para onde o vento sopra</span><span class="l chuva">Chuva</span><span class="l banda">Duração do pedal</span></p>')
    return (f'<div class="grafico-rolagem"><svg class="grafico-clima" viewBox="0 0 {W} 410" role="img" aria-label="{html.escape(resumo)}">'
            + "".join(partes) + "</svg></div>" + legenda)


def bloco_clima(p):
    c = p.get("_clima")
    if not c:
        return ""

    def coluna(rotulo, d):
        return f'<div><small>{rotulo} · {d["hora"]}</small><strong>{num(d["temp"])} °C</strong><span class="ceu">{descricao_ceu(d)}</span><span>sensação de {num(d["sens"])} °C · {descricao_vento(d)}</span></div>'
    return ('<section class="clima"><h2>Clima</h2><div class="clima-grade">' + coluna("No início", c["inicio"]) + coluna("No fim", c["fim"]) +
            '</div>' + (grafico_clima(c) if MOSTRAR_GRAFICO_CLIMA else "") + '<p class="chuva-pedal">' + ("Sem chuva durante o pedal." if c.get("chuva_mm", 0) < 0.2 else f"Choveu cerca de {num(c['chuva_mm'], 1)} mm durante o pedal.") +
            '</p><p class="nota-clima">Valores estimados por modelo para a região (grade de uns 10 km), na hora mais próxima do começo e do fim. '
            'Dados do tempo: Open-Meteo.com (CC BY 4.0).</p></section>')


def slug_do_titulo(p, titulo):
    t = re.sub(r"[^a-z0-9]+", "-", sem_acento(titulo.lower())).strip("-")
    if len(t) > 60:
        t = t[:60].rsplit("-", 1)[0]
    return f'{p["start_date_local"][:10]}-{t}'


def slug_do_pedal(p):
    return slug_do_titulo(p, titulo_exibido(p))


def slug_antigo(p):
    """O endereço de antes (do nome da atividade do Strava): a página antiga vira um redirecionamento para o endereço novo, para os links e o Google não quebrarem."""
    return slug_do_titulo(p, titulo_do_pedal(p["name"]))


def pagina_de_redirecionamento(p):
    destino = f"/pedais/{p['_slug']}/"
    titulo = html.escape(titulo_exibido(p))
    return (f'<!doctype html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n<title>{titulo} | Brote na Trilha</title>\n'
            f'<meta name="robots" content="noindex">\n<link rel="canonical" href="https://brotenatrilha.com.br{destino}">\n'
            f'<meta http-equiv="refresh" content="0; url={destino}">\n</head>\n<body>\n'
            f'<p>Esta página mudou: <a href="{destino}">{titulo}</a>.</p>\n</body>\n</html>\n')


def numeros(p):
    km = p["distance"] / 1000
    media = km / (p["moving_time"] / 3600) if p["moving_time"] else 0
    return km, media


def trecho_descricao(video):
    """O primeiro parágrafo da descrição do vídeo (sem links, hashtags e chamadas), para o texto da página do pedal."""
    if not video:
        return ""
    linhas = []
    for linha in video["descricao"].replace("\r", "").split("\n"):
        linha = linha.strip()
        if not linha:
            if linhas:
                break
            continue
        if re.search(r"https?://|^#|strava|komoot|inscreva|^rota[ ,:]|^[-•*]", linha, re.I):
            if linhas:
                break
            continue
        linhas.append(linha)
    t = " ".join(linhas)
    return (t[:480].rsplit(" ", 1)[0] + "…") if len(t) > 480 else t


CAPA_L = 640                    # largura da capa guardada (WebP 16:9); o cartão mostra uns 400 px
DIAS_PARA_REFAZER_CAPA = 14     # a capa de um vídeo recente é baixada de novo a cada rodada (o canal costuma trocá-la nos primeiros dias)


def baixar_capa(video, pasta_capas, refazer):
    """Guarda a capa do vídeo em capas/ID.webp (16:9, 640 px). Devolve se o arquivo existe depois (sem Pillow, sem internet ou sem capa, fica sem)."""
    arquivo = os.path.join(pasta_capas, f"{video['id']}.webp")
    if os.path.exists(arquivo) and not refazer:
        return True
    url = video.get("capa")
    if Image is None or not url:
        return os.path.exists(arquivo)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = r.read()
        imagem = Image.open(io.BytesIO(dados)).convert("RGB")
    except Exception as erro:
        print("  sem capa:", video["titulo"], "-", erro)
        return os.path.exists(arquivo)
    largura, altura = imagem.size
    if largura / altura < 1.7:   # capa em 4:3 com tarjas pretas em cima e embaixo: corta o meio, em 16:9
        nova = round(largura * 9 / 16)
        topo = (altura - nova) // 2
        imagem = imagem.crop((0, topo, largura, topo + nova))
    if imagem.width > CAPA_L:
        imagem = imagem.resize((CAPA_L, round(CAPA_L * imagem.height / imagem.width)), Image.LANCZOS)
    os.makedirs(pasta_capas, exist_ok=True)
    imagem.save(arquivo, "WEBP", quality=80, method=6)
    return True


def capa_recente(video):
    """O vídeo saiu há pouco (a capa pode mudar nos primeiros dias)."""
    try:
        publicado = datetime.fromisoformat(video["publicado"].replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return False
    return datetime.now(timezone.utc) - publicado < timedelta(days=DIAS_PARA_REFAZER_CAPA)


# As pastas de pedais/ que guardam arquivos e não páginas de pedais: a limpeza das páginas antigas não pode apagá-las
PASTAS_DE_ARQUIVOS = ("mapas", "gpx", "capas", "mapa", "compartilhar")


INICIO_REDIRECIONAMENTOS = "# --- pedais: endereços antigos (gerado pelo gerar_pedais.py; não editar à mão) ---"
FIM_REDIRECIONAMENTOS = "# --- fim dos pedais ---"


def enderecos_antigos(arquivo, base, pedais):
    """{endereço antigo: endereço de agora} dos pedais cujo título mudou: os já gravados no _redirects e as páginas que esta rodada
    vai apagar. A página diz de qual pedal era pelo link do GPX. Chamar antes de limpar_paginas_antigas."""
    texto = open(arquivo, encoding="utf-8").read() if os.path.exists(arquivo) else ""
    bloco = texto.partition(INICIO_REDIRECIONAMENTOS)[2].partition(FIM_REDIRECIONAMENTOS)[0]
    destinos = dict(re.findall(r"^/pedais/([^/ ]+)/ /pedais/([^/ ]+)/ 301$", bloco, re.M))
    atuais = {p["_slug"] for p in pedais}
    por_id = {str(p["id"]): p["_slug"] for p in pedais}
    for nome in os.listdir(base):
        pagina = os.path.join(base, nome, "index.html")
        if nome in atuais or nome in destinos or not os.path.exists(pagina):
            continue
        gpx = re.search(r"/pedais/gpx/(\d+)\.gpx", open(pagina, encoding="utf-8").read())
        if gpx and re.match(r"\d{4}-\d{2}-\d{2}-", nome) and gpx[1] in por_id:
            destinos[nome] = por_id[gpx[1]]
    for antigo in destinos:                             # o destino também pode ter mudado: segue até o endereço de agora
        vistos = {antigo}
        while destinos[antigo] not in atuais and destinos[antigo] in destinos and destinos[antigo] not in vistos:
            vistos.add(destinos[antigo])
            destinos[antigo] = destinos[destinos[antigo]]
    return {a: n for a, n in destinos.items() if n in atuais and a not in atuais}


def escrever_redirecionamentos(arquivo, pares):
    """Grava no _redirects da Cloudflare o 301 de cada endereço antigo de pedal para o de agora (o Google prefere o 301 do servidor
    ao meta refresh da página). As linhas de fora do bloco dos pedais (as feitas à mão) ficam como estão."""
    linhas = open(arquivo, encoding="utf-8").read().splitlines() if os.path.exists(arquivo) else []
    if INICIO_REDIRECIONAMENTOS in linhas and FIM_REDIRECIONAMENTOS in linhas:
        i, j = linhas.index(INICIO_REDIRECIONAMENTOS), linhas.index(FIM_REDIRECIONAMENTOS)
        linhas = linhas[:i] + linhas[j + 1:]
    while linhas and not linhas[-1].strip():
        linhas.pop()
    bloco = [INICIO_REDIRECIONAMENTOS]
    for antigo, novo in sorted(pares):
        bloco += [f"/pedais/{antigo}/ /pedais/{novo}/ 301", f"/pedais/{antigo} /pedais/{novo}/ 301"]
    bloco.append(FIM_REDIRECIONAMENTOS)
    with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas + ([""] if linhas else []) + bloco) + "\n")


def limpar_paginas_antigas(base, slugs):
    """Apaga as pastas de pedais que saíram da página (as de arquivos, como mapas, gpx e capas, ficam)."""
    for nome in os.listdir(base):
        if nome not in PASTAS_DE_ARQUIVOS and os.path.isdir(os.path.join(base, nome)) and nome not in slugs:
            shutil.rmtree(os.path.join(base, nome))
            print("  página removida:", nome)


def mapa_html(p, prefixo_mapas, carregar="lazy"):
    if p.get("_mapa"):
        # slice: se a caixa do mapa não tiver a proporção da imagem (no cartão da lista ela é 16:9, como a capa), o traçado acompanha o
        # recorte do fundo (object-fit: cover); com a proporção da imagem (a página do pedal) não muda nada
        tracado = p["_mapa"].replace("<svg ", '<svg preserveAspectRatio="xMidYMid slice" ', 1) if 'preserveAspectRatio' not in p["_mapa"] else p["_mapa"]
        return (f'<div class="mapa com-fundo"><img src="{prefixo_mapas}{p["id"]}.webp" width="{MAPA_L}" height="{MAPA_A}" '
                f'loading="{carregar}" decoding="async" alt="">{tracado}</div>')
    return p.get("_svg") or '<div class="mapa vazio">Sem traçado</div>'


def mapa_do_pedal(p):
    """O mapa da página do pedal: o de sempre, com o traçado na cor do piso quando o piso já foi lido (o cartão da lista fica como era)."""
    if p.get("_mapa") and p.get("_piso"):
        return mapa_html({**p, "_mapa": tracado_com_piso(p["_mapa"], p["_piso"])}, "/pedais/mapas/", "eager").replace('class="mapa com-fundo"', 'class="mapa com-fundo com-piso"', 1)
    return mapa_html(p, "/pedais/mapas/", "eager")


ICONE_TOCAR = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4.5v15l13-7.5z"/></svg>'                       # os ícones dos botões de ação (traço fino, como os do Planejar pedal)
ICONE_BAIXAR = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>'
ICONE_MAPA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/></svg>'
ICONE_CAPA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9.5v5l4.5-2.5z"/></svg>'
ICONE_BAIXO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
ICONE_ROTA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="18" r="2.3"/><circle cx="18" cy="6" r="2.3"/><path d="M8.3 18H14a3.5 3.5 0 0 0 0-7h-4a3.5 3.5 0 0 1 0-7h5.7"/></svg>'


def botoes(p, claro_assistir=False, extra="", strava=True):
    links = []
    if p.get("_video"):
        links.append(f'<a class="botao" href="https://www.youtube.com/watch?v={p["_video"]["id"]}" target="_blank" rel="noopener">{ICONE_TOCAR}Assistir</a>')
    if strava:
        links.append(f'<a class="botao claro" href="https://www.strava.com/activities/{p["id"]}" target="_blank" rel="noopener">View on Strava</a>')
    return " ".join(links) + extra


def cartao(p, primeiro=False):
    km, media = numeros(p)
    titulo = html.escape(titulo_exibido(p))
    mapa = mapa_html(p, "/pedais/mapas/")
    # a capa do primeiro cartão é a maior imagem da tela ao abrir: vem logo, sem esperar a rolagem (Lighthouse: LCP)
    carregar = 'fetchpriority="high"' if primeiro else 'loading="lazy"'
    capa = (f'<div class="capa"><img src="/pedais/capas/{p["_video"]["id"]}.webp" width="{CAPA_L}" height="{CAPA_L * 9 // 16}" '
            f'{carregar} decoding="async" alt="Capa do vídeo {titulo}"></div>') if p.get("_capa") else ""
    # O botão de trocar a imagem só deste cartão (aparece com JavaScript; sem ele fica a capa); fora do link, que não pode ter botão dentro
    alterna = ('<button type="button" class="alterna" hidden aria-pressed="false" aria-label="Ver mapa deste pedal">' + ICONE_MAPA + 'Ver mapa</button>'
               if capa else "")
    return f"""      <article class="pedal{"" if capa else " sem-capa"}" data-ano="{p["start_date_local"][:4]}" data-km="{km:.1f}" data-nome="{html.escape(normalizar(p["name"] + " " + titulo_exibido(p) + " " + " ".join(p.get("_passa", []))))}" data-subida="{nivel_da_subida(p)}" data-terreno="{terreno_do_pedal(p)}" data-sai="{slug_texto(p.get("_sai") or "")}" data-chega="{slug_texto(p.get("_chega") or "")}" data-passa="|{"|".join(slug_texto(c) for c in p.get("_passa", []))}|">
        <div class="imagem">
          <a class="mapa-link" href="/pedais/{p['_slug']}/" aria-label="Ver o pedal {titulo}">{capa}{mapa}</a>
          {alterna}
        </div>
        <div class="corpo">
          <h3><a href="/pedais/{p['_slug']}/">{titulo}</a></h3>
          <p class="data">{data_longa(p["start_date_local"])}</p>
          {linha_cidades(p)}
          <dl>
            <div><dt>Distância</dt><dd>{num(km, 1)} km</dd></div>
            <div><dt>Subida</dt><dd>{num(subida_do_pedal(p))} m</dd></div>
            <div><dt>Tempo</dt><dd>{duracao(p["moving_time"])}</dd></div>
            <div><dt>Média</dt><dd>{num(media, 1)} km/h</dd></div>
          </dl>
          <a class="planejar-atalho" href="/planejar-pedal/?pedal={p["id"]}">{ICONE_ROTA}Planejar este pedal</a>
        </div>
      </article>"""


def anos_dos_pedais(pedais):
    """Os anos que têm pedal, do mais novo ao mais velho."""
    return sorted({p["start_date_local"][:4] for p in pedais}, reverse=True)


def endereco_da_lista(ano, anos):
    """O ano mais novo fica em /pedais/; os outros em /pedais/<ano>/ (a lista de um ano só pesa bem menos)."""
    return "/pedais/" if ano == anos[0] else f"/pedais/{ano}/"


def montar_pagina(todos, modelo, ano):
    """A lista de pedais de um ano: os cartões do ano, os filtros e a navegação entre os anos."""
    anos = anos_dos_pedais(todos)
    pedais = [p for p in todos if p["start_date_local"][:4] == ano]
    blocos = [f'    <div class="bloco-ano">\n    <h2 class="ano">{ano}</h2>\n    <div class="grade">\n'
              + "\n".join(cartao(p, i == 0) for i, p in enumerate(pedais)) + "\n    </div>\n    </div>"]
    nav_anos = "".join(f'<a href="{endereco_da_lista(a, anos)}"' + (' aria-current="page"' if a == ano else "")
                       + f'>{a}<small>{sum(1 for p in todos if p["start_date_local"][:4] == a)}</small></a>' for a in anos)
    titulo = "Pedais" if ano == anos[0] else f"Pedais de {ano}"
    descricao = (f"Os {len(pedais)} pedais de {ano} do canal Brote na Trilha: percurso, distância, subida, tempo e o vídeo de cada passeio pelo Espírito Santo."
                 if ano != anos[0] else "Os pedais do canal Brote na Trilha: percurso, distância, subida, tempo e o vídeo de cada passeio pelo Espírito Santo.")
    cont_passa, cont_sai, cont_chega = {}, {}, {}
    for p in pedais:
        for c in set(p.get("_passa", [])):
            cont_passa[c] = cont_passa.get(c, 0) + 1
        if p.get("_sai"):
            cont_sai[p["_sai"]] = cont_sai.get(p["_sai"], 0) + 1
        if p.get("_chega"):
            cont_chega[p["_chega"]] = cont_chega.get(p["_chega"], 0) + 1

    def opcoes(cont):
        return "".join(f'<option value="{slug_texto(c)}">{html.escape(c)} ({n})</option>'
                       for c, n in sorted(cont.items(), key=lambda x: (-x[1], sem_acento(x[0]))))
    km = sum(p["distance"] for p in pedais) / 1000
    subida = sum(subida_do_pedal(p) for p in pedais)
    horas = sum(p["moving_time"] for p in pedais) / 3600
    resumo = f'{len(pedais)} pedais · {num(km)} km · {num(subida)} m de subida · {num(horas)} h pedalando'
    return (modelo.replace("{{TITULO}}", titulo).replace("{{DESCRICAO}}", html.escape(descricao)).replace("{{URL}}", "https://brotenatrilha.com.br" + endereco_da_lista(ano, anos))
            .replace("{{NAV_ANOS}}", nav_anos).replace("{{RESUMO}}", resumo).replace("{{OPCOES_PASSA}}", opcoes(cont_passa)).replace("{{OPCOES_SAI}}", opcoes(cont_sai)).replace("{{OPCOES_CHEGA}}", opcoes(cont_chega))
            .replace("{{CONTEUDO}}", "\n".join(blocos))
            .replace("{{ATUALIZADO}}", data_longa(datetime.now().strftime("%Y-%m-%d"))))


def pedais_parecidos(p, pedais, excluir, limite=3):
    """Os pedais que mais se parecem com este: cidades em comum, distância, saída e chegada, subida mais dura de mesma categoria.
    [(pedal, cidades em comum)], sem os de `excluir` (ids) e só com os que chegam a um mínimo de semelhança."""
    cidades, nivel = set(p.get("_passa", [])), nivel_da_subida(p)
    pontuados = []
    for o in pedais:
        if o is p or o["id"] in excluir:
            continue
        outras = set(o.get("_passa", []))
        comuns = cidades & outras
        pontos = 3 * len(comuns) / max(len(cidades | outras), 1)
        pontos += 1.5 * (1 - min(1, abs(o["distance"] - p["distance"]) / max(o["distance"], p["distance"], 1)))
        pontos += 1 if nivel and nivel_da_subida(o) == nivel else 0
        pontos += 0.5 if p.get("_sai") and p.get("_sai") == o.get("_sai") else 0
        pontos += 0.5 if p.get("_chega") and p.get("_chega") == o.get("_chega") else 0
        if pontos >= 1.8:
            pontuados.append((pontos, o["start_date_local"], o, sorted(comuns)))
    pontuados.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [(o, comuns) for _, _, o, comuns in pontuados[:limite]]


def bloco_parecidos(p, pedais, excluir):
    """A seção "Pedais parecidos" do fim da página do pedal ('' se nenhum chega ao mínimo)."""
    cartoes = []
    for o, comuns in pedais_parecidos(p, pedais, excluir):
        if comuns:
            motivo = "Também passa por " + ", ".join(comuns[:2])
        elif nivel_da_subida(p) and nivel_da_subida(o) == nivel_da_subida(p):
            motivo = "Subida mais dura da mesma categoria"
        else:
            motivo = "Distância parecida"
        cartoes.append(f'<a href="/pedais/{o["_slug"]}/"><b>{html.escape(titulo_exibido(o))}</b>'
                       f'<span>{data_longa(o["start_date_local"])} · {num(o["distance"] / 1000, 1)} km · {num(subida_do_pedal(o))} m de subida</span>'
                       f'<em>{html.escape(motivo)}</em></a>')
    if not cartoes:
        return ""
    return '<section class="parecidos"><h2>Pedais parecidos</h2><div class="grade-parecidos">' + "".join(cartoes) + "</div></section>"


def exercicio_ld(p, titulo, url):
    """Os dados estruturados do pedal como atividade física (schema.org ExerciseAction): data (sem a hora), distância, tempo e as cidades por onde passa.
    Nada de coordenadas: o começo e o fim perto de casa não aparecem."""
    km, _ = numeros(p)
    seg = int(p["moving_time"])
    duracao_iso = "PT" + (f"{seg // 3600}H" if seg >= 3600 else "") + f"{seg % 3600 // 60}M"
    lugares = [c for c in p.get("_passa", [])[:6] if c]
    dados = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": url, "inLanguage": "pt-BR",
             "mainEntity": {"@type": "ExerciseAction", "name": titulo, "exerciseType": "Cycling", "startTime": p["start_date_local"][:10],
                            "distance": {"@type": "Distance", "name": f"{km:.1f} km"}, "exerciseDuration": duracao_iso}}
    if lugares:
        dados["mainEntity"]["location"] = [{"@type": "Place", "name": c} for c in lugares]
    return dados


NIVEIS = [(1.5, "Leve", 1), (2.8, "Moderado", 2), (99, "Puxado", 3)]
BONUS_DA_CATEGORIA = {"Cat 4": 0.2, "Cat 3": 0.4, "Cat 2": 0.7, "Cat 1": 1.0, "HC": 1.4}


def nivel_do_pedal(p):
    """Leve, Moderado ou Puxado: pela distância, pelo ganho e pela subida mais dura (a nota soma km/50, ganho/800 e um bônus da categoria)."""
    km, _ = numeros(p)
    nota = km / 50 + subida_do_pedal(p) / 800 + max([BONUS_DA_CATEGORIA.get(s["categoria"], 0) for s in p.get("_subidas") or []], default=0)
    return next((nome, barras) for ate, nome, barras in NIVEIS if nota < ate)


def etiqueta_do_nivel(p):
    nome, barras = nivel_do_pedal(p)
    return (f'<span class="nivel nivel-{barras}" title="Pela distância, pelo ganho e pela subida mais dura"><i>' + "".join(
        '<b></b>' if k < barras else '<b class="vazia"></b>' for k in range(3)) + f"</i>{nome}</span>")


ICONES_NUMEROS = {"dist": '<path d="M4 18c4-10 12-2 16-12"/>', "subida": '<path d="M3 19l6-8 4 5 3-4 5 7H3z"/>',
                  "tempo": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/>', "piso": '<path d="M5 20L9 4M19 20L15 4M12 6v2M12 11v2M12 16v2"/>',
                  "subidas": '<path d="M4 20l6-14 4 8 2-3 4 9z"/>'}


def cartoes_de_numeros(p):
    """A faixa de números logo abaixo do vídeo: distância, subida, tempo, piso (se houver) e as subidas (se houver)."""
    km, media = numeros(p)
    cartao = lambda ic, valor, rotulo: (f'<div class="num"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                                       f'stroke-linejoin="round" aria-hidden="true">{ICONES_NUMEROS[ic]}</svg><b>{valor}</b><span>{rotulo}</span></div>')
    h = [cartao("dist", f"{num(km, 1)} km", "distância"), cartao("subida", f"{num(subida_do_pedal(p))} m", "de subida"),
         cartao("tempo", duracao(p["moving_time"]), f"pedalando · {num(media, 1)} km/h")]
    piso = p.get("_piso")
    if piso:
        pct = lambda nome: round(piso.count(nome) / len(piso) * 100)
        terra = pct("Terra")
        h.append(cartao("piso", f'{pct("Asfalto")}%', "asfalto" + (f" · {terra}% terra" if terra else "")))
    subidas = p.get("_subidas") or []
    if subidas:
        com_cat = [s for s in subidas if s["categoria"] != "Sem categoria"]
        dura = max(com_cat, key=lambda s: s["pontos"]) if com_cat else None
        h.append(cartao("subidas", f"{len(subidas)} subida{'s' if len(subidas) > 1 else ''}",
                        (f"{len(com_cat)} com categoria ({dura['categoria']})" if dura else "sem categoria")))
    return "".join(h)


def atalhos_da_pagina(p):
    """Os atalhos fixos para as seções da página (só as que existem)."""
    itens = [("mapa", "Mapa"), ("altimetria", "Altimetria") if p.get("_perfil") else None, ("subidas", "Subidas") if p.get("_subidas") else None,
             ("lugares", "Por onde passa") if p.get("_lugares") else None, ("clima", "Clima")]
    return "".join(f'<a href="#{i}">{t}</a>' for i, t in (x for x in itens if x))


def montar_pagina_pedal(p, mais_novo, mais_velho, modelo, todos=None):
    km, media = numeros(p)
    titulo = titulo_exibido(p)
    v = p.get("_video")
    texto = trecho_descricao(v)
    descricao_meta = (f"{titulo}: {num(km, 1)} km, {num(subida_do_pedal(p))} m de subida e {duracao(p['moving_time'])} de pedal "
                      f"em {data_longa(p['start_date_local'])}. Veja o mapa do percurso e o vídeo.")
    url = f"https://brotenatrilha.com.br/pedais/{p['_slug']}/"
    miniatura = f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg" if v else "https://brotenatrilha.com.br/compartilhar.jpg"
    og = f"https://brotenatrilha.com.br/pedais/compartilhar/{p['id']}.jpg" if p.get("_compartilhar") else miniatura      # a imagem com o mapa, os números e o endereço
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Brote na Trilha", "item": "https://brotenatrilha.com.br/"},
        {"@type": "ListItem", "position": 2, "name": "Pedais", "item": "https://brotenatrilha.com.br/pedais/"},
        {"@type": "ListItem", "position": 3, "name": titulo, "item": url}]}]
    ld.append(exercicio_ld(p, titulo, url))
    if v:
        ld.append({"@context": "https://schema.org", "@type": "VideoObject", "name": v["titulo"],
                   "description": texto or descricao_meta, "thumbnailUrl": [miniatura], "uploadDate": v.get("publicado") or v["data"] + "T00:00:00-03:00",
                   "embedUrl": f"https://www.youtube.com/embed/{v['id']}", "contentUrl": f"https://www.youtube.com/watch?v={v['id']}",
                   "author": AUTOR_DO_VIDEO})
    video = (f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{v["id"]}" title="{html.escape(v["titulo"])}" loading="lazy" '
             'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
             'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>') if v else ""
    nav = []
    if mais_velho:
        nav.append(f'<a class="anterior" href="/pedais/{mais_velho["_slug"]}/"><small>← Pedal anterior</small>{html.escape(titulo_exibido(mais_velho))}</a>')
    if mais_novo:
        nav.append(f'<a class="proximo" href="/pedais/{mais_novo["_slug"]}/"><small>Próximo pedal →</small>{html.escape(titulo_exibido(mais_novo))}</a>')
    nums = (f'<div><dt>Distância</dt><dd>{num(km, 1)} km</dd></div><div><dt>Subida</dt><dd>{num(subida_do_pedal(p))} m</dd></div>'
            f'<div><dt>Tempo</dt><dd>{duracao(p["moving_time"])}</dd></div><div><dt>Média</dt><dd>{num(media, 1)} km/h</dd></div>')
    troca = {"{{TITULO}}": html.escape(titulo), "{{DESCRICAO_META}}": html.escape(descricao_meta), "{{URL}}": url,
             "{{OG_IMAGE}}": og, "{{DATA_LONGA}}": data_longa(p["start_date_local"]), "{{MAPA}}": mapa_do_pedal(p), "{{PERFIL}}": p.get("_perfil", ""),
             "{{PISO}}": bloco_piso(p.get("_piso")), "{{SUBIDAS}}": bloco_subidas(p.get("_subidas")), "{{CREDITO_PISO}}": " Piso: OpenStreetMap." if p.get("_piso") else "",
             "{{NUMEROS}}": nums, "{{CARTOES}}": cartoes_de_numeros(p), "{{NIVEL}}": etiqueta_do_nivel(p), "{{ATALHOS}}": atalhos_da_pagina(p), "{{VIDEO}}": video, "{{TEXTO}}": f"<p class=\"texto\">{html.escape(texto)}</p>" if texto else "",
             "{{CLIMA}}": bloco_clima(p), "{{LUGARES}}": bloco_lugares(p), "{{LINKS}}": botoes(p, extra=" " + bloco_gpx(p)) if p.get("_gpx") else botoes(p), "{{NOTA_GPX}}": NOTA_GPX if p.get("_gpx") and p.get("_cortado") else "",
             "{{NOTA_CORTE}}": "O traçado não mostra o começo nem o fim do percurso. " if p.get("_cortado") else "", "{{CIDADES}}": linha_cidades(p, 99), "{{NAV}}": "".join(nav),
             "{{PARECIDOS}}": bloco_parecidos(p, todos or [], {x["id"] for x in (mais_novo, mais_velho) if x}),
             "{{JSONLD}}": "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + "</script>\n" for x in ld)}
    saida = modelo
    for k, val in troca.items():
        saida = saida.replace(k, val)
    return saida


def bloco_ultimo(p):
    """O 'Último pedal' da página inicial (fica entre os marcadores <!--ULTIMO_PEDAL--> do index.html)."""
    km, media = numeros(p)
    titulo = html.escape(titulo_exibido(p))
    assistir = (f'<a class="botao verde" href="https://www.youtube.com/watch?v={p["_video"]["id"]}" target="_blank" rel="noopener">Assistir no YouTube</a> '
                if p.get("_video") else "")
    return f"""    <div class="ultimo">
      <a class="ultimo-mapa" href="pedais/{p['_slug']}/" aria-label="Ver o pedal {titulo}">{mapa_html(p, "pedais/mapas/")}</a>
      <div class="ultimo-texto">
        <h3><a href="pedais/{p['_slug']}/">{titulo}</a></h3>
        <p class="data">{data_longa(p["start_date_local"])}</p>
        <dl>
          <div><dt>Distância</dt><dd>{num(km, 1)} km</dd></div>
          <div><dt>Subida</dt><dd>{num(subida_do_pedal(p))} m</dd></div>
          <div><dt>Tempo</dt><dd>{duracao(p["moving_time"])}</dd></div>
          <div><dt>Média</dt><dd>{num(media, 1)} km/h</dd></div>
        </dl>
        <p class="links">{assistir}<a class="botao borda" href="pedais/">Ver todos os pedais</a></p>
      </div>
    </div>"""


def injetar_na_home(caminho, bloco):
    if not (caminho and os.path.exists(caminho)):
        return False
    s = open(caminho, encoding="utf-8").read()
    novo = re.sub(r"(<!--ULTIMO_PEDAL-->).*?(<!--/ULTIMO_PEDAL-->)", lambda m: m.group(1) + "\n" + bloco + "\n    " + m.group(2), s, flags=re.S)
    if novo == s:
        return False
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(novo)
    return True


def escrever_sitemap(caminho, pedais):
    hoje = datetime.now().strftime("%Y-%m-%d")
    urls = [("https://brotenatrilha.com.br/", hoje), ("https://brotenatrilha.com.br/pedais/", hoje)] + ESTATICAS
    if os.path.exists(os.path.join("fotos", "index.html")):   # a página de fotos do Instagram só existe depois do robô do Instagram
        urls.append(("https://brotenatrilha.com.br/fotos/", hoje))
    urls += [(f"https://brotenatrilha.com.br/pedais/{a}/", hoje) for a in anos_dos_pedais(pedais)[1:]]
    urls += [(f"https://brotenatrilha.com.br/pedais/{p['_slug']}/", p["start_date_local"][:10]) for p in pedais]
    corpo = "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls)
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + corpo + "</urlset>\n")


FEED_MAXIMO = 30                                     # os pedais mais novos que o feed traz


def escrever_feed(caminho, pedais):
    """Grava pedais/feed.xml (RSS): os pedais mais novos, do mais novo ao mais antigo, cada um com a distância, a subida e o tempo."""
    itens = []
    for p in pedais[:FEED_MAXIMO]:
        video = p.get("_video")
        itens.append({"titulo": titulo_exibido(p), "link": f"https://brotenatrilha.com.br/pedais/{p['_slug']}/", "guid": f"pedal-{p['id']}",
                      "data": (video or {}).get("publicado") or p["start_date_local"][:10],
                      "descricao": f"{data_longa(p['start_date_local'])}: {num(p['distance'] / 1000, 1)} km, {num(subida_do_pedal(p))} m de subida, "
                                   f"{duracao(p['moving_time'])} de pedal."})
    feed_rss.escrever(caminho, "Brote na Trilha: pedais", "https://brotenatrilha.com.br/pedais/",
                      "Os pedais mais novos do canal Brote na Trilha, com o mapa, a altimetria e as subidas de cada um.",
                      "https://brotenatrilha.com.br/pedais/feed.xml", itens)


def escrever_mapa_geral(pedais, base, pasta_gpx, pasta_cache):
    """Grava pedais/mapa/index.html e os fundos de relevo: o mapa com os percursos de todos os pedais juntos (ferramentas/mapa_geral.py)."""
    percursos = [(titulo_exibido(p), f"/pedais/{p['_slug']}/", mapa_geral.reduzir(mapa_geral.pontos_do_gpx(caminho_gpx(pasta_gpx, p["id"]))))
                 for p in pedais if p["_gpx"]]
    percursos = [x for x in percursos if x[2]]
    modelo_mapa = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelo_mapa.tpl"), encoding="utf-8").read()
    km_mapa = sum(p["distance"] for p in pedais if p["_gpx"]) / 1000
    if mapa_geral.escrever(os.path.join(base, "mapa"), percursos, modelo_mapa, f"{len(percursos)} percursos · {num(km_mapa)} km", pasta_cache, baixar_tile):
        print(f"  mapa geral: {len(percursos)} percursos")


def codificar_polilinha(pontos):
    """A linha no formato de polilinha do Google (5 casas decimais): o mesmo que o link do Planejar pedal usa."""
    saida, ultima = [], (0, 0)
    for lat, lon in pontos:
        atual = (round(lat * 1e5), round(lon * 1e5))
        for delta in (atual[0] - ultima[0], atual[1] - ultima[1]):
            delta = ~(delta << 1) if delta < 0 else delta << 1
            while delta >= 0x20:
                saida.append(chr((0x20 | (delta & 0x1F)) + 63))
                delta >>= 5
            saida.append(chr(delta + 63))
        ultima = atual
    return "".join(saida)


def escrever_tracos(pedais, pasta_gpx):
    """ferramentas/tracos_pedais.json: o traçado reduzido de cada pedal (o do mapa geral, sem 1,5 km de cada ponta), para a camada "Pedais do canal" do Planejar pedal."""
    lista = []
    for p in pedais:
        if not p["_gpx"]:
            continue
        pontos = mapa_geral.reduzir(mapa_geral.pontos_do_gpx(caminho_gpx(pasta_gpx, p["id"])))
        if pontos:
            lista.append({"id": str(p["id"]), "t": titulo_exibido(p), "u": p["_slug"], "p": codificar_polilinha(pontos)})
    destino = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tracos_pedais.json")
    texto = json.dumps(lista, ensure_ascii=False, separators=(",", ":"))
    if not os.path.exists(destino) or open(destino, encoding="utf-8").read() != texto:
        with open(destino, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        print(f"  traços dos pedais: {len(lista)} percursos")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teste", help="arquivo JSON com atividades no formato da API do Strava (em vez de buscar)")
    ap.add_argument("--saida", default="pedais/index.html")
    ap.add_argument("--modelo", default=os.path.join(os.path.dirname(__file__), "modelo_pedais.tpl"))
    ap.add_argument("--modelo-pedal", default=os.path.join(os.path.dirname(__file__), "modelo_pedal.tpl"))
    ap.add_argument("--home", default="", help="index.html da página inicial, para atualizar o bloco 'Último pedal'")
    ap.add_argument("--sitemap", default="", help="sitemap.xml a reescrever com as páginas dos pedais")
    ap.add_argument("--completo", action="store_true",
                    help="lê todas as atividades do Strava e refaz tudo (por padrão só as novas; também vale COMPLETO=1)")
    args = ap.parse_args()

    base = os.path.dirname(os.path.abspath(args.saida))
    pasta_mapas = os.path.join(base, "mapas")
    pasta_cache = os.path.join(os.environ.get("TMPDIR", os.environ.get("TEMP", "/tmp")), "tiles_pedais")
    completo = args.completo or bool(args.teste) or os.environ.get("COMPLETO") == "1"
    cache = {} if completo else carregar_cache_pedais()
    guardados = cache.get("pedais", {})
    if guardados and any(not os.path.exists(os.path.join(pasta_mapas, f"{n}.webp")) for n, r in guardados.items() if not r.get("sem_video")):
        print("  falta algum mapa de pedal: lendo todas as atividades de novo")   # sem o traçado não dá para refazê-lo
        guardados = {}
    if args.teste:
        atividades = json.load(open(args.teste, encoding="utf-8"))
    elif not entrar_no_strava():
        print("Sem as credenciais do Strava (STRAVA_*): nada a fazer.")
        return 0
    elif guardados:
        atividades = listar_atividades(max(0, cache.get("ultima", 0) - MARGEM_DIAS * 86400))
        lidas = {str(a["id"]) for a in atividades}
        for numero, registro in guardados.items():
            if registro.get("pendente") and numero not in lidas:   # lugares ou clima incompletos: lê só essa atividade de novo
                try:
                    atividades.append(atividade_por_numero(numero))
                except Exception as erro:
                    print("  não consegui reler a atividade", numero, "-", erro)
        print(f"  strava: {len(atividades)} atividades lidas (só as novas e as pendentes); {len(guardados)} pedais vêm do cache")
    else:
        atividades = listar_atividades()
        print(f"  strava: {len(atividades)} atividades lidas (todas)")
    antigos = [r for n, r in guardados.items() if n not in {str(a["id"]) for a in atividades}]   # os que não foram relidos
    caminho_ajustes = os.path.join(os.path.dirname(__file__), "ajustes_pedais.json")
    ajustes = json.load(open(caminho_ajustes, encoding="utf-8")) if os.path.exists(caminho_ajustes) else {}
    desde = ajustes.get("_desde", "")                  # pedais antes desta data (AAAA-MM-DD) não aparecem
    ocultar = {str(i) for i in ajustes.get("_ocultar", [])}   # números de atividades do Strava que não devem aparecer
    videos = videos_do_canal()
    com_video = set(atividades_dos_videos(videos))   # pedais que o canal linkou na descrição de algum vídeo
    pedais = [a for a in atividades
              if (PREFIXO.match(a.get("name", "")) or str(a["id"]) in com_video)
              and a.get("sport_type", a.get("type")) in ("Ride", "GravelRide", "MountainBikeRide", "EBikeRide")
              and a["start_date_local"][:10] >= desde and str(a["id"]) not in ocultar]

    # O que depende do traçado (mapa, cidades, bairros) só se calcula para os pedais lidos agora; os outros vêm do cache
    orcamento = {"consultas": int(os.environ.get("ORCAMENTO_LUGARES", "450")), "falhas": 0}
    trajetos = {}                                       # o traçado completo de cada pedal lido agora (só na memória, para o clima)
    for p in pedais:
        poli = (p.get("map") or {}).get("summary_polyline") or ""
        trajetos[p["id"]] = decodificar(poli)
        p["_cortado"] = perto_de_casa(trajetos[p["id"]])   # só esses têm começo e fim cortados
        p["_svg"] = svg_do_tracado(poli)
        p["_mapa"] = None
        pontos = cortar_pontas(trajetos[p["id"]])
        if Image is not None and len(pontos) >= 5:
            try:
                p["_mapa"] = gerar_mapa(p["id"], pontos, pasta_mapas, pasta_cache)
            except Exception as erro:               # sem mapa de fundo, o cartão mostra só o traçado
                print("  sem mapa de fundo:", p["name"], "-", erro)
        p["_sai"], p["_chega"], p["_passa"] = cidades_do_percurso(trajetos[p["id"]])   # traçado completo, só para isso
        orcamento["incompleto"] = False
        p["_lugares"] = lugares_do_percurso(trajetos[p["id"]], orcamento, p.get("distance"))   # bairros e localidades (a cada rodada vai completando o que falta)
        p["_incompleto"] = orcamento["incompleto"]
    salvar_cache_lugares()
    for registro in antigos:
        p = pedal_do_registro(registro)
        if p["start_date_local"][:10] >= desde and str(p["id"]) not in ocultar:
            pedais.append(p)
    pedais.sort(key=lambda a: a["start_date_local"], reverse=True)
    casar_videos(pedais, videos, {k: v for k, v in ajustes.items() if not k.startswith("_")})
    sem_video = [p for p in pedais if not p["_video"]]     # só vão para o site os pedais que têm vídeo no canal
    pedais = [p for p in pedais if p["_video"]]
    for p in sem_video:
        print("  fora do site (sem vídeo):", p["start_date_local"][:10], p["name"])
    usados = set()
    for p in pedais:
        p["_slug"] = slug_do_pedal(p)
        if p["_slug"] in usados:
            p["_slug"] += f"-{p['id']}"
        usados.add(p["_slug"])
    print(f"  cidades: {sum(1 for p in pedais if p['_sai'])} pedais com cidade de saída; "
          f"{len({c for p in pedais for c in p['_passa']})} cidades no total")
    print(f"  lugares: {sum(1 for p in pedais if p['_lugares'])} pedais com lista; consultas feitas nesta rodada: "
          f"{int(os.environ.get('ORCAMENTO_LUGARES', '450')) - orcamento['consultas']}; falhas seguidas: {orcamento['falhas']}")
    pasta_capas = os.path.join(base, "capas")
    for p in pedais:                                    # a capa do vídeo (a imagem dos cartões da lista)
        p["_capa"] = baixar_capa(p["_video"], pasta_capas, completo or capa_recente(p["_video"]))
    if os.path.isdir(pasta_capas):
        atuais_capas = {f"{p['_video']['id']}.webp" for p in pedais}
        for nome in os.listdir(pasta_capas):
            if nome.endswith(".webp") and nome not in atuais_capas:
                os.remove(os.path.join(pasta_capas, nome))
                print("  capa removida:", nome)
    print(f"  capas: {sum(1 for p in pedais if p['_capa'])} de {len(pedais)} pedais com a capa do vídeo")
    pasta_gpx = os.path.join(base, "gpx")
    for p in pedais:                                    # arquivo GPX para baixar (só busca no Strava o que falta ou é de antes da correção pelo relevo)
        p["_gpx"] = gerar_gpx(p, pasta_gpx, pasta_cache)
    if os.path.isdir(pasta_gpx):
        atuais_gpx = {f"{p['id']}.gpx" for p in pedais}
        for nome in os.listdir(pasta_gpx):
            if nome.endswith(".gpx") and nome not in atuais_gpx:
                os.remove(os.path.join(pasta_gpx, nome))
                print("  GPX removido:", nome)
    print(f"  gpx: {sum(1 for p in pedais if p['_gpx'])} de {len(pedais)} pedais com GPX para baixar")
    for p in pedais:                                    # subidas e perfil de altimetria, lidos do GPX (que já está sem o começo e o fim)
        p["_subidas"] = subidas_do_perfil(ler_perfil_do_gpx(caminho_gpx(pasta_gpx, p["id"]))) if p["_gpx"] else []
        p["_perfil"] = perfil_svg(caminho_gpx(pasta_gpx, p["id"]), p["_subidas"]) if p["_gpx"] else ""
    print(f"  subidas: {sum(len(p['_subidas']) for p in pedais)} em {sum(1 for p in pedais if p['_subidas'])} pedais")
    orcamento_piso = {"telas": int(os.environ.get("ORCAMENTO_PISO", "30"))}
    pasta_piso = os.environ.get("PASTA_PISO") or os.path.join(os.environ.get("TMPDIR", os.environ.get("TEMP", "/tmp")), "piso_pedais")
    for p in pedais:                                    # o piso a cada 200 m (OpenStreetMap); o que faltar fica para a próxima rodada
        p["_piso"] = piso_do_pedal(p, caminho_gpx(pasta_gpx, p["id"]), pasta_piso, orcamento_piso) if p["_gpx"] else None
    salvar_cache_piso()
    print(f"  piso: {sum(1 for p in pedais if p['_piso'])} de {len(pedais)} pedais; telas baixadas nesta rodada: "
          f"{int(os.environ.get('ORCAMENTO_PISO', '30')) - orcamento_piso['telas']}")
    print(f"  perfil: {sum(1 for p in pedais if p['_perfil'])} de {len(pedais)} pedais com o gráfico de altimetria")
    cache_clima = carregar_cache_clima()
    for p in pedais:                                    # temperatura e vento no começo e no fim
        p["_clima"] = clima_do_pedal(p, trajetos.get(p["id"], []), cache_clima)   # dos pedais do cache, o clima já está no cache do clima
    salvar_cache_clima()
    print(f"  clima: {sum(1 for p in pedais if p['_clima'])} de {len(pedais)} pedais com temperatura e vento")
    if os.path.isdir(pasta_mapas):                      # tira os mapas de pedais que saíram da página
        atuais = {f"{p['id']}.webp" for p in pedais}
        for nome in os.listdir(pasta_mapas):
            if nome.endswith(".webp") and nome not in atuais:
                os.remove(os.path.join(pasta_mapas, nome))
                print("  mapa removido:", nome)
    pasta_compartilhar = os.path.join(base, "compartilhar")
    logo = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logo.png")).convert("RGBA") if Image is not None else None
    arq_assinaturas = os.path.join(pasta_compartilhar, "assinaturas.json")
    assinaturas = json.load(open(arq_assinaturas, encoding="utf-8")) if os.path.exists(arq_assinaturas) else {}
    for p in pedais:                                    # a imagem de compartilhamento (WhatsApp, redes): só se refaz quando o título ou os números mudam
        p["_compartilhar"] = False
        if Image is not None:
            try:
                p["_compartilhar"] = gerar_compartilhar(p, pasta_compartilhar, pasta_gpx, pasta_cache, logo, assinaturas)
            except Exception as erro:
                print("  sem imagem de compartilhamento:", p["name"], "-", erro)
    if os.path.isdir(pasta_compartilhar) or assinaturas:
        os.makedirs(pasta_compartilhar, exist_ok=True)
        atuais_imagens = {f"{p['id']}.jpg" for p in pedais if p["_compartilhar"]}
        for nome in os.listdir(pasta_compartilhar):
            if nome.endswith(".jpg") and nome not in atuais_imagens:
                os.remove(os.path.join(pasta_compartilhar, nome))
                print("  imagem de compartilhamento removida:", nome)
        assinaturas = {k: v for k, v in assinaturas.items() if f"{k}.jpg" in atuais_imagens}
        with open(arq_assinaturas, "w", encoding="utf-8", newline="\n") as f:
            json.dump(assinaturas, f, ensure_ascii=False, indent=0, sort_keys=True)
    print(f"  compartilhamento: {sum(1 for p in pedais if p['_compartilhar'])} de {len(pedais)} pedais com imagem própria")
    print(f"  começo e fim cortados em {sum(1 for p in pedais if p['_cortado'])} de {len(pedais)} pedais (os que saem ou chegam perto de casa)")
    print(f"{len(pedais)} pedais; {sum(1 for p in pedais if p['_video'])} com vídeo; "
          f"{sum(1 for p in pedais if p['_mapa'] or p['_svg'])} com mapa")

    if not args.teste:
        guardar_cache_pedais(pedais, atividades, cache.get("ultima", 0), sem_video)
    definir_cidades_com_pagina(pedais)
    modelo = open(args.modelo, encoding="utf-8").read()
    modelo_pedal = open(args.modelo_pedal, encoding="utf-8").read()
    os.makedirs(base, exist_ok=True)
    with open(args.saida, "w", encoding="utf-8", newline="\n") as f:
        f.write(montar_pagina(pedais, modelo, anos_dos_pedais(pedais)[0]))
    for ano in anos_dos_pedais(pedais)[1:]:
        os.makedirs(os.path.join(base, ano), exist_ok=True)
        with open(os.path.join(base, ano, "index.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(montar_pagina(pedais, modelo, ano))
    for i, p in enumerate(pedais):                      # uma página para cada pedal
        pasta = os.path.join(base, p["_slug"])
        os.makedirs(pasta, exist_ok=True)
        mais_novo = pedais[i - 1] if i > 0 else None
        mais_velho = pedais[i + 1] if i + 1 < len(pedais) else None
        with open(os.path.join(pasta, "index.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(montar_pagina_pedal(p, mais_novo, mais_velho, modelo_pedal, pedais))
    slugs = {p["_slug"] for p in pedais}                # apaga as páginas de pedais que saíram
    arquivo_redirects = os.path.join(os.path.dirname(os.path.abspath(base)), "_redirects")
    redirecionamentos = enderecos_antigos(arquivo_redirects, base, pedais)
    for p in pedais:                                    # o endereço de antes (nome do Strava) vira um redirecionamento para o de agora
        antigo = slug_antigo(p)
        if antigo != p["_slug"] and antigo not in slugs:
            pasta = os.path.join(base, antigo)
            os.makedirs(pasta, exist_ok=True)
            with open(os.path.join(pasta, "index.html"), "w", encoding="utf-8", newline="\n") as f:
                f.write(pagina_de_redirecionamento(p))   # reserva, caso o 301 do _redirects não valha
            slugs.add(antigo)
            redirecionamentos[antigo] = p["_slug"]
    if pedais:
        escrever_redirecionamentos(arquivo_redirects, redirecionamentos.items())
    slugs.update(anos_dos_pedais(pedais)[1:])           # as listas dos anos anteriores (/pedais/2025/) também ficam
    limpar_paginas_antigas(base, slugs)
    if pedais:
        escrever_feed(os.path.join(base, "feed.xml"), pedais)
        escrever_mapa_geral(pedais, base, pasta_gpx, pasta_cache)
        escrever_tracos(pedais, pasta_gpx)
    if pedais and injetar_na_home(args.home, bloco_ultimo(pedais[0])):
        print("  home: último pedal atualizado ->", titulo_exibido(pedais[0]))
    if args.sitemap and pedais:
        escrever_sitemap(args.sitemap, pedais)
    return 0


if __name__ == "__main__":
    sys.exit(main())
