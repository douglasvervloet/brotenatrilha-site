<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="max-image-preview:large">
<title>{{TITULO}}</title>
<meta name="description" content="{{DESCRICAO}}">
<link rel="canonical" href="{{URL}}">
<link rel="alternate" type="application/rss+xml" title="Brote na Trilha: pedais" href="/pedais/feed.xml">
<meta name="theme-color" content="#1f8448">
<meta property="og:type" content="website">
<meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="Brote na Trilha">
<meta property="og:title" content="{{TITULO}} | Brote na Trilha">
<meta property="og:description" content="Percurso, distância, subida e o vídeo de cada pedal do canal.">
<meta property="og:url" content="{{URL}}">
<meta property="og:image" content="https://brotenatrilha.com.br/compartilhar.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon.png?v=2">
<link rel="icon" type="image/png" sizes="512x512" href="/icone-512.png?v=2">
<link rel="shortcut icon" href="/favicon.ico?v=2">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2">
<style>
  :root { --verde: #1f8448; --verde-escuro: #176a39; --verde-fundo: #0f4a28; --ambar: #e8a33d; --fundo: #f6f3ea; --cartao: #fff; --texto: #1c2a22; --suave: #4d5e53; --linha: #dcd8c9; --mapa: #1b4a30; --barra: #1f8448; }
  @media (prefers-color-scheme: dark) { :root { --fundo: #0f1a13; --cartao: #172a1e; --texto: #e9f0ea; --suave: #a9bbae; --linha: #284534; --mapa: #12331f; --barra: #4fa56f; } }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body { margin: 0; background: var(--fundo); color: var(--texto); font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.6; -webkit-font-smoothing: antialiased; }
  a { color: inherit; }
  :focus-visible { outline: 3px solid var(--ambar); outline-offset: 3px; border-radius: 4px; }
  .miolo { width: min(1080px, 100% - 32px); margin-inline: auto; }
  header { background: linear-gradient(180deg, var(--verde), var(--verde-fundo)); color: #fff; padding: 18px 0 38px; }
  header a { color: #fff; text-decoration: none; font-weight: 600; opacity: .9; }
  header a:hover { opacity: 1; text-decoration: underline; }
  h1 { margin: 22px 0 0; font-size: clamp(2rem, 6vw, 3rem); line-height: 1.1; letter-spacing: -.5px; }
  header p { margin: 10px 0 0; color: #dcebe0; max-width: 60ch; }
  .resumo { margin-top: 14px !important; color: var(--ambar) !important; font-weight: 700; font-variant-numeric: tabular-nums; }
  main { padding: 10px 0 56px; }
  .ano { margin: 38px 0 14px; font-size: 1.6rem; }
  .ano::after { content: ""; display: block; width: 52px; height: 4px; border-radius: 2px; background: var(--ambar); margin-top: 8px; }

  /* busca e filtros */
  .filtros { margin: 34px 0 0; display: grid; gap: 12px; }
  .filtros input { width: 100%; font: inherit; padding: 12px 18px; border-radius: 999px; border: 2px solid var(--linha); background: var(--cartao); color: var(--texto); }
  .filtros input:focus { border-color: var(--verde); outline: none; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { font: inherit; font-weight: 600; font-size: .9rem; cursor: pointer; padding: 7px 15px; border-radius: 999px; background: var(--cartao); color: var(--texto); border: 2px solid var(--linha); }
  .chip:hover { border-color: var(--verde); }
  .chip[aria-pressed="true"] { background: var(--verde); border-color: var(--verde); color: #fff; }
  .anos { display: flex; flex-wrap: wrap; gap: 8px; margin: 26px 0 4px; }
  .anos a { font-weight: 600; font-size: .9rem; padding: 7px 15px; border-radius: 999px; background: var(--cartao); color: var(--texto); border: 2px solid var(--linha); text-decoration: none; }
  .anos a:hover { border-color: var(--verde); }
  .anos a[aria-current="page"] { background: var(--verde); border-color: var(--verde); color: #fff; }
  .anos small { opacity: .75; font-weight: 400; margin-left: 4px; }
  .anos a[aria-current="page"] small { opacity: 1; }
  #contagem { margin: 0; color: var(--suave); font-size: .9rem; }
  .barra-filtros { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .barra-filtros input { flex: 1 1 240px; width: auto; min-width: 0; }
  .grupo-btn { display: inline-flex; align-items: center; gap: 8px; font: inherit; font-weight: 700; font-size: .92rem; cursor: pointer; padding: 10px 18px; border-radius: 999px; background: var(--cartao); color: var(--texto); border: 2px solid var(--linha); }
  .grupo-btn svg { width: 17px; height: 17px; flex: none; }
  .grupo-btn:hover, .grupo-btn[aria-expanded="true"] { border-color: var(--verde); }
  .grupo-btn .cont { display: inline-block; min-width: 20px; padding: 0 6px; border-radius: 999px; background: var(--verde); color: #fff; font-size: .75rem; line-height: 20px; text-align: center; }
  .grupo-btn .cont[hidden] { display: none; }
  .painel-filtros { display: grid; gap: 14px; padding: 16px 18px; background: var(--cartao); border: 1px solid var(--linha); border-radius: 16px; }
  .painel-filtros[hidden] { display: none; }
  .painel-filtros h3 { margin: 0 0 6px; font-size: .75rem; letter-spacing: .6px; text-transform: uppercase; color: var(--suave); }
  .painel-filtros .nota-painel { margin: 0; font-size: .88rem; color: var(--suave); }
  .linha-contagem { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
  .limpar { font: inherit; font-weight: 700; font-size: .85rem; cursor: pointer; padding: 4px 12px; border-radius: 999px; background: transparent; color: var(--texto); border: 1px solid var(--linha); }
  .limpar[hidden] { display: none; }
  .limpar:hover { border-color: var(--verde); }

  .seletores { display: flex; flex-wrap: wrap; gap: 10px 18px; }
  .seletores label { display: flex; align-items: center; gap: 8px; font-size: .9rem; color: var(--suave); }
  .seletores select { font: inherit; padding: 8px 14px; border-radius: 999px; border: 2px solid var(--linha); background: var(--cartao); color: var(--texto); max-width: 70vw; }
  .seletores select:focus { border-color: var(--verde); outline: none; }
  .cidades { margin: 2px 0 0; color: var(--suave); font-size: .85rem; line-height: 1.4; }
  .cidades b { color: var(--texto); }

  .grade { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 18px; }
  .pedal[hidden], .bloco-ano[hidden] { display: none; }
  .pedal { background: var(--cartao); border: 1px solid var(--linha); border-radius: 16px; overflow: hidden; display: flex; flex-direction: column; }
  .mapa-link { display: block; text-decoration: none; }
  /* a imagem do cartão: a capa do vídeo (padrão) ou o mapa, trocados pelo botão de cada cartão */
  .imagem { position: relative; }
  .capa { display: block; aspect-ratio: 16 / 9; background: #1d2a22; overflow: hidden; }   /* a proporção da capa do YouTube: não corta as laterais */
  .capa img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .pedal:not(.sem-capa) .mapa-link .mapa { display: none; aspect-ratio: 16 / 9; }   /* o mapa ocupa a mesma caixa da capa: o cartão não muda de altura ao trocar */
  .pedal.ver-mapa .capa { display: none; }
  .pedal.ver-mapa .mapa-link .mapa { display: block; }
  .pedal.ver-mapa .mapa-link .mapa.vazio { display: grid; }
  .alterna { position: absolute; right: 10px; top: 50%; transform: translateY(-50%);   /* no meio, à direita: o texto das capas costuma ficar em cima e embaixo */ font: inherit; font-weight: 600; font-size: .78rem; cursor: pointer; padding: 5px 12px; display: inline-flex; align-items: center; gap: 6px; border-radius: 999px;
    background: rgba(12, 22, 16, .78); color: #fff; border: 1px solid rgba(255, 255, 255, .35); backdrop-filter: blur(4px); }
  .alterna svg { width: 14px; height: 14px; flex: none; }
  .alterna:hover { background: rgba(12, 22, 16, .92); border-color: #fff; }
  .alterna:focus-visible { outline: 2px solid var(--ambar, #e8a33d); outline-offset: 2px; }
  .alterna[hidden] { display: none; }
  .mapa { display: block; width: 100%; aspect-ratio: 400 / 240; background: var(--mapa); }
  .mapa path { fill: none; stroke: #d6004f; stroke-width: 3; stroke-linecap: round; stroke-linejoin: round; }
  .mapa.com-fundo { position: relative; aspect-ratio: 5 / 3; background: #cfe0c4; overflow: hidden; }
  .mapa.com-fundo img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .mapa.com-fundo svg { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; background: none; }
  .mapa.com-fundo .halo { stroke: #ffffff; stroke-width: 8; opacity: .9; }
  .mapa.com-fundo .linha { stroke: #d6004f; stroke-width: 4.5; }
  .mapa.vazio { display: grid; place-items: center; color: #7fa68d; font-size: .9rem; }
  .corpo { padding: 16px 18px 18px; display: flex; flex-direction: column; gap: 4px; flex: 1; }
  h3 { margin: 0; font-size: 1.12rem; line-height: 1.3; }
  h3 a { text-decoration: none; }
  h3 a:hover { text-decoration: underline; }
  .data { margin: 0; color: var(--suave); font-size: .9rem; }
  .por-cidade { margin: 14px 0 0; line-height: 1.9; }
  .por-cidade a { color: inherit; }
  .planejar-atalho { align-self: flex-start; display: inline-flex; align-items: center; gap: 7px; margin-top: 10px; padding: 6px 14px; border: 2px solid var(--linha); border-radius: 999px; font-size: .85rem; font-weight: 700; color: var(--texto); text-decoration: none; }
  .planejar-atalho:hover { border-color: var(--verde); }
  .planejar-atalho svg { width: 15px; height: 15px; flex: none; }
  dl { margin: 10px 0 0; display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  dl div { text-align: center; }
  dt { font-size: .68rem; letter-spacing: .5px; text-transform: uppercase; color: var(--suave); }
  dd { margin: 2px 0 0; font-weight: 700; font-size: .95rem; font-variant-numeric: tabular-nums; }
  .links { margin: auto 0 0; padding-top: 14px; display: flex; flex-wrap: wrap; gap: 10px; }
  .botao { display: inline-block; padding: 8px 16px; border-radius: 999px; background: var(--verde); color: #fff; font-weight: 700; font-size: .9rem; text-decoration: none; transition: background .15s ease; }
  .botao:hover { background: var(--verde-escuro); }
  .botao.claro { background: transparent; color: var(--texto); border: 2px solid var(--linha); padding: 6px 14px; }
  .botao.claro:hover { border-color: var(--verde); }
  .nota { margin-top: 36px; color: var(--suave); font-size: .88rem; }
  footer { background: var(--verde-fundo); color: #cfe0d3; padding: 28px 0; font-size: .92rem; }
  footer .miolo { display: flex; flex-wrap: wrap; gap: 10px 26px; justify-content: space-between; }
  footer a { color: #fff; }
  footer .strava { display: inline-block; background: #fff; border-radius: 6px; padding: 6px 10px; line-height: 0; }
  footer .strava img { height: 20px; width: auto; display: block; }
  @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } .botao { transition: none; } }
</style>
</head>
<body>
<header>
  <div class="miolo">
    <a href="/">&larr; Brote na Trilha</a>
    <h1>{{TITULO}}</h1>
    <p>Todos os pedais do canal, com o percurso, os números e o vídeo de cada um.</p>
    <p class="resumo">{{RESUMO}}</p>
    <p><a href="/pedais/mapa/">Ver todos os percursos no mapa &rarr;</a> &nbsp;·&nbsp; <a href="/subidas/">Subidas dos pedais &rarr;</a></p>
  </div>
</header>

<main class="miolo">
  <nav class="anos" aria-label="Pedais por ano">{{NAV_ANOS}}</nav>
  <div class="filtros" id="filtros" hidden>
    <div class="barra-filtros">
      <input type="search" id="busca" placeholder="Buscar pelo nome do pedal" aria-label="Buscar pelo nome do pedal" autocomplete="off">
      <button type="button" class="grupo-btn" id="g-mun" aria-expanded="false" aria-controls="p-mun"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>Municípios<span class="cont" hidden>0</span></button>
      <button type="button" class="grupo-btn" id="g-outros" aria-expanded="false" aria-controls="p-outros"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/></svg>Filtros<span class="cont" hidden>0</span></button>
    </div>
    <div class="painel-filtros" id="p-mun" hidden>
      <div class="seletores">
        <label>Passa por <select id="passa"><option value="">Qualquer cidade</option>{{OPCOES_PASSA}}</select></label>
        <label>Sai de <select id="sai"><option value="">Qualquer cidade</option>{{OPCOES_SAI}}</select></label>
        <label>Chega em <select id="chega"><option value="">Qualquer cidade</option>{{OPCOES_CHEGA}}</select></label>
      </div>
      <p class="nota-painel"><a href="#por-cidade">Ver a página de cada cidade</a></p>
    </div>
    <div class="painel-filtros" id="p-outros" hidden>
      <div><h3>Distância</h3><div class="chips" role="group" aria-label="Filtrar por distância">
        <button type="button" class="chip" data-filtro="dist" data-valor="todas" aria-pressed="true">Todas</button>
        <button type="button" class="chip" data-filtro="dist" data-valor="ate50" aria-pressed="false">Até 50 km</button>
        <button type="button" class="chip" data-filtro="dist" data-valor="50a100" aria-pressed="false">50 a 100 km</button>
        <button type="button" class="chip" data-filtro="dist" data-valor="mais100" aria-pressed="false">Mais de 100 km</button>
      </div></div>
      <div class="seletores">
        <label>Subida <select id="subida"><option value="">Qualquer</option><option value="1">Cat 4 ou mais dura</option><option value="2">Cat 3 ou mais dura</option><option value="3">Cat 2 ou mais dura</option><option value="4">Cat 1 ou HC</option></select></label>
        <label>Terreno <select id="terreno"><option value="">Qualquer</option><option value="asfalto">Asfalto</option><option value="misto">Misto</option><option value="terra">Terra</option></select></label>
      </div>
    </div>
    <div class="linha-contagem"><p id="contagem" role="status" aria-live="polite"></p><button type="button" class="limpar" id="limpar" hidden>Limpar filtros</button></div>
  </div>

{{CONTEUDO}}
  <nav id="por-cidade" aria-label="Pedais por cidade"><!--CIDADES--><!--/CIDADES--></nav>
  <p class="nota">Nos pedais que saem de perto de casa, o traçado não mostra o começo nem o fim. Dados do Strava, atualizados todos os dias. Mapas: © OpenStreetMap contributors, SRTM | estilo © OpenTopoMap (CC-BY-SA). Última atualização: {{ATUALIZADO}}.</p>
</main>

<footer>
  <div class="miolo">
    <span>© <span id="ano">2026</span> Brote na Trilha</span>
    <span><a href="/privacidade/">Política de privacidade</a> · <a href="/">Voltar ao site</a></span>
    <a class="strava" href="https://www.strava.com" target="_blank" rel="noopener"><img src="/strava_powered_by.png" width="197" height="20" alt="Powered by Strava" loading="lazy" decoding="async"></a>
  </div>
</footer>
<script>
  document.getElementById("ano").textContent = new Date().getFullYear();

  // Cada cartão mostra a capa do vídeo e tem o seu botão para ver o mapa (sem JavaScript fica a capa)
  var ICONE_MAPA_JS = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/></svg>', ICONE_CAPA_JS = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9.5v5l4.5-2.5z"/></svg>';
  [].forEach.call(document.querySelectorAll(".pedal .alterna"), function (botao) {
    botao.hidden = false;
    botao.addEventListener("click", function () {
      var cartao = botao.closest(".pedal");
      var mapa = cartao.classList.toggle("ver-mapa");
      botao.innerHTML = mapa ? ICONE_CAPA_JS + "Ver capa" : ICONE_MAPA_JS + "Ver mapa";
      botao.setAttribute("aria-pressed", String(mapa));
      botao.setAttribute("aria-label", mapa ? "Ver capa do vídeo deste pedal" : "Ver mapa deste pedal");
    });
  });

  // Busca e filtros (sem JavaScript a lista aparece inteira)
  (function () {
    var filtros = document.getElementById("filtros"), busca = document.getElementById("busca");
    if (!filtros || !busca) return;
    filtros.hidden = false;
    var cartoes = [].slice.call(document.querySelectorAll(".pedal"));
    var PADRAO = { dist: "todas", texto: "", passa: "", sai: "", chega: "", subida: "", terreno: "" };
    var estado = JSON.parse(JSON.stringify(PADRAO));
    function norm(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
    // os dois grupos: um painel aberto de cada vez; o botão mostra quantos filtros do grupo estão ligados
    var GRUPOS = [["g-mun", "p-mun", ["passa", "sai", "chega"]], ["g-outros", "p-outros", ["dist", "subida", "terreno"]]];
    function abrirGrupo(id) {
      GRUPOS.forEach(function (g) {
        var abrir = g[0] === id && document.getElementById(g[1]).hidden;
        document.getElementById(g[1]).hidden = !abrir;
        document.getElementById(g[0]).setAttribute("aria-expanded", String(abrir));
      });
    }
    GRUPOS.forEach(function (g) { document.getElementById(g[0]).addEventListener("click", function () { abrirGrupo(g[0]); }); });
    function atualizarGrupos() {
      var total = 0;
      GRUPOS.forEach(function (g) {
        var n = g[2].filter(function (k) { return estado[k] !== PADRAO[k]; }).length, c = document.querySelector("#" + g[0] + " .cont");
        c.textContent = String(n); c.hidden = !n; total += n;
      });
      document.getElementById("limpar").hidden = !(total || estado.texto);
    }
    function aplicar() {
      var visiveis = 0;
      cartoes.forEach(function (c) {
        var km = parseFloat(c.dataset.km);
        var okDist = estado.dist === "todas" || (estado.dist === "ate50" && km < 50) ||
          (estado.dist === "50a100" && km >= 50 && km <= 100) || (estado.dist === "mais100" && km > 100);
        var okTexto = !estado.texto || c.dataset.nome.indexOf(estado.texto) !== -1;
        var okPassa = !estado.passa || c.dataset.passa.indexOf("|" + estado.passa + "|") !== -1;
        var okSai = !estado.sai || c.dataset.sai === estado.sai;
        var okChega = !estado.chega || c.dataset.chega === estado.chega;
        // a subida mais dura do pedal tem a categoria pedida ou uma mais dura
        var okSubida = !estado.subida || parseInt(c.dataset.subida || "0", 10) >= parseInt(estado.subida, 10);
        var okTerreno = !estado.terreno || c.dataset.terreno === estado.terreno;   // o pedal cujo piso ainda não foi lido só aparece em "Qualquer"
        var ok = okDist && okTexto && okPassa && okSai && okChega && okSubida && okTerreno;
        c.hidden = !ok;
        if (ok) visiveis++;
      });
      [].forEach.call(document.querySelectorAll(".bloco-ano"), function (b) { b.hidden = !b.querySelector(".pedal:not([hidden])"); });
      document.getElementById("contagem").textContent = visiveis + " de " + cartoes.length + " pedais";
      atualizarGrupos();
    }
    busca.addEventListener("input", function () { estado.texto = norm(busca.value.trim()); aplicar(); });
    ["passa", "sai", "chega", "subida", "terreno"].forEach(function (id) {
      document.getElementById(id).addEventListener("change", function (e) { estado[id] = e.target.value; aplicar(); });
    });
    function marcarChips(grupo, valor) {
      [].forEach.call(document.querySelectorAll('.chip[data-filtro="' + grupo + '"]'), function (c) { c.setAttribute("aria-pressed", String(c.dataset.valor === valor)); });
    }
    [].forEach.call(document.querySelectorAll(".chip"), function (chip) {
      chip.addEventListener("click", function () { estado[chip.dataset.filtro] = chip.dataset.valor; marcarChips(chip.dataset.filtro, chip.dataset.valor); aplicar(); });
    });
    document.getElementById("limpar").addEventListener("click", function () {
      estado = JSON.parse(JSON.stringify(PADRAO)); busca.value = "";
      ["passa", "sai", "chega", "subida", "terreno"].forEach(function (id) { document.getElementById(id).value = ""; });
      marcarChips("dist", "todas");
      aplicar();
    });
    aplicar();
  })();
</script>
<script data-goatcounter="https://brotenatrilha.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
