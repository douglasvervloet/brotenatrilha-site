// Dá a partida nos robôs do site (GitHub Actions) na hora certa: a agenda do próprio GitHub atrasa de 12 a 15 horas.
// O Cloudflare chama scheduled() a cada meia hora (wrangler.toml) e aqui se vê quais robôs são daquele horário.
// Segredo: GH_PAT_ROBOS (chave do GitHub só deste repositório, permissão "Actions: Read and write").
// A agenda do GitHub (cron de cada workflow) continua como reserva.
// Também manda por e-mail as respostas do formulário dos mapas (avisos.js) e cuida do contador do site (relatorio.js):
// aviso de erro, resumo semanal, limpeza e aviso de site fora do ar.

import { avisarRelatos } from "./avisos.js";
import { avisarErros, resumoSemanal, limparContador, vigiarSite } from "./relatorio.js";

const REPOSITORIO = "douglasvervloet/brotenatrilha-site";
const SEGUNDA = 1;

// Horários em UTC (Brasília + 3 h), sempre em hora cheia ou meia hora. Sem "dia" nem "diaDaSemana": todo dia.
export const ROBOS = [
  { hora: "06:00", arquivo: "manutencao.yml", diaDaSemana: SEGUNDA },
  { hora: "06:00", arquivo: "vias.yml", dia: 3 },
  { hora: "06:30", arquivo: "mapas-estados.yml", dia: 10, inputs: { publicar: "true" } },
  { hora: "09:30", arquivo: "estatisticas.yml" },
  { hora: "12:00", arquivo: "pedais.yml" },            // 9h em Brasília: aos domingos o vídeo sai às 8h
  { hora: "12:30", arquivo: "instagram.yml" },
  { hora: "12:30", arquivo: "links.yml", diaDaSemana: SEGUNDA },
  // aviso de vídeo novo: confere o canal algumas vezes por dia (aos domingos o vídeo sai às 8h de Brasília)
  { hora: "11:30", arquivo: "aviso-video.yml" },
  { hora: "15:00", arquivo: "aviso-video.yml" },
  { hora: "18:30", arquivo: "aviso-video.yml" },
  { hora: "22:30", arquivo: "aviso-video.yml" },
];

export function robosDoHorario(data) {
  const hora = data.toISOString().slice(11, 16);
  return ROBOS.filter((r) => r.hora === hora
    && (r.dia === undefined || r.dia === data.getUTCDate())
    && (r.diaDaSemana === undefined || r.diaDaSemana === data.getUTCDay()));
}

async function darPartida(robo, chave) {
  const resposta = await fetch(`https://api.github.com/repos/${REPOSITORIO}/actions/workflows/${robo.arquivo}/dispatches`, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${chave}`,
      "Accept": "application/vnd.github+json",
      "User-Agent": "agenda-dos-robos",               // o GitHub recusa pedidos sem User-Agent
    },
    body: JSON.stringify({ ref: "main", inputs: robo.inputs ?? {} }),
  });
  if (!resposta.ok) throw new Error(`${robo.arquivo}: o GitHub respondeu ${resposta.status}`);
  console.log(`${robo.arquivo}: partida dada`);
}

export default {
  async scheduled(evento, env) {
    const data = new Date(evento.scheduledTime);
    const partidas = robosDoHorario(data).map((r) => darPartida(r, env.GH_PAT_ROBOS));
    const resultados = await Promise.allSettled([...partidas, avisarRelatos(data, env),
      avisarErros(env), resumoSemanal(data, env), limparContador(data, env), vigiarSite(env)]);
    const erros = resultados.filter((r) => r.status === "rejected").map((r) => r.reason.message);
    if (erros.length) throw new Error(erros.join("; "));   // a execução aparece com erro no painel do Cloudflare
  },
};
