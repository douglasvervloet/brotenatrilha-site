// Cuidados com o contador do site (tabela "eventos" do D1, ver functions/api/evento.js), chamados pela agenda a cada meia hora:
//   aviso de erro: e-mail na meia hora seguinte a cada erro novo das funções do site (tabela "erros");
//   resumo semanal: e-mail toda segunda, 9h em Brasília, com os números da semana que passou;
//   limpeza: todo dia 1º, as contagens diárias com mais de 2 anos viram uma linha por mês (o total não muda);
//   site fora do ar: abre as páginas principais, um arquivo de dados do Planejar pedal e uma função do site
//     e avisa quando param de responder (e quando voltam);
//     cada queda fica na tabela "quedas" (início e fim), mostrada na página de estatísticas.

const PARA = "brotenatrilha@gmail.com";                  // o único destino liberado no Cloudflare (ver wrangler.toml)
const DE = { email: "avisos@brotenatrilha.com.br", name: "Site Brote na Trilha" };
const DIA = 86400000;
const PAGINA = "https://brotenatrilha.com.br/estatisticas/";

function diaISO(ms) { return new Date(ms).toISOString().slice(0, 10); }
function numero(n) { return Number(n || 0).toLocaleString("pt-BR"); }
function dataCurta(iso) { return iso.slice(8, 10) + "/" + iso.slice(5, 7); }

async function enviar(env, assunto, texto) {
  await env.EMAIL.send({ to: PARA, from: DE, subject: assunto, text: texto + "\n" });
}

// o que já foi avisado (último erro, site fora do ar) fica na tabela "agenda_estado" ("avisos_estado" é a do aviso de vídeo)
async function criarEstado(env) {
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS agenda_estado (nome TEXT PRIMARY KEY, valor INTEGER NOT NULL)").run();
}

// ---------- aviso de erro ----------

// guarda o id do último erro já avisado; na primeira vez só marca o ponto de partida (sem mandar os erros antigos)
export async function avisarErros(env) {
  await criarEstado(env);
  let maior;
  try { maior = (await env.DB.prepare("SELECT MAX(id) AS n FROM erros").first("n")) || 0; } catch { return; }   // sem a tabela: nenhum erro
  const ultimo = await env.DB.prepare("SELECT valor FROM agenda_estado WHERE nome = 'erros'").first("valor");
  if (ultimo == null || maior <= ultimo) {
    if (ultimo == null) await env.DB.prepare("INSERT INTO agenda_estado (nome, valor) VALUES ('erros', ?)").bind(maior).run();
    return;
  }
  const { results } = await env.DB.prepare(
    "SELECT quando, metodo, caminho, status, substr(mensagem, 1, 300) AS mensagem FROM erros WHERE id > ? ORDER BY id LIMIT 20").bind(ultimo).all();
  const linhas = results.map((e) => {
    const quando = new Date(e.quando).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" });
    return `${quando}  ${e.metodo} ${e.caminho} (${e.status})\n${e.mensagem || "(sem mensagem)"}`;
  });
  const novos = maior - ultimo;
  await enviar(env, `Site: ${novos} ${novos === 1 ? "erro novo" : "erros novos"}`,
    linhas.join("\n\n") + (novos > results.length ? `\n\n…e mais ${novos - results.length}.` : "") + `\n\nTodos os números: ${PAGINA}`);
  await env.DB.prepare("UPDATE agenda_estado SET valor = ? WHERE nome = 'erros'").bind(maior).run();   // só depois de enviar
}

// ---------- site fora do ar ----------

// as páginas abrem mesmo com os dados (R2) ou as funções (servidor e banco D1) fora: por isso os dois também são conferidos,
// e as respostas deles precisam ser JSON de verdade (não uma página de erro)
const VIGIADOS = [
  { endereco: "https://brotenatrilha.com.br/" },
  { endereco: "https://brotenatrilha.com.br/planejar-pedal/" },
  { endereco: "https://brotenatrilha.com.br/mapas/" },
  { endereco: "https://dados.brotenatrilha.com.br/br/vias/indice.json", json: true },   // dados do Planejar pedal (R2)
  { endereco: "https://brotenatrilha.com.br/api/relato", json: true },                  // função que lê o banco D1 (só leitura)
];

// devolve o problema do endereço, ou "" se ele respondeu bem
async function problemaDe({ endereco, json }) {
  try {
    const r = await fetch(endereco, { headers: { "User-Agent": "brotenatrilha-agenda (vigia do site)" }, cf: { cacheTtl: 0 } });
    if (!r.ok) return `respondeu ${r.status}`;
    if (json) {
      try { await r.json(); } catch { return "respondeu, mas não com JSON (página de erro?)"; }
    }
    return "";
  } catch (e) {
    return `não respondeu (${e.message})`;
  }
}

// a cada meia hora: se algum endereço falhar duas vezes seguidas (com 20 s entre as tentativas), avisa uma vez; avisa de novo quando voltar
export async function vigiarSite(env) {
  let problemas = [];
  for (const vigiado of VIGIADOS) {
    let problema = await problemaDe(vigiado);
    if (problema) {
      await new Promise((ok) => setTimeout(ok, 20000));
      problema = await problemaDe(vigiado);
    }
    if (problema) problemas.push(`${vigiado.endereco} ${problema}`);
  }
  await criarEstado(env);
  const estava = (await env.DB.prepare("SELECT valor FROM agenda_estado WHERE nome = 'site_fora'").first("valor")) || 0;
  const esta = problemas.length ? 1 : 0;
  if (esta === estava) return;
  // a queda começou entre a conferência anterior e esta (ela é a cada meia hora): conta a partir desta
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS quedas (inicio INTEGER PRIMARY KEY, fim INTEGER, problema TEXT)").run();
  const agora = Date.now();
  if (esta) {
    await env.DB.prepare("INSERT INTO quedas (inicio, problema) VALUES (?, ?)").bind(agora, problemas.join("; ").slice(0, 300)).run();
    await enviar(env, "Site fora do ar", problemas.join("\n") + "\n\nAvisarei de novo quando voltar.");
  } else {
    await env.DB.prepare("UPDATE quedas SET fim = ? WHERE fim IS NULL").bind(agora).run();
    await enviar(env, "Site de volta ao ar", "As páginas principais, os dados do Planejar pedal e as funções do site voltaram a responder.");
  }
  await env.DB.prepare("INSERT INTO agenda_estado (nome, valor) VALUES ('site_fora', ?) ON CONFLICT(nome) DO UPDATE SET valor = excluded.valor").bind(esta).run();
}

// ---------- resumo semanal ----------

function ehHoraDoResumo(data) {                          // segunda, 12:00 UTC (9h em Brasília)
  return data.getUTCDay() === 1 && data.toISOString().slice(11, 16) === "12:00";
}

// "1.234 (semana anterior: 1.000, +23%)"
function comAnterior(atual, antes) {
  if (!antes) return numero(atual);
  const pct = Math.round((atual - antes) / antes * 100);
  return `${numero(atual)} (semana anterior: ${numero(antes)}, ${pct > 0 ? "+" : ""}${pct}%)`;
}

export async function resumoSemanal(data, env) {
  if (!ehHoraDoResumo(data)) return;
  const hoje = diaISO(data.getTime()), inicio = diaISO(data.getTime() - 7 * DIA), antes = diaISO(data.getTime() - 14 * DIA);
  const db = env.DB;
  // soma da semana (de "inicio" até ontem) e da semana anterior, para os nomes que começam com o prefixo
  async function soma(condicao) {
    const r = await db.prepare(`SELECT SUM(CASE WHEN dia >= ? THEN n ELSE 0 END) AS atual, SUM(CASE WHEN dia < ? THEN n ELSE 0 END) AS antes
      FROM eventos WHERE dia >= ? AND dia < ? AND (${condicao})`).bind(inicio, inicio, antes, hoje).first();
    return comAnterior(r?.atual || 0, r?.antes || 0);
  }
  async function ranking(prefixo, quantos) {
    const { results } = await db.prepare(`SELECT substr(nome, ?) AS nome, SUM(n) AS n FROM eventos
      WHERE dia >= ? AND dia < ? AND nome LIKE ? GROUP BY 1 ORDER BY n DESC LIMIT ?`).bind(prefixo.length + 1, inicio, hoje, prefixo + "%", quantos).all();
    return results.length ? results.map((l) => `  ${numero(l.n).padStart(5)}  ${l.nome}`).join("\n") : "  (nenhum)";
  }
  let erros = 0;
  try { erros = await db.prepare("SELECT COUNT(*) AS n FROM erros WHERE quando >= ?").bind(inicio).first("n"); } catch { /* sem a tabela */ }

  const texto = [
    `Semana de ${dataCurta(inicio)} a ${dataCurta(diaISO(data.getTime() - DIA))}`,
    "",
    `Visitas: ${await soma("nome LIKE 'origem:%'")}`,
    `Páginas vistas: ${await soma("nome LIKE 'pagina:%'")}`,
    `Downloads de mapa: ${await soma("nome LIKE 'download-%'")}`,
    `Botões do Planejar pedal: ${await soma("nome LIKE 'uso/planejar-pedal/%'")}`,
    `Compartilhar pedal: ${await soma("nome = 'uso/pedal/compartilhar'")}`,
    `Erros do servidor: ${numero(erros)}`,
    "",
    "Páginas mais vistas:", await ranking("pagina:", 8),
    "",
    "De onde vieram:", await ranking("origem:", 5),
    "",
    "Aparelhos:", await ranking("aparelho:", 3),
    "",
    "Estados e países:", await ranking("local:", 5),
    "",
    "Links para fora mais clicados:", await ranking("saida:", 5),
    "",
    "Endereços não encontrados:", await ranking("naoachada:", 5),
    "",
    `Todos os números: ${PAGINA}`,
  ].join("\n");
  await enviar(env, `Site: resumo da semana de ${dataCurta(inicio)}`, texto);
}

// ---------- limpeza ----------

// todo dia 1º às 06:00 UTC: as linhas diárias de meses com mais de 2 anos viram uma linha por mês ("2024-11"), com a mesma soma
export async function limparContador(data, env) {
  if (data.getUTCDate() !== 1 || data.toISOString().slice(11, 16) !== "06:00") return;
  const limite = new Date(data.getTime() - 730 * DIA);
  const corte = limite.toISOString().slice(0, 7) + "-01";       // só meses inteiros
  await env.DB.batch([                                           // as duas juntas: ou tudo, ou nada
    env.DB.prepare(`INSERT INTO eventos (nome, dia, n) SELECT nome, substr(dia, 1, 7), SUM(n) FROM eventos
      WHERE length(dia) = 10 AND dia < ? GROUP BY nome, substr(dia, 1, 7) ON CONFLICT(nome, dia) DO UPDATE SET n = n + excluded.n`).bind(corte),
    env.DB.prepare("DELETE FROM eventos WHERE length(dia) = 10 AND dia < ?").bind(corte),
  ]);
}
