// Download dos mapas para GPS, usado em mapas/igpsport-v1/ e mapas/igpsport-v3/:
// a lista de estados por região com marcação (.regioes) e o botão que baixa os marcados.

// ---- Download: passa pelo Turnstile (verificador invisível do Cloudflare) e recebe um link temporário de /api/mapa ----
var TURNSTILE_SITE = "0x4AAAAAAGNGVgPs7BPx8ACv";               // a chave pública do widget "Brote na Trilha" (modo invisível)
var ESPERA_MAXIMA = 40000;                                      // dá tempo para o Turnstile tentar de novo sozinho (a cada 8 s)
var turnstileCarregado = null;
function carregarTurnstile() {
  if (!turnstileCarregado) turnstileCarregado = new Promise(function (ok, falhou) {
    var sc = document.createElement("script"); sc.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"; sc.async = true;
    sc.onload = ok;
    sc.onerror = function () { turnstileCarregado = null; falhou(new Error("o navegador bloqueou a verificação contra robôs")); };
    document.head.appendChild(sc);
  });
  return turnstileCarregado;
}
// Devolve o passe do Turnstile. Se ele precisar de um clique da pessoa, a caixa aparece logo depois de `perto`.
function passeTurnstile(perto) {
  return carregarTurnstile().then(function () {
    return new Promise(function (ok, falhou) {
      var caixa = document.createElement("div"), codigo = "sem resposta", id;
      perto.after(caixa);
      function terminar(acao, valor) {
        clearTimeout(relogio);
        setTimeout(function () { try { turnstile.remove(id); } catch (x) { /* já saiu */ } caixa.remove(); }, 0);
        acao(valor);
      }
      var relogio = setTimeout(function () {
        terminar(falhou, new Error("a verificação contra robôs falhou (código: " + codigo + "). Recarregue a página e tente de novo"));
      }, ESPERA_MAXIMA);
      id = turnstile.render(caixa, {
        sitekey: TURNSTILE_SITE, appearance: "interaction-only",
        callback: function (passe) { terminar(ok, passe); },
        "error-callback": function (erro) { codigo = erro; return true; },      // não desiste: ele tenta de novo até a espera máxima
        "before-interactive-callback": function () { clearTimeout(relogio); }   // esperando o clique da pessoa: sem pressa
      });
    });
  });
}

// O andamento vai no texto do próprio botão (<span class="rot">), como no Planejar pedal; a largura não muda
function dizerNoBotao(botao, texto) {
  botao.style.minWidth = botao.offsetWidth + "px";
  botao.querySelector(".rot").textContent = texto;
}

// Estados marcados: total, "Marcar todos" e download de todos de uma vez (um pedido com a lista, um link para cada)
(function () {
  var caixas = Array.prototype.slice.call(document.querySelectorAll(".estados input"));
  var botao = document.getElementById("baixar-marcados"), todos = document.getElementById("marcar-todos");
  var total = document.getElementById("marcados"), aviso = document.getElementById("situacao-marcados");
  var baixando = false, rotuloBaixar = botao.querySelector(".rot").textContent;
  function marcados() { return caixas.filter(function (c) { return c.checked; }).map(function (c) { return c.closest("li"); }); }
  var regioes = Array.prototype.slice.call(document.querySelectorAll(".regiao"));
  function caixasDa(regiao) { return Array.prototype.slice.call(regiao.querySelectorAll(".estados input")); }
  function contar() {
    var lis = marcados(), mb = lis.reduce(function (s, li) { return s + Number(li.dataset.bytes); }, 0) / 1048576;
    total.textContent = lis.length ? lis.length + (lis.length > 1 ? " estados, " : " estado, ") + Math.round(mb) + " MB" : "nenhum";
    botao.disabled = baixando || !lis.length;
    todos.textContent = lis.length === caixas.length ? "Desmarcar todos" : "Marcar todos";
    regioes.forEach(function (regiao) {            // região toda marcada, em parte (traço) ou nada
      var n = caixasDa(regiao).filter(function (c) { return c.checked; }).length, caixa = regiao.querySelector(".titulo input");
      caixa.checked = n === caixasDa(regiao).length; caixa.indeterminate = n > 0 && !caixa.checked;
    });
  }
  caixas.forEach(function (c) { c.addEventListener("change", contar); });
  // a caixa da região marca ou desmarca todos os estados dela
  regioes.forEach(function (regiao) {
    regiao.querySelector(".titulo input").addEventListener("change", function (e) {
      caixasDa(regiao).forEach(function (c) { c.checked = e.target.checked; });
      contar();
    });
  });
  var ver = document.getElementById("ver-detalhes");
  ver.addEventListener("click", function () {
    var lista = document.querySelector(".regioes");
    ver.textContent = lista.classList.toggle("com-detalhes") ? "Esconder códigos e MD5" : "Ver códigos e MD5";
  });
  todos.addEventListener("click", function () {
    var marcar = marcados().length !== caixas.length;
    caixas.forEach(function (c) { c.checked = marcar; });
    contar();
  });
  function esperar(ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); }
  function baixarLink(url) {
    var a = document.createElement("a"); a.href = url; a.download = ""; document.body.appendChild(a); a.click(); a.remove();
  }
  // um link por vez, com intervalo, para o navegador não juntar nem cancelar os downloads
  function baixarTodos(urls, i) {
    i = i || 0;
    if (i === urls.length) return Promise.resolve();
    dizerNoBotao(botao, urls.length > 1 ? "Baixando " + (i + 1) + " de " + urls.length + "…" : "Baixando…");
    baixarLink(urls[i]);
    return esperar(1500).then(function () { return baixarTodos(urls, i + 1); });
  }
  botao.addEventListener("click", function () {
    var arquivos = marcados().map(function (li) { return li.dataset.arquivo; });
    baixando = true; botao.disabled = true; aviso.textContent = ""; dizerNoBotao(botao, "Verificando…");
    passeTurnstile(aviso).then(function (passe) {
      return fetch("/api/mapa", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ arquivos: arquivos, t: passe }) });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok || !d.urls) throw new Error(d.erro || "o servidor não respondeu");
        try {                                              // o servidor aceita até 3 nomes (um por linha) por pedido
          for (var i = 0; i < arquivos.length; i += 3) {
            navigator.sendBeacon("/api/evento", arquivos.slice(i, i + 3).map(function (a) { return "download-" + a; }).join("\n"));
          }
        } catch (x) { /* o contador é opcional */ }
        if (d.urls.length > 1) aviso.textContent = "Se o navegador perguntar, permita vários downloads.";
        return baixarTodos(d.urls);
      });
    }).then(function () {
      dizerNoBotao(botao, "Pronto");                      // o navegador segue com os downloads dele
      return esperar(2000);
    }).catch(function (e) {
      aviso.textContent = "Não deu para baixar: " + e.message + ".";
    }).then(function () { baixando = false; dizerNoBotao(botao, rotuloBaixar); contar(); });
  });
  contar();
})();
