// Cuidados com o contador do site (tabela "eventos" do D1, ver functions/api/evento.js), chamados pela agenda a cada meia hora:
//   aviso de erro: e-mail na meia hora seguinte a cada erro novo das funções do site (tabela "erros");
//   resumo semanal: e-mail toda segunda, 9h em Brasília, com os números da semana que passou;
//   limpeza: todo dia 1º, as contagens diárias com mais de 2 anos viram uma linha por mês (o total não muda);
//   site fora do ar: abre as páginas principais e avisa quando param de responder (e quando voltam);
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

const PAGINAS_VIGIADAS = ["https://brotenatrilha.com.br/", "https://brotenatrilha.com.br/planejar-pedal/", "https://brotenatrilha.com.br/mapas/"];

// devolve o problema da página, ou "" se ela respondeu bem
async function problemaDa(endereco) {
  try {
    const r = await fetch(endereco, { headers: { "User-Agent": "brotenatrilha-agenda (vigia do site)" }, cf: { cacheTtl: 0 } });
    return r.ok ? "" : `respondeu ${r.status}`;
  } catch (e) {
    return `não respondeu (${e.message})`;
  }
}

// a cada meia hora: se alguma página falhar duas vezes seguidas (com 20 s entre as tentativas), avisa uma vez; avisa de novo quando voltar
export async function vigiarSite(env) {
  let problemas = [];
  for (const endereco of PAGINAS_VIGIADAS) {
    let problema = await problemaDa(endereco);
    if (problema) {
      await new Promise((ok) => setTimeout(ok, 20000));
      problema = await problemaDa(endereco);
    }
    if (problema) problemas.push(`${endereco} ${problema}`);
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
    await enviar(env, "Site de volta ao ar", "As páginas principais voltaram a responder.");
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
  const links = await linksQuebrados(db, data);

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
    links.texto,
    "",
    `Todos os números: ${PAGINA}`,
  ].join("\n");
  const aviso = links.quantos ? ` (${links.quantos} ${links.quantos === 1 ? "link quebrado" : "links quebrados"})` : "";
  await enviar(env, `Site: resumo da semana de ${dataCurta(inicio)}${aviso}`, texto);
}

// a lista da procura de links quebrados (Manutenção semanal, segunda 6h UTC: ferramentas/links_quebrados.py)
async function linksQuebrados(db, data) {
  let quando = null, lista = [];
  try {
    quando = await db.prepare("SELECT valor FROM agenda_estado WHERE nome = 'links_verificados'").first("valor");
    lista = (await db.prepare("SELECT endereco, problema, paginas FROM links_quebrados ORDER BY endereco LIMIT 30").all()).results;
  } catch { /* a procura ainda não rodou */ }
  if (!quando || data.getTime() - quando > 2 * DIA) return { quantos: 0, texto: "Links quebrados: a procura desta semana não rodou." };
  if (!lista.length) return { quantos: 0, texto: "Links quebrados: nenhum." };
  return {
    quantos: lista.length,
    texto: "Links quebrados:\n" + lista.map((l) => {
      const onde = l.paginas.split(" ");
      return `  ${l.endereco} (${l.problema})\n    ${onde.length > 1 ? "nas páginas" : "na página"} ${onde.slice(0, 3).join(", ")}${onde.length > 3 ? "…" : ""}`;
    }).join("\n"),
  };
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
