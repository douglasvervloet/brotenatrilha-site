// Mini formulário "Testou no seu aparelho?" (mapas/igpsport-v1/ e -v3/): manda a resposta para /api/relato.
// Usa o passeTurnstile() do download.js, que é carregado antes.
(function () {
  var formulario = document.getElementById("relato"), aviso = document.getElementById("situacao-relato");
  var botao = formulario.querySelector("button");
  formulario.addEventListener("submit", function (e) {
    e.preventDefault();
    botao.disabled = true; aviso.textContent = "Enviando…";
    passeTurnstile().then(function (passe) {
      if (!passe) throw new Error("a verificação não respondeu: recarregue a página e tente de novo");
      return fetch("/api/relato", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ aparelho: formulario.aparelho.value, firmware: formulario.firmware.value, resultado: formulario.resultado.value, comentario: formulario.comentario.value, t: passe }) });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.erro || "o servidor não respondeu");
        formulario.hidden = true; aviso.textContent = "Recebido. Obrigado por contar!";
      });
    }).catch(function (erro) {
      aviso.textContent = "Não deu para enviar: " + erro.message + ".";
    }).then(function () { botao.disabled = false; });
  });
})();
