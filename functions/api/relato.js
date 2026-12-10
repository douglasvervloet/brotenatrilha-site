// Mini formulário "Testou no seu aparelho?" das páginas de mapas (mapas/igpsport-v1/ e -v3/).
// POST /api/relato (JSON {aparelho, resultado, comentario, t}): confere o Turnstile e o limite por endereço e guarda no D1 ("relatos").
// Não pede nome nem e-mail. As respostas chegam por e-mail (.github/agenda/avisos.js).
// Para ler: painel da Cloudflare → D1 → brotenatrilha → Console:  SELECT * FROM relatos ORDER BY quando DESC LIMIT 50;

import { passouDoLimite, turnstileOk } from "./contagem.js";

export const TABELA_RELATOS = "CREATE TABLE IF NOT EXISTS relatos (id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, aparelho TEXT NOT NULL, resultado TEXT NOT NULL, comentario TEXT)";
const APARELHOS = ["iGS630S", "iGS630", "BSC300T", "BSC300", "BiNavi", "BiNavi Air", "iGS800", "BSC500"];
const RESULTADOS = ["funcionou", "com problema", "não funcionou"];
const MAIOR_COMENTARIO = 500;
const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$|^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

function resposta(dados, status = 200) {
  return new Response(JSON.stringify(dados), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return resposta({ erro: "origem não aceita" }, 403);
  if (await passouDoLimite(env, request, "relato", 5)) return resposta({ erro: "muitos envios seguidos: espere um minuto" }, 429);
  let pedido;
  try { pedido = await request.json(); } catch { pedido = null; }
  if (!pedido || !APARELHOS.includes(pedido.aparelho) || !RESULTADOS.includes(pedido.resultado)) return resposta({ erro: "escolha o aparelho e o resultado" }, 400);
  if (!(await turnstileOk(env, request, String(pedido.t || "")))) return resposta({ erro: "a verificação do navegador falhou" }, 403);

  const comentario = String(pedido.comentario || "").trim().slice(0, MAIOR_COMENTARIO);
  await env.DB.batch([
    env.DB.prepare(TABELA_RELATOS),
    env.DB.prepare("INSERT INTO relatos (quando, aparelho, resultado, comentario) VALUES (?, ?, ?, ?)")
      .bind(new Date().toISOString(), pedido.aparelho, pedido.resultado, comentario),
  ]);
  return resposta({ ok: true });
}
