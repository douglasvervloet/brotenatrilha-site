// Diagnóstico do BNT Editor (/api/bnt-diagnostico): o app, só com o "Enviar diagnósticos anônimos" ligado (ou o botão de enviar), manda as
// quedas para a reserva e os tempos resumidos. Vão a versão, o sistema, a placa, a RAM, os núcleos e os eventos já sem caminhos, nomes de
// arquivos ou chaves (o app limpa antes). Não pede nome nem e-mail e o endereço não é guardado.
// Não confere a Origin: quem chama é o app, não um navegador.
// Para ler: painel da Cloudflare → D1 → brotenatrilha → Console:  SELECT * FROM bnt_diagnostico ORDER BY id DESC LIMIT 100;

import { passouDoLimite } from "./contagem.js";

const MAIOR_PEDIDO = 32 * 1024;
const MAXIMO_DE_EVENTOS = 100;                // por pedido
const MAXIMO_GUARDADO = 20000;                // as linhas mais novas que ficam na tabela
const TIPOS = ["reserva", "metrica"];

function resposta(dados, status = 200) {
  return new Response(JSON.stringify(dados), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

function limpar(texto, maximo) {
  return String(texto || "").trim().slice(0, maximo);
}

function numero(valor) {
  const n = Math.round(Number(valor));
  return Number.isFinite(n) && n >= 0 ? n : 0;
}

export async function onRequestPost({ request, env }) {
  if (await passouDoLimite(env, request, "bnt-diagnostico", 10)) return resposta({ erro: "muitos envios seguidos" }, 429);
  if (Number(request.headers.get("Content-Length") || 0) > MAIOR_PEDIDO) return resposta({ erro: "pedido grande demais" }, 413);
  const corpo = await request.arrayBuffer();
  if (corpo.byteLength > MAIOR_PEDIDO) return resposta({ erro: "pedido grande demais" }, 413);
  let pedido;
  try { pedido = JSON.parse(new TextDecoder().decode(corpo)); } catch { pedido = null; }
  const versao = limpar(pedido && pedido.versao, 20);
  if (!/^\d+(\.\d+){1,3}$/.test(versao) || !Array.isArray(pedido.eventos)) return resposta({ erro: "faltam a versão ou os eventos" }, 400);
  const eventos = pedido.eventos.slice(0, MAXIMO_DE_EVENTOS).filter((e) => e && TIPOS.includes(e.tipo));
  if (!eventos.length) return resposta({ ok: true, gravados: 0 });

  await env.DB.prepare("CREATE TABLE IF NOT EXISTS bnt_diagnostico (id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, versao TEXT NOT NULL, " +
    "so TEXT, gpu TEXT, ram_gb INTEGER, nucleos INTEGER, tipo TEXT NOT NULL, recurso TEXT, motivo TEXT, valor INTEGER, versao_do_evento TEXT, data TEXT)").run();
  const gravar = env.DB.prepare("INSERT INTO bnt_diagnostico (quando, versao, so, gpu, ram_gb, nucleos, tipo, recurso, motivo, valor, versao_do_evento, data) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)");
  const quando = new Date().toISOString();
  await env.DB.batch([
    ...eventos.map((e) => gravar.bind(quando, versao, limpar(pedido.so, 100), limpar(pedido.gpu, 100), numero(pedido.ramGb), numero(pedido.nucleos),
      e.tipo, limpar(e.recurso, 80), limpar(e.motivo, 300), numero(e.valor), limpar(e.versao, 20), limpar(e.data, 40))),
    env.DB.prepare("DELETE FROM bnt_diagnostico WHERE id <= (SELECT MAX(id) - ? FROM bnt_diagnostico)").bind(MAXIMO_GUARDADO),
  ]);
  return resposta({ ok: true, gravados: eventos.length });
}
