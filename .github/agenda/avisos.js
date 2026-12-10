// Avisos por e-mail das respostas do formulário "Testou no seu aparelho?" (functions/api/relato.js, tabela "relatos" do D1):
//   problema: um e-mail para cada, na meia hora seguinte;
//   funcionou: um e-mail por semana com todos (segunda, 9h em Brasília), só se houver algum.
// O que já foi avisado fica em "relatos_avisados": se o envio falhar, tenta de novo na meia hora seguinte.

import { criarTabelaRelatos } from "../../functions/api/relato.js";

const PARA = "brotenatrilha@gmail.com";                  // endereço de destino verificado no Cloudflare (envio gratuito)
const DE = { email: "avisos@brotenatrilha.com.br", name: "Site Brote na Trilha" };
const MAXIMO_POR_VEZ = 10;                               // e-mails de problema por meia hora (os outros saem na seguinte)

function ehHoraDoResumo(data) {                          // segunda, 12:00 UTC
  return data.getUTCDay() === 1 && data.toISOString().slice(11, 16) === "12:00";
}

function descrever(relato) {
  const quando = new Date(relato.quando).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", dateStyle: "short", timeStyle: "short" });
  return `${relato.aparelho}: ${relato.resultado}\n${quando}\nFirmware: ${relato.firmware || "(não informado)"}\nComentário: ${relato.comentario || "(sem comentário)"}`;
}

async function pendentes(db, condicao, maximo) {
  const { results } = await db.prepare(`SELECT * FROM relatos WHERE ${condicao} AND id NOT IN (SELECT id FROM relatos_avisados) ORDER BY id LIMIT ?`).bind(maximo).all();
  return results;
}

async function avisar(env, relatos, assunto) {
  await env.EMAIL.send({ to: PARA, from: DE, subject: assunto, text: relatos.map(descrever).join("\n\n---\n\n") + "\n" });
  await env.DB.batch(relatos.map((r) => env.DB.prepare("INSERT OR IGNORE INTO relatos_avisados (id) VALUES (?)").bind(r.id)));
}

export async function avisarRelatos(data, env) {
  await criarTabelaRelatos(env.DB);
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS relatos_avisados (id INTEGER PRIMARY KEY)").run();
  for (const r of await pendentes(env.DB, "resultado <> 'funcionou'", MAXIMO_POR_VEZ)) {
    await avisar(env, [r], `Mapa GPS: ${r.resultado} no ${r.aparelho}`);
  }
  if (!ehHoraDoResumo(data)) return;
  const bons = await pendentes(env.DB, "resultado = 'funcionou'", 200);
  if (bons.length) await avisar(env, bons, `Mapas GPS: ${bons.length} ${bons.length === 1 ? "teste funcionou" : "testes funcionaram"} na semana`);
}
