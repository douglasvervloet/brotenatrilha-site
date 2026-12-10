// Mini formulário "Testou no seu aparelho?" (mapas/igpsport-v1/ e -v3/): manda a resposta para /api/relato.
// Usa o passeTurnstile() e o dizerNoBotao() do download.js, que é carregado antes.
(function () {
  var formulario = document.getElementById("relato"), aviso = document.getElementById("situacao-relato");
  var botao = formulario.querySelector("button");

  // a lista de firmware muda com o aparelho (mapas/firmwares.json, da versão mais nova para a mais velha)
  var versoes = {};
  function listarFirmwares() {
    var daVez = versoes[formulario.aparelho.value] || [], lista = formulario.firmware;
    lista.length = 1;                                     // fica só o "Não sei"
    daVez.forEach(function (v, i) { lista.add(new Option(i ? v : v + " (a mais nova)", v)); });
    lista.add(new Option("Outro (escreva no comentário)", "outro"));
  }
  formulario.aparelho.addEventListener("change", listarFirmwares);
  formulario.closest("details").addEventListener("toggle", function () {      // só baixa a lista quando a pessoa abre o formulário
    fetch("/mapas/firmwares.json").then(function (r) { return r.json(); }).then(function (d) { versoes = d; listarFirmwares(); })
      .catch(function () { /* sem a lista, ficam "Não sei" e "Outro" */ });
  }, { once: true });
  listarFirmwares();

  // a tabela de aparelhos mostra o resultado dos testes dos visitantes (só aparelhos com 2 ou mais)
  fetch("/api/relato").then(function (r) { return r.json(); }).then(function (lista) {
    lista.forEach(function (a) {
      var onde = document.querySelector('[data-testes="' + a.aparelho + '"]');
      if (onde) onde.textContent = "funcionou em " + a.funcionou + " de " + a.testes + " testes de visitantes" + (a.problemas ? " (" + a.problemas + " com problema)" : "");
    });
  }).catch(function () { /* sem os números, a tabela fica como está */ });

  formulario.addEventListener("submit", function (e) {
    e.preventDefault();
    botao.disabled = true; aviso.textContent = ""; dizerNoBotao(botao, "Verificando…");
    passeTurnstile(aviso).then(function (passe) {
      dizerNoBotao(botao, "Enviando…");
      return fetch("/api/relato", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ aparelho: formulario.aparelho.value, firmware: formulario.firmware.value, resultado: formulario.resultado.value, comentario: formulario.comentario.value, t: passe }) });
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.erro || "o servidor não respondeu");
        formulario.hidden = true; aviso.textContent = "Recebido. Obrigado por contar!";
      });
    }).catch(function (erro) {
      aviso.textContent = "Não deu para enviar: " + erro.message + ".";
    }).then(function () { botao.disabled = false; dizerNoBotao(botao, "Enviar"); });
  });
})();
