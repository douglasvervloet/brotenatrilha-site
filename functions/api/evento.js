// Contador de eventos do site (/api/evento), no lugar do GoatCounter: downloads de mapa, botões do Planejar pedal e
// "Compartilhar" dos pedais. POST com o nome do evento no corpo (texto puro, via navigator.sendBeacon) soma 1 no dia.
// Vai só o nome do evento: nada de rota, texto digitado, lugar ou quem clicou. GET (só para as contas liberadas) devolve os totais (30 dias e geral) e a soma de cada dia por grupo.

import { passouDoLimite } from "./contagem.js";
import { contaDaSessao, podeVerEstatisticas, cookieDoAdmin } from "./conta.js";      // quem pode ver os números: ver podeVerEstatisticas

const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$/;
// nomes aceitos: os que o site manda hoje (ex.: "download-BR0000.img", "uso/planejar-pedal/exemplo", "uso/pedal/compartilhar")
// e as páginas abertas ("pagina:/pedais/", enviado pelo rodapé de todas as páginas)
const NOME_VALIDO = /^(download-[A-Za-z0-9._-]{1,60}|uso\/[a-z0-9/-]{1,60}|pagina:\/[a-z0-9/_.-]{0,150})$/;

async function criarTabela(db) {
  await db.prepare("CREATE TABLE IF NOT EXISTS eventos (nome TEXT NOT NULL, dia TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (nome, dia))").run();
}

export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return new Response(null, { status: 403 });
  const params = new URL(request.url).searchParams;
  if (params.has("importar")) return importar(request, env, false);
  if (params.has("descontar")) return importar(request, env, true);
  if (await passouDoLimite(env, request, "evento", 30)) return new Response(null, { status: 429 });
  const nome = (await request.text()).trim();
  if (!NOME_VALIDO.test(nome)) return new Response(null, { status: 400 });
  const dia = new Date().toISOString().slice(0, 10);
  await criarTabela(env.DB);
  await env.DB.prepare("INSERT INTO eventos (nome, dia, n) VALUES (?, ?, 1) ON CONFLICT(nome, dia) DO UPDATE SET n = n + 1")
    .bind(nome, dia).run();
  return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
}

// importação do histórico (feita uma vez, com o arquivo exportado do GoatCounter): só as contas liberadas. O corpo é uma lista
// [nome, dia, n]; cada par nome+dia recebe o valor (refazer a importação não soma de novo).
// Com "descontar", tira n de cada par (para apagar cliques de teste); o que chega a zero sai da tabela.
async function importar(request, env, descontar) {
  const conta = await contaDaSessao(env, request).catch(() => null);
  if (!conta || !podeVerEstatisticas(env, conta.email)) return new Response(null, { status: 401 });
  let lista;
  try { lista = await request.json(); } catch { return new Response(null, { status: 400 }); }
  const validas = (Array.isArray(lista) ? lista : []).filter((l) => Array.isArray(l) && NOME_VALIDO.test(l[0]) &&
    /^\d{4}-\d{2}-\d{2}$/.test(l[1]) && Number.isInteger(l[2]) && l[2] > 0);
  await criarTabela(env.DB);
  const gravar = descontar
    ? env.DB.prepare("UPDATE eventos SET n = n - ? WHERE nome = ? AND dia = ?")
    : env.DB.prepare("INSERT INTO eventos (nome, dia, n) VALUES (?, ?, ?) ON CONFLICT(nome, dia) DO UPDATE SET n = excluded.n");
  for (let i = 0; i < validas.length; i += 100)
    await env.DB.batch(validas.slice(i, i + 100).map((l) => descontar ? gravar.bind(l[2], l[0], l[1]) : gravar.bind(l[0], l[1], l[2])));
  if (descontar) await env.DB.prepare("DELETE FROM eventos WHERE n <= 0").run();
  return new Response(JSON.stringify({ [descontar ? "descontadas" : "importadas"]: validas.length }), { headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}

// grupo de cada evento, para o gráfico da página /estatisticas/
const GRUPO = "CASE WHEN nome LIKE 'pagina:%' THEN 'paginas' WHEN nome LIKE 'download-%' THEN 'downloads' WHEN nome = 'uso/pedal/compartilhar' THEN 'compartilhar' ELSE 'planejar' END";

// um número do banco, ou null se a tabela ainda não existe (ela só nasce no primeiro uso do recurso)
async function umNumero(db, sql, ...valores) {
  try { return await db.prepare(sql).bind(...valores).first("n"); } catch { return null; }
}
async function linhas(db, sql, ...valores) {
  try { return (await db.prepare(sql).bind(...valores).all()).results; } catch { return []; }
}

// o resumo do que o site guarda no D1: rotas criadas, downloads, avisos, contas, links curtos, relatos e erros
async function resumo(db) {
  const seteDias = new Date(Date.now() - 7 * 86400000).toISOString();
  return {
    rotas_criadas: await umNumero(db, "SELECT n FROM contadores WHERE nome = 'rotas-criadas'"),
    downloads: await umNumero(db, "SELECT SUM(n) AS n FROM downloads"),
    downloads_por_arquivo: await linhas(db, "SELECT arquivo, n FROM downloads ORDER BY n DESC LIMIT 15"),
    inscritos_avisos: await umNumero(db, "SELECT COUNT(*) AS n FROM avisos"),
    contas: await umNumero(db, "SELECT COUNT(*) AS n FROM usuarios"),
    rotas_guardadas: await umNumero(db, "SELECT COUNT(*) AS n FROM colecoes"),
    links_curtos: await umNumero(db, "SELECT COUNT(*) AS n FROM links"),
    relatos: await linhas(db, "SELECT aparelho, resultado, COUNT(*) AS n FROM relatos GROUP BY aparelho, resultado ORDER BY aparelho, n DESC"),
    erros_7_dias: await umNumero(db, "SELECT COUNT(*) AS n FROM erros WHERE quando >= ?", seteDias),
    ultimos_erros: await linhas(db, "SELECT quando, metodo, caminho, status, substr(mensagem, 1, 160) AS mensagem FROM erros ORDER BY id DESC LIMIT 5"),
  };
}

export async function onRequestGet({ request, env }) {
  const conta = await contaDaSessao(env, request).catch(() => null);
  if (!conta || !podeVerEstatisticas(env, conta.email))
    return new Response(JSON.stringify({ erro: "restrito" }), { status: 401, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
  await criarTabela(env.DB);
  const desde = new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10);   // hoje e os 29 dias antes
  const totais = await linhas(env.DB,
    "SELECT nome, SUM(CASE WHEN dia >= ? THEN n ELSE 0 END) AS ultimos_30_dias, SUM(n) AS total FROM eventos WHERE nome NOT LIKE 'pagina:%' GROUP BY nome ORDER BY total DESC", desde);
  const dias = await linhas(env.DB,
    `SELECT dia, ${GRUPO} AS grupo, SUM(n) AS n FROM eventos WHERE dia >= ? GROUP BY dia, grupo ORDER BY dia`, desde);
  // cada página aberta, dia a dia (a página monta a lista das mais vistas com um gráfico pequeno para cada)
  const paginas = await linhas(env.DB,
    "SELECT substr(nome, 8) AS pagina, dia, n FROM eventos WHERE dia >= ? AND nome LIKE 'pagina:%'", desde);
  return new Response(JSON.stringify({ desde, totais, dias, paginas, resumo: await resumo(env.DB) }), {
    // renova a marca "adm": quem abre as estatísticas não entra na conta das próprias visitas
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "Set-Cookie": cookieDoAdmin(true, 15552000) },
  });
}
