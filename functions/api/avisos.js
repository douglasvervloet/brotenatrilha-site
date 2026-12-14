// Aviso de vídeo novo (/api/avisos). O botão da página inicial manda aqui a "inscrição" que o navegador cria para receber
// notificações: POST guarda, DELETE apaga. Fica só o endereço de entrega do navegador e as duas chaves dele (sem nome, e-mail
// ou endereço IP). Quem envia os avisos é o robô ferramentas/avisar_video.py, que lê a tabela "avisos" do D1.

import { passouDoLimite } from "./contagem.js";

const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$/;
// só os serviços de notificação dos navegadores (Chrome, Firefox, Safari, Edge)
const SERVICOS = /^https:\/\/(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)\//;
const MAXIMO = 20000;                                   // teto da tabela, contra abuso

function resposta(status, corpo) {
  return new Response(corpo ? JSON.stringify(corpo) : null, {
    status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

async function lerInscricao(request) {
  try {
    const d = await request.json();
    const endpoint = String(d.endpoint || "");
    const p256dh = String((d.keys && d.keys.p256dh) || "");
    const auth = String((d.keys && d.keys.auth) || "");
    if (!SERVICOS.test(endpoint) || endpoint.length > 1000) return null;
    return { endpoint, p256dh: p256dh.slice(0, 200), auth: auth.slice(0, 100) };
  } catch { return null; }
}

async function criarTabela(db) {
  await db.prepare("CREATE TABLE IF NOT EXISTS avisos (endpoint TEXT PRIMARY KEY, p256dh TEXT NOT NULL, auth TEXT NOT NULL, criado TEXT NOT NULL)").run();
}

async function conferir(request, env) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return resposta(403);
  if (await passouDoLimite(env, request, "avisos", 10)) return resposta(429);
  return null;
}

export async function onRequestPost({ request, env }) {
  const barrado = await conferir(request, env);
  if (barrado) return barrado;
  const i = await lerInscricao(request);
  if (!i || !i.p256dh || !i.auth) return resposta(400, { erro: "inscrição inválida" });
  await criarTabela(env.DB);
  const total = await env.DB.prepare("SELECT COUNT(*) AS n FROM avisos").first("n");
  if (total >= MAXIMO) return resposta(503, { erro: "lista cheia" });
  await env.DB.prepare("INSERT INTO avisos (endpoint, p256dh, auth, criado) VALUES (?, ?, ?, ?) "
    + "ON CONFLICT(endpoint) DO UPDATE SET p256dh = excluded.p256dh, auth = excluded.auth")
    .bind(i.endpoint, i.p256dh, i.auth, new Date().toISOString()).run();
  return resposta(204);
}

export async function onRequestDelete({ request, env }) {
  const barrado = await conferir(request, env);
  if (barrado) return barrado;
  const i = await lerInscricao(request);
  if (!i) return resposta(400, { erro: "inscrição inválida" });
  await criarTabela(env.DB);
  await env.DB.prepare("DELETE FROM avisos WHERE endpoint = ?").bind(i.endpoint).run();
  return resposta(204);
}
