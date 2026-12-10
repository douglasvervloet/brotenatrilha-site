// Mini formulário "Testou no seu aparelho?" das páginas de mapas (mapas/igpsport-v1/ e -v3/).
// POST /api/relato (JSON {aparelho, firmware, resultado, comentario, t}): confere o Turnstile e o limite por endereço e guarda no D1 ("relatos").
// Não pede nome nem e-mail. As respostas chegam por e-mail (.github/agenda/avisos.js).
// Para ler: painel da Cloudflare → D1 → brotenatrilha → Console:  SELECT * FROM relatos ORDER BY quando DESC LIMIT 50;

import { passouDoLimite, turnstileOk } from "./contagem.js";

const APARELHOS = ["iGS630S", "iGS630", "BSC300T", "BSC300", "BiNavi", "BiNavi Air", "iGS800", "BSC500"];
const RESULTADOS = ["funcionou", "com problema", "não funcionou"];
const MAIOR_COMENTARIO = 500, MAIOR_FIRMWARE = 30;
const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$|^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

function resposta(dados, status = 200) {
  return new Response(JSON.stringify(dados), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

function limpar(texto, maximo) {
  return String(texto || "").trim().slice(0, maximo);
}

export async function criarTabelaRelatos(db) {      // usada também por .github/agenda/avisos.js
  await db.prepare("CREATE TABLE IF NOT EXISTS relatos (id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, aparelho TEXT NOT NULL, resultado TEXT NOT NULL, comentario TEXT)").run();
  try { await db.prepare("ALTER TABLE relatos ADD COLUMN firmware TEXT").run(); } catch { /* a coluna, que veio depois da tabela, já existe */ }
}

export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return resposta({ erro: "origem não aceita" }, 403);
  if (await passouDoLimite(env, request, "relato", 5)) return resposta({ erro: "muitos envios seguidos: espere um minuto" }, 429);
  let pedido;
  try { pedido = await request.json(); } catch { pedido = null; }
  if (!pedido || !APARELHOS.includes(pedido.aparelho) || !RESULTADOS.includes(pedido.resultado)) return resposta({ erro: "escolha o aparelho e o resultado" }, 400);
  if (!(await turnstileOk(env, request, String(pedido.t || "")))) return resposta({ erro: "a verificação do navegador falhou" }, 403);

  await criarTabelaRelatos(env.DB);
  await env.DB.prepare("INSERT INTO relatos (quando, aparelho, firmware, resultado, comentario) VALUES (?, ?, ?, ?, ?)")
    .bind(new Date().toISOString(), pedido.aparelho, limpar(pedido.firmware, MAIOR_FIRMWARE), pedido.resultado, limpar(pedido.comentario, MAIOR_COMENTARIO)).run();
  return resposta({ ok: true });
}
