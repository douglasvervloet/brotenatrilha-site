// Entrega um mapa para GPS a partir de um link assinado por /api/mapa (functions/api/mapa.js): /mapa/<arquivo>?e=<expira>&s=<assinatura>.
// Lê o arquivo do R2 (vínculo DADOS) na pasta escondida e aceita pedidos parciais (Range), para o download poder ser retomado.
// Fica fora de /api/ de propósito: o limite de pedidos de /api/ barraria os gerenciadores de download que abrem várias conexões.

import { assinar, chaveNoR2, NOME_VALIDO } from "../api/mapa.js";

let chaves = {};                               // arquivo → chave no R2, guardado enquanto o processo da função estiver vivo

function erro(texto, status) {
  return new Response(texto + "\n", { status, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" } });
}

async function entregar({ request, env, params }, soCabecalho) {
  const arquivo = String(params.arquivo || ""), url = new URL(request.url);
  const expira = Number(url.searchParams.get("e")), sig = String(url.searchParams.get("s") || "");
  if (!env.TURNSTILE_SECRET || !NOME_VALIDO.test(arquivo)) return erro("Link inválido.", 404);
  if (!(expira > Date.now() / 1000)) return erro("Este link expirou: volte à página e clique em Baixar de novo.", 410);
  if (sig !== (await assinar(env, arquivo, expira))) return erro("Link inválido.", 403);

  const chave = chaves[arquivo] || (chaves[arquivo] = await chaveNoR2(env, arquivo));
  if (!chave) return erro("Arquivo não encontrado.", 404);

  const objeto = soCabecalho ? await env.DADOS.head(chave) : await env.DADOS.get(chave, { range: request.headers });
  if (!objeto) { delete chaves[arquivo]; return erro("Arquivo não encontrado.", 404); }

  const cab = new Headers({
    "Content-Type": arquivo.endsWith(".zip") ? "application/zip" : "application/octet-stream",
    "Content-Disposition": 'attachment; filename="' + arquivo.replace(/^v3-/, "") + '"',   // o "v3-" só existe no R2 (ver api/mapa.js)
    "Accept-Ranges": "bytes",
    "ETag": objeto.httpEtag,
    "Cache-Control": "private, no-store",
  });
  let status = 200, tamanho = objeto.size;
  if (!soCabecalho && objeto.range && request.headers.has("Range")) {
    const inicio = objeto.range.offset ?? (objeto.size - objeto.range.suffix);
    tamanho = objeto.range.length ?? (objeto.size - inicio);
    cab.set("Content-Range", "bytes " + inicio + "-" + (inicio + tamanho - 1) + "/" + objeto.size);
    status = 206;
  }
  cab.set("Content-Length", String(tamanho));
  return new Response(soCabecalho ? null : objeto.body, { status, headers: cab });
}

export const onRequestGet = (contexto) => entregar(contexto, false);
export const onRequestHead = (contexto) => entregar(contexto, true);
