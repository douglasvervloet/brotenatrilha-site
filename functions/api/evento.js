// Contador de eventos do site (/api/evento), no lugar do GoatCounter: downloads de mapa, botões do Planejar pedal e
// "Compartilhar" dos pedais. POST com o nome do evento no corpo (texto puro, via navigator.sendBeacon) soma 1 no dia.
// Vai só o nome do evento: nada de rota, texto digitado, lugar ou quem clicou. GET devolve os totais (30 dias e geral).

import { passouDoLimite } from "./contagem.js";

const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$/;
// nomes aceitos: os que o site manda hoje (ex.: "download-BR0000.img", "uso/planejar-pedal/exemplo", "uso/pedal/compartilhar")
const NOME_VALIDO = /^(download-[A-Za-z0-9._-]{1,60}|uso\/[a-z0-9/-]{1,60})$/;

async function criarTabela(db) {
  await db.prepare("CREATE TABLE IF NOT EXISTS eventos (nome TEXT NOT NULL, dia TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (nome, dia))").run();
}

export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return new Response(null, { status: 403 });
  if (await passouDoLimite(env, request, "evento", 30)) return new Response(null, { status: 429 });
  const nome = (await request.text()).trim();
  if (!NOME_VALIDO.test(nome)) return new Response(null, { status: 400 });
  const dia = new Date().toISOString().slice(0, 10);
  await criarTabela(env.DB);
  await env.DB.prepare("INSERT INTO eventos (nome, dia, n) VALUES (?, ?, 1) ON CONFLICT(nome, dia) DO UPDATE SET n = n + 1")
    .bind(nome, dia).run();
  return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
}

export async function onRequestGet({ env }) {
  await criarTabela(env.DB);
  const desde = new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10);
  const { results } = await env.DB.prepare(
    "SELECT nome, SUM(CASE WHEN dia >= ? THEN n ELSE 0 END) AS ultimos_30_dias, SUM(n) AS total FROM eventos GROUP BY nome ORDER BY total DESC"
  ).bind(desde).all();
  return new Response(JSON.stringify(results, null, 1), {
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" },
  });
}
