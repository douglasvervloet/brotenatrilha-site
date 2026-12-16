// Download dos mapas para GPS (mapas/igpsport-v1/, -v2/, -v3/), protegido contra robôs.
// POST /api/mapa (JSON {arquivo, t} ou {arquivos: [...], t} para os estados marcados): confere o Turnstile e o limite por endereço, conta o download no D1 ("downloads")
// e devolve um link assinado /mapa/<arquivo>?e=<expira>&s=<assinatura>, que vale por algumas horas (functions/mapa/[arquivo].js
// entrega o arquivo do R2, com retomada). O arquivo fica no R2 numa pasta de nome aleatório, que nunca aparece no site.
// Os mapas do V3 ficam no R2 como v3-BR2400....map: o V1 e o V3 de um estado têm o mesmo nome de arquivo.
// A assinatura usa uma chave derivada do segredo TURNSTILE_SECRET (o mesmo do link curto): não precisa de segredo novo.
// Vínculos do projeto do Pages: DB (D1 "brotenatrilha") e DADOS (R2 "brotenatrilha-dados").

import { ehDoDono } from "./contagem.js";

const VALIDADE = 6 * 3600;                    // segundos que o link assinado vale (dá para retomar um download lento)
const POR_MINUTO = 5, POR_HORA = 10;          // pedidos de link por endereço (uma lista de estados conta como um)
const MAX_LISTA = 27;                         // estados numa lista
export const NOME_VALIDO = /^[A-Za-z0-9_-]{6,60}\.(map|zip)$/;   // um mapa (.map) ou um pacote de mapas por estado (.zip)
const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$|^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

function resposta(dados, status = 200) {
  return new Response(JSON.stringify(dados), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

async function hex256(texto) {                // SHA-256 em hexadecimal
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(texto));
  return Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, "0")).join("");
}

// Limite de links por endereço, por minuto e por hora (o endereço fica embaralhado e só pelo tempo da janela)
async function passouDoLimite(env, request) {
  const agora = Date.now(), minuto = Math.floor(agora / 60000), hora = Math.floor(agora / 3600000);
  const ip = (await hex256(request.headers.get("CF-Connecting-IP") || "?")).slice(0, 24);
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS limites_mapa (chave TEXT PRIMARY KEY, n INTEGER NOT NULL, hora INTEGER NOT NULL)").run();
  const somar = (chave) => env.DB.prepare("INSERT INTO limites_mapa (chave, n, hora) VALUES (?, 1, ?) ON CONFLICT(chave) DO UPDATE SET n = n + 1 RETURNING n")
    .bind(chave, hora).first("n");
  const [nMinuto, nHora] = await Promise.all([somar("m:" + ip + ":" + minuto), somar("h:" + ip + ":" + hora)]);
  if (Math.random() < 0.05) await env.DB.prepare("DELETE FROM limites_mapa WHERE hora < ?").bind(hora - 1).run();
  return nMinuto > POR_MINUTO || nHora > POR_HORA;
}

// Turnstile (o verificador invisível do Cloudflare): sem passe válido, não sai link
async function turnstileOk(env, request, passe) {
  if (!passe) return false;
  const corpo = new FormData();
  corpo.append("secret", env.TURNSTILE_SECRET); corpo.append("response", passe);
  corpo.append("remoteip", request.headers.get("CF-Connecting-IP") || "");
  try {
    const r = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body: corpo });
    return !!(await r.json()).success;
  } catch { return false; }
}

// Assinatura HMAC-SHA256 de "arquivo|expira", com chave derivada do segredo do Turnstile (a mesma conta em [arquivo].js)
export async function assinar(env, arquivo, expira) {
  const chave = await crypto.subtle.importKey("raw", new TextEncoder().encode("mapas:" + env.TURNSTILE_SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", chave, new TextEncoder().encode(arquivo + "|" + expira));
  return Array.from(new Uint8Array(sig).slice(0, 16), (b) => b.toString(16).padStart(2, "0")).join("");
}

// Acha o arquivo no R2 pela pasta escondida: mapas/igpsport/<pasta aleatória>/<arquivo>
export async function chaveNoR2(env, arquivo) {
  let cursor;
  do {
    const lista = await env.DADOS.list({ prefix: "mapas/igpsport/", cursor });
    const achado = lista.objects.find((o) => o.key.split("/").length === 4 && o.key.endsWith("/" + arquivo));
    if (achado) return achado.key;
    cursor = lista.truncated ? lista.cursor : undefined;
  } while (cursor);
  return null;
}

// Acha vários arquivos de uma vez (uma listagem do R2 só): devolve os que não estão lá
async function faltandoNoR2(env, arquivos) {
  const achados = new Set();
  let cursor;
  do {
    const lista = await env.DADOS.list({ prefix: "mapas/igpsport/", cursor });
    lista.objects.forEach((o) => { if (o.key.split("/").length === 4) achados.add(o.key.split("/")[3]); });
    cursor = lista.truncated ? lista.cursor : undefined;
  } while (cursor);
  return arquivos.filter((a) => !achados.has(a));
}

// Aceita {arquivo} (um mapa, devolve {url}) ou {arquivos: [...]} (os estados marcados na página, devolve {urls}).
// Uma lista conta como um pedido só no limite por endereço.
export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return resposta({ erro: "origem não aceita" }, 403);
  if (!env.TURNSTILE_SECRET) return resposta({ erro: "download indisponível" }, 503);
  let dados;
  try { dados = await request.json(); } catch { return resposta({ erro: "pedido inválido" }, 400); }
  const varios = Array.isArray(dados.arquivos);
  const arquivos = [...new Set(varios ? dados.arquivos.map(String) : [String(dados.arquivo || "")])];
  if (!arquivos.length || arquivos.length > MAX_LISTA || !arquivos.every((a) => NOME_VALIDO.test(a)))
    return resposta({ erro: "arquivo inválido" }, 400);
  if (await passouDoLimite(env, request)) return resposta({ erro: "muitos downloads seguidos: tente daqui a uma hora" }, 429);
  if (!(await turnstileOk(env, request, String(dados.t || "")))) return resposta({ erro: "verificação falhou: recarregue a página" }, 403);
  if ((await faltandoNoR2(env, arquivos)).length) return resposta({ erro: "arquivo não encontrado" }, 404);

  // conta o download de cada arquivo (só o nome do arquivo e o total; nada de quem baixou); os do dono do site não contam
  if (!ehDoDono(request)) {
    await env.DB.prepare("CREATE TABLE IF NOT EXISTS downloads (arquivo TEXT PRIMARY KEY, n INTEGER NOT NULL)").run();
    const contar = env.DB.prepare("INSERT INTO downloads (arquivo, n) VALUES (?, 1) ON CONFLICT(arquivo) DO UPDATE SET n = n + 1");
    await env.DB.batch(arquivos.map((a) => contar.bind(a)));
  }

  const expira = Math.floor(Date.now() / 1000) + VALIDADE;
  const urls = await Promise.all(arquivos.map(async (a) => "/mapa/" + a + "?e=" + expira + "&s=" + (await assinar(env, a, expira))));
  return resposta(varios ? { urls } : { url: urls[0] });
}
