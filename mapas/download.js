// Download dos mapas para GPS, usado em mapas/igpsport-v1/ e mapas/igpsport-v3/:
// o botão de um arquivo só (button[data-arquivo]) e a lista de estados por região com marcação (.regioes).

// ---- Download: passa pelo Turnstile (verificador invisível do Cloudflare) e recebe um link temporário de /api/mapa ----
var TURNSTILE_SITE = "0x4AAAAAAGNGVgPs7BPx8ACv";               // a chave pública do widget "Brote na Trilha" (modo invisível)
var turnstileCarregado = null;
function passeTurnstile() {
  if (!turnstileCarregado) turnstileCarregado = new Promise(function (ok) {
    var sc = document.createElement("script"); sc.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit"; sc.async = true;
    sc.onload = function () { ok(!!window.turnstile); }; sc.onerror = function () { ok(false); }; document.head.appendChild(sc);
  });
  return turnstileCarregado.then(function (carregou) {
    if (!carregou) return "";
    return new Promise(function (ok) {
      var caixa = document.createElement("div"), feito = false;
      caixa.style.cssText = "position:fixed;left:-9999px;top:0"; document.body.appendChild(caixa);
      function fim(passe) {
        if (feito) return; feito = true;
        setTimeout(function () { try { turnstile.remove(id); } catch (x) { /* já saiu */ } caixa.remove(); }, 0);
        ok(passe || "");
      }
      var id = turnstile.render(caixa, { sitekey: TURNSTILE_SITE, callback: fim, "error-callback": function () { fim(""); } });
      setTimeout(function () { fim(""); }, 10000);
    });
  });
}

document.querySelectorAll("button[data-arquivo]").forEach(function (botao) {
  var aviso = botao.nextElementSibling;
  botao.addEventListener("click", function () {
    botao.disabled = true; aviso.textContent = "Verificando o navegador…";
    passeTurnstile().then(function (passe) {
      if (!passe) throw new Error("a verificação não respondeu: recarregue a página e tente de novo");
      return fetch("/api/mapa", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ arquivo: botao.dataset.arquivo, t: passe }) });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok || !d.url) throw new Error(d.erro || "o servidor não respondeu");
        aviso.textContent = "O download vai começar. O link vale por 6 horas, se precisar retomar.";
        // conta o download como evento no GoatCounter (se o script dele carregou)
        if (window.goatcounter && window.goatcounter.count)
          window.goatcounter.count({ path: "download-" + botao.dataset.arquivo, title: "Download do mapa", event: true });
        location.href = d.url;
      });
    }).catch(function (e) {
      aviso.textContent = "Não deu para baixar: " + e.message + ".";
    }).then(function () { botao.disabled = false; });
  });
});

// Estados marcados: total, "Marcar todos" e download de todos de uma vez (um pedido com a lista, um link para cada)
(function () {
  var caixas = Array.prototype.slice.call(document.querySelectorAll(".estados input"));
  var botao = document.getElementById("baixar-marcados"), todos = document.getElementById("marcar-todos");
  var total = document.getElementById("marcados"), aviso = document.getElementById("situacao-marcados");
  function marcados() { return caixas.filter(function (c) { return c.checked; }).map(function (c) { return c.closest("li"); }); }
  var regioes = Array.prototype.slice.call(document.querySelectorAll(".regiao"));
  function caixasDa(regiao) { return Array.prototype.slice.call(regiao.querySelectorAll(".estados input")); }
  function contar() {
    var lis = marcados(), mb = lis.reduce(function (s, li) { return s + Number(li.dataset.bytes); }, 0) / 1048576;
    total.textContent = lis.length ? lis.length + (lis.length > 1 ? " estados, " : " estado, ") + Math.round(mb) + " MB" : "nenhum";
    botao.disabled = !lis.length;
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
  botao.addEventListener("click", function () {
    var arquivos = marcados().map(function (li) { return li.dataset.arquivo; });
    botao.disabled = true; aviso.textContent = "Verificando o navegador…";
    passeTurnstile().then(function (passe) {
      if (!passe) throw new Error("a verificação não respondeu: recarregue a página e tente de novo");
      return fetch("/api/mapa", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ arquivos: arquivos, t: passe }) });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok || !d.urls) throw new Error(d.erro || "o servidor não respondeu");
        aviso.textContent = d.urls.length > 1
          ? "Os " + d.urls.length + " downloads vão começar, um depois do outro. Se o navegador perguntar, permita vários downloads. Os links valem por 6 horas."
          : "O download vai começar. O link vale por 6 horas, se precisar retomar.";
        if (window.goatcounter && window.goatcounter.count)
          arquivos.forEach(function (a) { window.goatcounter.count({ path: "download-" + a, title: "Download do mapa", event: true }); });
        // um link por vez, com intervalo, para o navegador não juntar nem cancelar os downloads
        d.urls.forEach(function (url, i) {
          setTimeout(function () {
            var a = document.createElement("a"); a.href = url; a.download = ""; document.body.appendChild(a); a.click(); a.remove();
          }, i * 1500);
        });
      });
    }).catch(function (e) {
      aviso.textContent = "Não deu para baixar: " + e.message + ".";
    }).then(function () { botao.disabled = !marcados().length; });
  });
  contar();
})();
