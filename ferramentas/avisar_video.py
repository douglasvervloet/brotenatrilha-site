"""Aviso de vídeo novo: confere o feed do canal no YouTube e, se saiu vídeo novo, manda uma notificação para quem ligou o
aviso na página inicial (tabela "avisos" do D1, preenchida por functions/api/avisos.js). Roda no GitHub Actions
(.github/workflows/aviso-video.yml), com a partida dada pela agenda dos robôs.

    python3 ferramentas/avisar_video.py            # avisa só se houver vídeo novo
    python3 ferramentas/avisar_video.py --teste    # manda o último vídeo de novo, para testar

Precisa de: VAPID_PRIVADA (segredo do GitHub, a chave privada do aviso), CLOUDFLARE_API_TOKEN e CLOUDFLARE_ACCOUNT_ID (para o
wrangler ler o D1) e do pacote pywebpush. O último vídeo avisado fica na tabela "avisos_estado" do D1.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

CANAL = "UC2uS9f0ACz0LZC7HwZWVBPQ"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CANAL}"
CONTATO = "mailto:contato@brotenatrilha.com.br"     # o e-mail público do site, exigido pelos serviços de notificação
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def com_novas_tentativas(funcao, vezes=3, espera=30):
    """Repete a função quando ela falha: YouTube, npm e Cloudflare às vezes ficam fora por alguns segundos."""
    for tentativa in range(1, vezes + 1):
        try:
            return funcao()
        except Exception as erro:
            if tentativa == vezes:
                raise
            print(f"tentativa {tentativa} falhou ({str(erro)[-200:]}); nova tentativa em {espera} s", flush=True)
            time.sleep(espera)


def sql(comando):
    """Roda um comando no D1 do site e devolve as linhas (todos os comandos daqui podem ser repetidos sem efeito dobrado)."""
    return com_novas_tentativas(lambda: rodar_sql(comando))


def rodar_sql(comando):
    r = subprocess.run(["npx", "--yes", "wrangler@4", "d1", "execute", "brotenatrilha", "--remote", "--json", "--command", comando],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("o D1 recusou o comando: " + (r.stderr or r.stdout)[-500:])
    return json.loads(r.stdout)[0].get("results", [])


def texto_sql(valor):
    return "'" + valor.replace("'", "''") + "'"


def videos_do_feed():
    """Os vídeos do canal, do mais novo para o mais velho (sem os Shorts)."""
    with urllib.request.urlopen(FEED, timeout=30) as r:
        raiz = ET.fromstring(r.read())
    videos = []
    for e in raiz.findall("a:entry", NS):
        link = e.find("a:link", NS).get("href", "")
        if "/shorts/" in link:
            continue
        vid = e.find("yt:videoId", NS).text
        if not re.fullmatch(r"[\w-]{11}", vid or ""):
            continue
        videos.append({"id": vid, "titulo": e.find("a:title", NS).text or "",
                       "publicado": datetime.fromisoformat(e.find("a:published", NS).text)})
    return videos


def capa(vid):
    """A capa do vídeo em 16:9, sem as faixas pretas da hqdefault: a maxres (1280x720) quando existe, senão a mqdefault (320x180)."""
    alta = f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg"
    try:
        urllib.request.urlopen(urllib.request.Request(alta, method="HEAD"), timeout=15)
        return alta
    except Exception:
        return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"


def enviar(video, chave_privada):
    from pywebpush import WebPushException, webpush

    inscritos = sql("SELECT endpoint, p256dh, auth FROM avisos")
    dados = json.dumps({
        "titulo": "Vídeo novo no Brote na Trilha",
        "texto": video["titulo"],
        "imagem": capa(video["id"]),
        "url": f"https://www.youtube.com/watch?v={video['id']}",
        "tag": "video-" + video["id"],
    })
    enviados, vencidos = 0, []
    for i in inscritos:
        try:
            webpush({"endpoint": i["endpoint"], "keys": {"p256dh": i["p256dh"], "auth": i["auth"]}}, dados,
                    vapid_private_key=chave_privada, vapid_claims={"sub": CONTATO}, ttl=24 * 3600)
            enviados += 1
        except WebPushException as erro:
            status = getattr(erro.response, "status_code", None)
            if status in (404, 410):          # a pessoa desligou o aviso no navegador ou desinstalou: sai da lista
                vencidos.append(i["endpoint"])
            else:
                print(f"falhou um envio ({status})")
    for endpoint in vencidos:
        sql(f"DELETE FROM avisos WHERE endpoint = {texto_sql(endpoint)}")
    print(f"aviso de {video['id']}: {enviados} enviado(s), {len(vencidos)} inscrição(ões) vencida(s) apagada(s), {len(inscritos)} na lista")


def main():
    teste = "--teste" in sys.argv
    chave = os.environ.get("VAPID_PRIVADA", "").strip()
    if not chave:
        print("::notice::Sem o segredo VAPID_PRIVADA: o aviso de vídeo novo está desligado.")
        return
    sql("CREATE TABLE IF NOT EXISTS avisos (endpoint TEXT PRIMARY KEY, p256dh TEXT NOT NULL, auth TEXT NOT NULL, criado TEXT NOT NULL)")
    sql("CREATE TABLE IF NOT EXISTS avisos_estado (chave TEXT PRIMARY KEY, valor TEXT NOT NULL)")

    videos = com_novas_tentativas(videos_do_feed)
    if not videos:
        print("feed sem vídeos")
        return
    mais_novo = videos[0]
    linhas = sql("SELECT valor FROM avisos_estado WHERE chave = 'ultimo_video'")
    ultimo = linhas[0]["valor"] if linhas else None

    if teste:
        print(f"teste: avisando o último vídeo ({mais_novo['id']})")
        enviar(mais_novo, chave)
        return
    if mais_novo["id"] == ultimo:
        print("nenhum vídeo novo")
        return
    # guarda antes de enviar: se o envio cair no meio, ninguém recebe o mesmo aviso duas vezes
    sql(f"INSERT INTO avisos_estado (chave, valor) VALUES ('ultimo_video', {texto_sql(mais_novo['id'])}) "
        "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor")
    if ultimo is None:
        print(f"primeira vez: {mais_novo['id']} fica como já avisado")
        return
    if datetime.now(timezone.utc) - mais_novo["publicado"] > timedelta(days=3):
        print(f"{mais_novo['id']} é de mais de 3 dias atrás: não avisa")
        return
    enviar(mais_novo, chave)


if __name__ == "__main__":
    main()
