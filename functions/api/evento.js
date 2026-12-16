// Contador de eventos do site (/api/evento), no lugar do GoatCounter: downloads de mapa, botões do Planejar pedal e
// "Compartilhar" dos pedais. POST com o nome do evento no corpo (texto puro, via navigator.sendBeacon) soma 1 no dia.
// Vai só o nome do evento: nada de rota, texto digitado, lugar ou quem clicou. Na primeira página de cada visita o rodapé manda,
// no mesmo pedido (uma linha cada), o nome do site de onde a pessoa veio e o tipo de aparelho (celular, tablet ou pc).
// GET (só para as contas liberadas) devolve os números do período pedido (?dias=7, 30, 90, 365 ou tudo) e do período anterior.

import { ehDoDono, passouDoLimite } from "./contagem.js";
import { contaDaSessao, podeVerEstatisticas, cookieDoAdmin } from "./conta.js";      // quem pode ver os números: ver podeVerEstatisticas

const ORIGENS = /^https:\/\/(brotenatrilha\.com\.br|[a-z0-9-]+\.brotenatrilha\.pages\.dev|brotenatrilha\.pages\.dev)$/;
// nomes aceitos: os que o site manda hoje (ex.: "download-BR0000.img", "uso/planejar-pedal/exemplo", "uso/pedal/compartilhar")
// (o "local:BR-ES" não vem do navegador: o servidor acrescenta, ver onRequestPost)
// e as páginas abertas ("pagina:/pedais/", enviado pelo rodapé de todas as páginas), com "origem:google.com" e "aparelho:celular";
// os endereços que não existem ("naoachada:/pedais/velho/", pela página 404) e os cliques em links para fora ("saida:youtube.com/watch/abc")
const NOME_VALIDO = /^(download-[A-Za-z0-9._-]{1,60}|uso\/[a-z0-9/-]{1,60}|pagina:\/[a-z0-9/_.-]{0,150}|origem:[a-z0-9.-]{1,80}|aparelho:(celular|tablet|pc)|naoachada:\/[a-z0-9/_.-]{0,150}|saida:[a-z0-9.-]{1,80}(\/[A-Za-z0-9/_.-]{0,100})?)$/;

const LOCAL = /^local:[A-Z]{2}(-[A-Z0-9]{1,3})?$/;      // país e estado: só o servidor grava (e a correção, em importar)

async function criarTabela(db) {
  await db.prepare("CREATE TABLE IF NOT EXISTS eventos (nome TEXT NOT NULL, dia TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (nome, dia))").run();
}

export async function onRequestPost({ request, env }) {
  if (!ORIGENS.test(request.headers.get("Origin") || "")) return new Response(null, { status: 403 });
  const params = new URL(request.url).searchParams;
  if (params.has("importar")) return importar(request, env, false);
  if (params.has("descontar")) return importar(request, env, true);
  if (ehDoDono(request)) return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
  if (await passouDoLimite(env, request, "evento", 30)) return new Response(null, { status: 429 });
  // até 3 nomes, um por linha (página, origem e aparelho); os que não valem são ignorados
  const nomes = (await request.text()).split("\n").map((l) => l.trim()).filter((l) => NOME_VALIDO.test(l)).slice(0, 3);
  if (!nomes.length) return new Response(null, { status: 400 });
  // primeira página da visita: soma também o país e o estado, que o próprio Cloudflare informa (ex.: "local:BR-ES"; o IP não é guardado)
  const cf = request.cf || {};
  const local = /^[A-Z]{2}$/.test(cf.country || "") ? "local:" + cf.country + (/^[A-Z0-9]{1,3}$/.test(cf.regionCode || "") ? "-" + cf.regionCode : "") : "";
  if (local && nomes.some((n) => n.startsWith("origem:"))) nomes.push(local);
  const dia = new Date().toISOString().slice(0, 10);
  await criarTabela(env.DB);
  const somar = env.DB.prepare("INSERT INTO eventos (nome, dia, n) VALUES (?, ?, 1) ON CONFLICT(nome, dia) DO UPDATE SET n = n + 1");
  await env.DB.batch(nomes.map((nome) => somar.bind(nome, dia)));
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
  const validas = (Array.isArray(lista) ? lista : []).filter((l) => Array.isArray(l) && (NOME_VALIDO.test(l[0]) || LOCAL.test(l[0])) &&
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

// grupo de cada evento, para os gráficos da página /estatisticas/ ("visitas" = primeiras páginas, as que trazem a origem)
const GRUPO = "CASE WHEN nome LIKE 'pagina:%' THEN 'paginas' WHEN nome LIKE 'origem:%' THEN 'visitas' WHEN nome LIKE 'aparelho:%' THEN 'aparelhos'" +
  " WHEN nome LIKE 'local:%' THEN 'locais' WHEN nome LIKE 'naoachada:%' THEN 'naoachadas' WHEN nome LIKE 'saida:%' THEN 'saidas' WHEN nome LIKE 'download-%' THEN 'downloads' WHEN nome = 'uso/pedal/compartilhar' THEN 'compartilhar' ELSE 'planejar' END";
const PERIODOS = [7, 30, 90, 365];            // em dias; "tudo" é 0
const DIA = 86400000;
function diaISO(ms) { return new Date(ms).toISOString().slice(0, 10); }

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
    downloads_por_arquivo: await linhas(db, "SELECT arquivo, n FROM downloads ORDER BY n DESC LIMIT 30"),
    inscritos_avisos: await umNumero(db, "SELECT COUNT(*) AS n FROM avisos"),
    contas: await umNumero(db, "SELECT COUNT(*) AS n FROM usuarios"),
    rotas_guardadas: await umNumero(db, "SELECT COUNT(*) AS n FROM colecoes"),
    links_curtos: await umNumero(db, "SELECT COUNT(*) AS n FROM links"),
    relatos: await linhas(db, "SELECT aparelho, resultado, COUNT(*) AS n FROM relatos GROUP BY aparelho, resultado ORDER BY aparelho, n DESC"),
    erros_7_dias: await umNumero(db, "SELECT COUNT(*) AS n FROM erros WHERE quando >= ?", seteDias),
    ultimos_erros: await linhas(db, "SELECT quando, metodo, caminho, status, substr(mensagem, 1, 160) AS mensagem FROM erros ORDER BY id DESC LIMIT 5"),
  };
}

// as quedas do site no período (gravadas pela agenda, que confere as páginas principais a cada meia hora)
// e quanto tempo ele ficou fora; a conferência começou em 15/12/2026, então o período conta dali para cá
async function quedas(db, inicio, agora) {
  inicio = Math.max(inicio, Date.parse("2026-12-15T01:00:00Z"));
  const lista = await linhas(db, "SELECT inicio, fim, problema FROM quedas WHERE fim IS NULL OR fim > ? ORDER BY inicio DESC LIMIT 50", inicio);
  const fora = lista.reduce((soma, q) => soma + Math.max(0, (q.fim || agora) - Math.max(q.inicio, inicio)), 0);
  return { lista, fora_ms: fora, vigiado_ms: Math.max(0, agora - inicio) };
}

export async function onRequestGet({ request, env }) {
  const conta = await contaDaSessao(env, request).catch(() => null);
  if (!conta || !podeVerEstatisticas(env, conta.email))
    return new Response(JSON.stringify({ erro: "restrito" }), { status: 401, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
  await criarTabela(env.DB);
  const pedido = new URL(request.url).searchParams.get("dias");
  const dias = pedido === "tudo" ? 0 : (PERIODOS.includes(Number(pedido)) ? Number(pedido) : 30);
  const agora = Date.now(), hoje = diaISO(agora);
  // início do período: hoje e os dias antes; em "tudo", o primeiro dia guardado (as linhas antigas viram "AAAA-MM", ver a limpeza na agenda)
  const primeiro = (await umNumero(env.DB, "SELECT MIN(dia) AS n FROM eventos")) || hoje;
  const desde = dias ? diaISO(agora - (dias - 1) * DIA) : (primeiro.length === 7 ? primeiro + "-01" : primeiro);
  const filtro = dias ? desde : "";                       // "" pega também as linhas mensais
  const unidade = dias && dias <= 90 ? "dia" : "mes";     // períodos longos: um ponto por mês
  const chave = unidade === "dia" ? "dia" : "substr(dia, 1, 7)";

  // comparação com o período anterior, do mesmo tamanho (em "tudo" não há anterior)
  const anterior = dias ? diaISO(agora - (2 * dias - 1) * DIA) : null;
  const comparacao = dias ? await linhas(env.DB,
    `SELECT ${GRUPO} AS grupo, SUM(CASE WHEN dia >= ? THEN n ELSE 0 END) AS atual, SUM(CASE WHEN dia < ? THEN n ELSE 0 END) AS anterior
     FROM eventos WHERE dia >= ? GROUP BY grupo`, desde, desde, anterior) : [];

  const totais = await linhas(env.DB,
    "SELECT nome, SUM(CASE WHEN dia >= ? THEN n ELSE 0 END) AS periodo, SUM(n) AS total FROM eventos WHERE nome LIKE 'uso/%' OR nome LIKE 'download-%' GROUP BY nome ORDER BY total DESC", filtro);
  const serie = await linhas(env.DB,
    `SELECT ${chave} AS dia, ${GRUPO} AS grupo, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome NOT LIKE 'aparelho:%' AND nome NOT LIKE 'local:%' GROUP BY 1, 2 ORDER BY 1`, filtro);
  // cada página aberta, dia a dia (ou mês a mês): a página monta a lista das mais vistas com um gráfico pequeno para cada
  const paginas = await linhas(env.DB,
    `SELECT substr(nome, 8) AS pagina, ${chave} AS dia, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'pagina:%' GROUP BY 1, 2`, filtro);
  const origens = await linhas(env.DB,
    "SELECT substr(nome, 8) AS nome, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'origem:%' GROUP BY 1 ORDER BY n DESC LIMIT 20", filtro);
  const aparelhos = await linhas(env.DB,
    "SELECT substr(nome, 10) AS nome, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'aparelho:%' GROUP BY 1 ORDER BY n DESC", filtro);

  const naoachadas = await linhas(env.DB,
    "SELECT substr(nome, 11) AS nome, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'naoachada:%' GROUP BY 1 ORDER BY n DESC LIMIT 30", filtro);
  const saidas = await linhas(env.DB,
    "SELECT substr(nome, 7) AS nome, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'saida:%' GROUP BY 1 ORDER BY n DESC LIMIT 30", filtro);
  const locais = await linhas(env.DB,
    "SELECT substr(nome, 7) AS nome, SUM(n) AS n FROM eventos WHERE dia >= ? AND nome LIKE 'local:%' GROUP BY 1 ORDER BY n DESC", filtro);

  return new Response(JSON.stringify({ dias, unidade, desde, hoje, comparacao, totais, serie, paginas, origens, aparelhos, locais, naoachadas, saidas,
    quedas: await quedas(env.DB, Date.parse(desde + "T00:00:00Z"), agora), resumo: await resumo(env.DB) }), {
    // renova a marca "adm": quem abre as estatísticas não entra na conta das próprias visitas
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "Set-Cookie": cookieDoAdmin(true, 15552000) },
  });
}
