<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="max-image-preview:large">
<title>{{TITULO}} | Pedais | Brote na Trilha</title>
<meta name="description" content="{{DESCRICAO_META}}">
<link rel="canonical" href="{{URL}}">
<link rel="alternate" type="application/rss+xml" title="Brote na Trilha: pedais" href="/pedais/feed.xml">
<meta name="theme-color" content="#1f8448">
<meta property="og:type" content="article">
<meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="Brote na Trilha">
<meta property="og:title" content="{{TITULO}} | Brote na Trilha">
<meta property="og:description" content="{{DESCRICAO_META}}">
<meta property="og:url" content="{{URL}}">
<meta property="og:image" content="{{OG_IMAGE}}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:image" content="{{OG_IMAGE}}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon.png?v=2">
<link rel="icon" type="image/png" sizes="512x512" href="/icone-512.png?v=2">
<link rel="shortcut icon" href="/favicon.ico?v=2">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2">
{{JSONLD}}<style>
  :root { --verde: #1f8448; --verde-escuro: #176a39; --verde-fundo: #0f4a28; --ambar: #e8a33d; --fundo: #f6f3ea; --cartao: #fff; --texto: #1c2a22; --suave: #4d5e53; --linha: #dcd8c9; --mapa: #1b4a30; }
  @media (prefers-color-scheme: dark) { :root { --fundo: #0f1a13; --cartao: #172a1e; --texto: #e9f0ea; --suave: #a9bbae; --linha: #284534; --mapa: #12331f; } }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--fundo); color: var(--texto); font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.65; -webkit-font-smoothing: antialiased; }
  a { color: inherit; }
  :focus-visible { outline: 3px solid var(--ambar); outline-offset: 3px; border-radius: 4px; }
  .miolo { width: min(860px, 100% - 32px); margin-inline: auto; }
  header { background: linear-gradient(180deg, var(--verde), var(--verde-fundo)); color: #fff; padding: 18px 0 34px; }
  header a { color: #fff; text-decoration: none; font-weight: 600; opacity: .9; }
  header a:hover { opacity: 1; text-decoration: underline; }
  h1 { margin: 20px 0 0; font-size: clamp(1.8rem, 5.5vw, 2.7rem); line-height: 1.15; letter-spacing: -.4px; }
  .data { margin: 8px 0 0; color: #dcebe0; }
  header .cidades { margin: 8px 0 0; color: #dcebe0; font-size: .98rem; }
  header .cidades b { color: #fff; }
  main { padding: 28px 0 40px; }
  .mapa { display: block; margin-top: 28px; width: 100%; aspect-ratio: 5 / 3; background: var(--mapa); border-radius: 16px; overflow: hidden; }
  .mapa.com-fundo { position: relative; background: #cfe0c4; box-shadow: 0 14px 36px rgba(20, 50, 30, .22); }
  .mapa.com-fundo img { display: block; width: 100%; height: 100%; object-fit: cover; }
  .mapa.com-fundo svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .mapa path { fill: none; stroke: #d6004f; stroke-width: 3; stroke-linecap: round; stroke-linejoin: round; }
  .mapa.com-fundo path { stroke-linecap: round; stroke-linejoin: round; }
  .mapa.com-fundo .halo { stroke: #ffffff; stroke-width: 8; opacity: .9; }
  .mapa.com-fundo .linha { stroke: #d6004f; stroke-width: 4.5; }
  .mapa.vazio { display: grid; place-items: center; color: #7fa68d; }
  .mapa.com-piso .linha { stroke: transparent; }
  .mapa.com-fundo .piso { stroke-width: 4.5; }
  /* o piso no traçado: mais específico que o ".mapa path" de sempre (o magenta) */
  .mapa path.piso-asfalto { stroke: #d6004f; }
  .mapa path.piso-calcamento { stroke: #6b2fa8; }
  .mapa path.piso-terra { stroke: #141414; }
  .mapa path.piso-sem-info { stroke: #8f897c; stroke-dasharray: 6 5; }
  .piso-resumo .piso-asfalto { background: #d6004f; }
  .piso-resumo .piso-calcamento { background: #6b2fa8; }
  .piso-resumo .piso-terra { background: #141414; }
  .piso-resumo .piso-sem-info { background: repeating-linear-gradient(90deg, #8f897c 0 5px, transparent 5px 9px); }
  @media (prefers-color-scheme: dark) { .piso-resumo .piso-terra { background: #e9f0ea; } }
  .piso-resumo { margin: 12px 0 0; display: flex; flex-wrap: wrap; gap: 6px 16px; align-items: center; background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; padding: 10px 14px; }
  .piso-resumo ul { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 4px 18px; font-variant-numeric: tabular-nums; }
  .piso-resumo li { display: inline-flex; align-items: center; gap: 8px; }
  .piso-resumo .amostra { display: inline-block; width: 22px; height: 5px; border-radius: 3px; }
  .perfil .subida { opacity: .75; }
  .perfil .numero-subida circle { stroke: #fff; stroke-width: 2; }
  .perfil .numero-subida text { font-family: inherit; font-size: 12px; font-weight: 800; }
  .subidas { margin-top: 28px; display: flex; flex-direction: column; gap: 12px; }
  .titulo-subidas { display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: baseline; justify-content: space-between; }
  .titulo-subidas h2 { margin: 0; font-size: 1.2rem; }
  .titulo-subidas span { color: var(--suave); font-weight: 600; }
  .subida { background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  .topo-subida { display: flex; flex-wrap: wrap; gap: 10px 12px; align-items: center; }
  .topo-subida > div { flex: 1 1 160px; min-width: 0; }
  .topo-subida h3 { margin: 0; font-size: 1.05rem; line-height: 1.25; }
  .topo-subida p { margin: 0; color: var(--suave); font-size: .9rem; }
  .topo-subida .bola { flex: 0 0 auto; width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: 800; }
  .topo-subida .categoria { display: inline-flex; align-items: center; min-height: 28px; padding: 0 12px; border-radius: 999px; font-size: .88rem; font-weight: 800; white-space: nowrap; }
  .grafico-subida { position: relative; height: 90px; background: var(--fundo); border-radius: 10px; padding: 10px 8px 0; box-sizing: border-box; }
  .grafico-subida .colunas, .grafico-subida svg { position: absolute; left: 8px; right: 8px; top: 10px; bottom: 0; width: calc(100% - 16px); height: calc(100% - 10px); }
  .grafico-subida .colunas { display: flex; align-items: flex-end; gap: 1px; }
  .grafico-subida .colunas span { flex: 1 1 0; min-width: 0; }
  .grafico-subida svg { overflow: visible; }
  .grafico-subida polyline { fill: none; stroke: var(--texto); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; }
  .numeros-subida { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; }
  .numeros-subida span { display: block; font-size: .72rem; color: var(--suave); }
  .numeros-subida b { font-variant-numeric: tabular-nums; }
  @media (max-width: 620px) { .numeros-subida { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
  .legenda-subidas { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: .82rem; color: var(--suave); }
  .legenda-subidas li { display: inline-flex; align-items: center; gap: 6px; }
  .legenda-subidas span { width: 14px; height: 14px; border-radius: 4px; }
  .nota-subidas { margin: 0; font-size: .78rem; color: var(--suave); }
  .perfil { margin: 14px 0 0; background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; padding: 10px 8px 6px; }
  .perfil .rolagem { overflow-x: auto; }
  .perfil svg { display: block; width: 100%; min-width: 560px; height: auto; }
  .perfil .grade { stroke: var(--linha); stroke-width: 1; }
  .perfil .eixo { fill: var(--suave); font-family: inherit; font-size: 14px; }
  .perfil .area { fill: var(--verde); opacity: .22; }
  .perfil .altitude { fill: none; stroke: var(--verde); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
  @media (prefers-color-scheme: dark) { .perfil .area { fill: #7fcf9d; opacity: .25; } .perfil .altitude { stroke: #7fcf9d; } }
  .perfil { position: relative; }
  .perfil svg { cursor: crosshair; }
  .perfil svg [hidden] { display: none; }
  .perfil .cursor { stroke: var(--suave); stroke-width: 1.5; stroke-dasharray: 4 3; }
  .perfil .ponto-perfil { fill: #e8a33d; stroke: #fff; stroke-width: 2; }
  .perfil .dica { position: absolute; top: 4px; padding: 3px 9px; border-radius: 8px; background: var(--texto); color: var(--fundo); font-size: .78rem; font-weight: 700; white-space: nowrap; pointer-events: none; font-variant-numeric: tabular-nums; }
  .mapa .marcador { fill: #e8a33d; stroke: #fff; stroke-width: 3; pointer-events: none; }
  .perfil figcaption { margin: 2px 6px 4px; font-size: .78rem; color: var(--suave); }
  .credito { margin: 8px 0 0; font-size: .78rem; color: var(--suave); }
  dl { margin: 22px 0 0; display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  dl div { background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; padding: 14px 8px; text-align: center; }
  dt { font-size: .72rem; letter-spacing: .6px; text-transform: uppercase; color: var(--suave); }
  dd { margin: 4px 0 0; font-weight: 800; font-size: clamp(1.05rem, 3.4vw, 1.4rem); font-variant-numeric: tabular-nums; }
  .clima { margin-top: 28px; }
  .clima h2 { margin: 0 0 10px; font-size: 1.2rem; }
  .clima-grade { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .clima-grade div { background: var(--cartao); border: 1px solid var(--linha); border-radius: 12px; padding: 9px 14px; }
  .clima-grade small { display: block; color: var(--suave); font-size: .8rem; }
  .clima-grade strong { display: inline-block; margin: 0 10px 0 0; font-size: 1.35rem; font-variant-numeric: tabular-nums; }
  .clima-grade span { display: block; color: var(--suave); font-size: .9rem; }
  .clima-grade .ceu { display: inline-block; color: var(--texto); font-weight: 600; }
  .grafico-rolagem { margin-top: 14px; overflow-x: auto; background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; padding: 10px 6px 4px; }
  .grafico-clima { display: block; width: 100%; min-width: 520px; height: auto; }
  .grafico-clima text { fill: var(--suave); font-family: inherit; font-size: 12px; }
  .grafico-clima .titulo-painel { fill: var(--texto); font-weight: 700; font-size: 12.5px; }
  .grafico-clima .valor { font-size: 11px; fill: var(--texto); }
  .grafico-clima .grade { stroke: var(--linha); stroke-width: 1; }
  .grafico-clima .banda { fill: #e8a33d; opacity: .14; }
  .grafico-clima .serie { fill: none; stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round; }
  .grafico-clima polyline.serie.temp { fill: none; stroke: #e8a33d; }
  .grafico-clima polyline.serie.sens { fill: none; stroke: #d6004f; stroke-dasharray: 6 5; }
  .grafico-clima circle.ponto.temp { fill: #e8a33d; stroke: none; }
  .grafico-clima circle.ponto.sens { fill: #d6004f; stroke: none; }
  .grafico-clima .barra.vento { fill: #4fa56f; }
  .grafico-clima .seta path { fill: none; stroke: #4fa56f; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .grafico-clima .rajada { stroke: var(--texto); stroke-width: 2; }
  .grafico-clima .barra.chuva { fill: #3b82c4; }
  .legenda { margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: .8rem; color: var(--suave); }
  .legenda .l::before { content: ""; display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; background: currentColor; }
  .legenda .temp::before { background: #e8a33d; } .legenda .sens::before { background: #d6004f; } .legenda .vento::before { background: #4fa56f; }
  .legenda .rajada::before { background: var(--texto); height: 3px; vertical-align: 3px; } .legenda .chuva::before { background: #3b82c4; }
  .legenda .seta::before { background: #4fa56f; width: 3px; height: 12px; border-radius: 2px; margin-right: 8px; }
  .legenda .banda::before { background: #e8a33d; opacity: .35; }
  .chuva-pedal { margin: 10px 0 0; color: var(--texto); font-weight: 600; }
  .nota-clima { margin: 10px 0 0; font-size: .8rem; color: var(--suave); }
  .lugares { margin-top: 28px; }
  .lugares h2 { margin: 0 0 8px; font-size: 1.2rem; }
  .lugares table { width: 100%; border-collapse: collapse; font-size: .95rem; }
  .lugares th { text-align: left; font-size: .75rem; text-transform: uppercase; letter-spacing: .04em; color: var(--suave); padding: 4px 10px 6px 0; border-bottom: 2px solid var(--linha); }
  .lugares td { padding: 6px 10px 6px 0; border-bottom: 1px solid var(--linha); color: var(--suave); }
  .lugares td:nth-child(2) { color: var(--texto); font-weight: 600; }
  .lugares .km { white-space: nowrap; font-variant-numeric: tabular-nums; width: 1%; }
  .lugares.recolhido tr.extra { display: none; }
  .mais-lugares svg { width: 16px; height: 16px; }
  .mais-lugares { margin-top: 12px; font: inherit; font-weight: 700; font-size: .9rem; cursor: pointer; }
  .nota-gpx { margin: 10px 0 0; font-size: .8rem; color: var(--suave); }
  .nota-lugares { margin: 10px 0 0; font-size: .8rem; color: var(--suave); }
  .video { margin-top: 26px; aspect-ratio: 16 / 9; border-radius: 16px; overflow: hidden; background: #000; box-shadow: 0 14px 36px rgba(20, 50, 30, .22); }
  .video iframe { width: 100%; height: 100%; border: 0; display: block; }
  .texto { margin: 22px 0 0; color: var(--suave); font-size: 1.05rem; }
  .links { margin: 22px 0 0; display: flex; flex-wrap: wrap; gap: 10px; }
  @media (max-width: 560px) { .links > * { flex: 1 1 100%; justify-content: center; } }  /* no celular, botões um embaixo do outro com a mesma largura */
  .botao { display: inline-flex; align-items: center; gap: 8px; padding: 10px 20px; border-radius: 999px; background: var(--verde); color: #fff; font-weight: 700; text-decoration: none; transition: background .15s ease; }
  .botao:hover { background: var(--verde-escuro); }
  .botao svg { width: 18px; height: 18px; flex: none; }
  .botao.claro { background: transparent; color: var(--texto); border: 2px solid var(--linha); padding: 8px 18px; }
  .botao.claro:hover { border-color: var(--verde); }
  button.botao { font: inherit; font-weight: 700; cursor: pointer; }
  .botao[hidden] { display: none; }
  .navegacao { margin-top: 36px; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .navegacao a { display: block; padding: 14px 18px; background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; text-decoration: none; font-weight: 700; line-height: 1.3; }
  .navegacao a:hover { border-color: var(--verde); }
  .navegacao small { display: block; color: var(--suave); font-weight: 600; margin-bottom: 4px; }
  .navegacao .proximo { grid-column: 2; text-align: right; }
  .navegacao .anterior { grid-column: 1; }
  .parecidos { margin-top: 36px; }
  .parecidos h2 { margin: 0 0 12px; font-size: 1.2rem; }
  .grade-parecidos { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr)); gap: 12px; }
  .grade-parecidos a { display: flex; flex-direction: column; gap: 4px; padding: 14px 16px; background: var(--cartao); border: 1px solid var(--linha); border-radius: 14px; text-decoration: none; }
  .grade-parecidos a:hover { border-color: var(--verde); }
  .grade-parecidos b { line-height: 1.3; }
  .grade-parecidos span { color: var(--suave); font-size: .88rem; }
  .grade-parecidos em { font-style: normal; color: var(--verde); font-size: .88rem; font-weight: 600; }
  @media (prefers-color-scheme: dark) { .grade-parecidos em { color: #7fcf9d; } }
  .todos { margin-top: 18px; text-align: center; }
  .todos a { font-weight: 700; color: var(--verde); }
  @media (prefers-color-scheme: dark) { .todos a { color: #7fcf9d; } }
  footer { background: var(--verde-fundo); color: #cfe0d3; padding: 26px 0; font-size: .92rem; }
  footer .miolo { display: flex; flex-wrap: wrap; gap: 10px 26px; justify-content: space-between; }
  footer a { color: #fff; }
  footer .strava { display: inline-block; background: #fff; border-radius: 6px; padding: 6px 10px; line-height: 0; }
  footer .strava img { height: 20px; width: auto; display: block; }
  @media (max-width: 560px) { .clima-grade { grid-template-columns: 1fr; } dl { grid-template-columns: repeat(2, 1fr); } .navegacao { grid-template-columns: 1fr; } .navegacao .proximo, .navegacao .anterior { grid-column: auto; text-align: left; } }
  @media (prefers-reduced-motion: reduce) { .botao { transition: none; } }

  /* o vídeo em destaque (2026-11-21, pedido do usuário): faixa escura com o vídeo, a descrição e os números; atalhos fixos para as seções */
  .cinema { background: #070d09; padding: 16px 0 18px; }
  .cinema .video { margin-top: 0; box-shadow: 0 10px 40px rgba(0,0,0,.6); }
  .cinema .texto { margin: 14px 0 0; color: #d6e2d9; max-width: 80ch; }
  .numeros { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; margin-top: 14px; }
  .num { background: #16251c; border: 1px solid #2a3b30; border-radius: 14px; padding: 10px 12px; display: grid; grid-template-columns: 22px 1fr; column-gap: 9px; align-items: center; color: #e9f0ea; }
  .num svg { width: 22px; height: 22px; grid-row: span 2; color: #e8a33d; }
  .num b { font-size: 1.12rem; line-height: 1.15; }
  .num span { font-size: .76rem; color: #b9c9bd; }
  .nivel { display: inline-flex; align-items: center; gap: 6px; margin-left: 8px; vertical-align: 2px; font-weight: 800; font-size: .78rem; padding: 2px 10px; border-radius: 999px; }
  .nivel i { display: inline-flex; gap: 2px; } .nivel i b { width: 5px; height: 11px; border-radius: 2px; background: currentColor; } .nivel i b.vazia { opacity: .3; }
  .nivel-1 { background: #cfe3c3; color: #14301c; } .nivel-2 { background: #e8873a; color: #2a1400; } .nivel-3 { background: #c8452c; color: #fff; }
  .atalhos { position: sticky; top: 0; z-index: 20; background: rgba(15,26,19,.96); backdrop-filter: blur(6px); border-bottom: 1px solid #2a3b30; }
  .atalhos .miolo { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; padding-top: 6px; padding-bottom: 6px; }
  .atalhos .miolo::-webkit-scrollbar { display: none; }
  .atalhos a { color: #b9c9bd; text-decoration: none; font-size: .85rem; font-weight: 700; padding: 5px 12px; border-radius: 999px; white-space: nowrap; }
  .atalhos a:hover { color: #fff; background: #16251c; }
  .secao { scroll-margin-top: 54px; }
  .legenda-inclinacao { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 4px 6px 0; font-size: .76rem; color: var(--suave); }
  .legenda-inclinacao i { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
  .perfil .inclinacao { opacity: .9; }
  .perfil .vistas { display: flex; justify-content: flex-end; gap: 4px; margin: 0 6px 6px; }
  .perfil .vistas[hidden] { display: none; }
  .perfil .vistas button { font: inherit; font-size: .76rem; padding: 3px 11px; border-radius: 999px; border: 1px solid var(--linha); background: transparent; color: var(--suave); cursor: pointer; }
  .perfil .vistas button[aria-pressed="true"] { background: var(--verde); border-color: var(--verde); color: #fff; }
  .perfil[data-vista="inclinacao"] .v-sub, .perfil[data-vista="subidas"] .v-incl { display: none; }
  @media (max-width: 640px) {
    .cinema { padding-top: 0; }
    .cinema .miolo { padding-left: 0; padding-right: 0; width: 100%; max-width: none; }
    .cinema .video { border-radius: 0; }
    .cinema .texto, .cinema .numeros { margin-left: 14px; margin-right: 14px; }
    .numeros { grid-template-columns: repeat(2, 1fr); }
    .numeros .num:last-child:nth-child(odd) { grid-column: span 2; }
  }
  /* cartões do app (aviso de vídeo novo e instalar), os mesmos do início; o script é o /aviso-video.js */
  .cartoes-app { margin-top: 28px; }
  .aviso-video { display: flex; align-items: center; gap: 14px; max-width: 560px; margin-top: 12px; padding: 14px 16px; background: var(--cartao); border: 1px solid var(--linha); border-radius: 16px; }
  .aviso-video .sino { flex: none; display: grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; background: rgba(31,132,72,.12); color: var(--verde); }
  .aviso-video .sino svg { width: 21px; height: 21px; }
  .aviso-video[hidden] { display: none; }  /* sem isto o display:flex acima vencia o hidden e o cartão aparecia sempre */
  .aviso-video .texto { flex: 1; min-width: 0; line-height: 1.35; }
  .aviso-video .texto b { display: block; font-size: .98rem; }
  .aviso-video .texto span { font-size: .87rem; color: var(--suave); }
  .aviso-video button { flex: none; padding: 9px 18px; border: 1px solid var(--verde); border-radius: 999px; background: var(--verde); color: #fff; font: inherit; font-size: .9rem; font-weight: 700; cursor: pointer; }
  .aviso-video button:hover { background: var(--verde-escuro); }
  .aviso-video button[aria-pressed="true"] { background: transparent; border-color: var(--linha); color: var(--suave); }
  .aviso-video button.fechar { padding: 0; width: 32px; height: 32px; margin-left: -6px; border: 0; background: transparent; color: var(--suave); font-size: 1.4rem; font-weight: 400; line-height: 1; }  /* o × do cartão do app */
  .aviso-video button.fechar:hover { background: var(--linha); }
  .aviso-video button:disabled { opacity: .6; cursor: wait; }
  @media (prefers-color-scheme: dark) { .aviso-video .sino { background: rgba(127,207,157,.12); color: #7fcf9d; } }
  .dica-aviso { max-width: 560px; font-size: .88rem; color: var(--suave); margin-top: 8px; }
</style>
</head>
<body>
<header>
  <div class="miolo">
    <a href="/pedais/">&larr; Todos os pedais</a>
    <h1>{{TITULO}}</h1>
    <p class="data">{{DATA_LONGA}} {{NIVEL}}</p>
    {{CIDADES}}
  </div>
</header>

<div class="cinema"><div class="miolo">
  {{VIDEO}}
  {{TEXTO}}
  <div class="numeros">{{CARTOES}}</div>
</div></div>
<nav class="atalhos" aria-label="Nesta página"><div class="miolo">{{ATALHOS}}</div></nav>

<main class="miolo">
  <div class="secao" id="mapa">{{MAPA}}
  {{PISO}}</div>
  <div class="secao" id="altimetria">{{PERFIL}}</div>
  <p class="credito">{{NOTA_CORTE}}Mapa: © OpenStreetMap contributors, SRTM | estilo © OpenTopoMap (CC-BY-SA).{{CREDITO_PISO}}</p>
  <div class="secao" id="subidas">{{SUBIDAS}}</div>
  <div class="secao" id="lugares">{{LUGARES}}</div>
  <div class="secao" id="clima">{{CLIMA}}</div>
  <p class="links">{{LINKS}}<button type="button" class="botao claro" id="compartilhar" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/></svg>Compartilhar</button></p>
  {{NOTA_GPX}}
  {{PARECIDOS}}
  <div class="cartoes-app">
    <div class="aviso-video" id="aviso-caixa" hidden>
      <span class="sino"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg></span>
      <div class="texto"><b>Aviso de vídeo novo</b><span id="aviso-sub">Receba uma notificação quando sair vídeo no canal.</span></div>
      <button type="button" id="aviso-video" aria-pressed="false">Ativar</button>
    </div>
    <div class="aviso-video" id="app-caixa" hidden>
      <span class="sino"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/></svg></span>
      <div class="texto"><b>Instale o app</b><span id="app-sub">Abra o site direto da tela inicial do celular.</span></div>
      <button type="button" id="app-instalar">Instalar</button><button type="button" class="fechar" id="app-fechar" aria-label="Não mostrar mais" title="Não mostrar mais">×</button>
    </div>
    <p class="dica-aviso" id="dica-aviso" hidden></p>
  </div>
  <nav class="navegacao" aria-label="Outros pedais">{{NAV}}</nav>
  <p class="todos"><a href="/pedais/">Ver todos os pedais</a></p>
</main>

<footer>
  <div class="miolo">
    <span>© <span id="ano">2026</span> Brote na Trilha</span>
    <span><a href="/privacidade/">Política de privacidade</a> · <a href="/">Voltar ao site</a></span>
    <a class="strava" href="https://www.strava.com" target="_blank" rel="noopener"><img src="/strava_powered_by.png" width="197" height="20" alt="Powered by Strava" loading="lazy" decoding="async"></a>
  </div>
</footer>
<script>document.querySelectorAll(".mais-lugares").forEach(function (b) {var s = b.closest(".lugares"), n = b.dataset.total; s.classList.add("recolhido"); b.hidden = false;b.addEventListener("click", function () {var fechado = s.classList.toggle("recolhido"); b.setAttribute("aria-expanded", fechado ? "false" : "true");b.innerHTML = fechado ? "Mostrar todos os " + n + '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>' : 'Mostrar menos<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg>';});});</script>
<script>
/* Perfil de altimetria ligado ao mapa. Passar o mouse (ou tocar) no gráfico mostra o ponto no mapa; passar no traçado do mapa mostra o ponto no
   gráfico. A posição no mapa vem da fração da distância percorrida aplicada ao comprimento do traçado desenhado (getPointAtLength). */
(function () {
  var svg = document.querySelector(".perfil svg"), linha = document.querySelector(".mapa path.linha") || document.querySelector(".mapa path");
  if (!svg || !linha) return;
  var NS = "http://www.w3.org/2000/svg", d = svg.dataset, dica = svg.closest(".perfil").querySelector(".dica"), mapa = linha.ownerSVGElement;
  var km = d.km.split(",").map(Number), alt = d.alt.split(",").map(Number);
  var x0 = +d.x0, largura = +d.largura, y0 = +d.y0, altura = +d.altura, ymin = +d.ymin, ymax = +d.ymax, total = km[km.length - 1];
  var cursor = svg.querySelector(".cursor"), ponto = svg.querySelector(".ponto-perfil"), comprimento = linha.getTotalLength();
  var AMOSTRAS = 600, LIMITE_NO_MAPA = 30;          // pontos do traçado para achar o mais perto do mouse; distância máxima (unidades do mapa)
  var amostras = [];
  for (var k = 0; k <= AMOSTRAS; k++) amostras.push(linha.getPointAtLength(k / AMOSTRAS * comprimento));
  var marcador = document.createElementNS(NS, "circle");
  marcador.setAttribute("class", "marcador"); marcador.setAttribute("r", "8"); marcador.setAttribute("visibility", "hidden");
  mapa.appendChild(marcador);
  function posicionar(f) {                           // f: fração (0 a 1) do percurso
    var alvo = f * total, i = 1;
    while (i < km.length - 1 && km[i] < alvo) i++;
    var t = km[i] === km[i - 1] ? 0 : (alvo - km[i - 1]) / (km[i] - km[i - 1]), a = alt[i - 1] + t * (alt[i] - alt[i - 1]);
    var px = x0 + f * largura, py = y0 + (1 - (a - ymin) / (ymax - ymin)) * altura;
    cursor.setAttribute("x1", px); cursor.setAttribute("x2", px); ponto.setAttribute("cx", px); ponto.setAttribute("cy", py);
    var pm = linha.getPointAtLength(f * comprimento);
    marcador.setAttribute("cx", pm.x); marcador.setAttribute("cy", pm.y);
    var subida = (alt[i] - alt[i - 1]) / ((km[i] - km[i - 1]) * 1000 || 1) * 100;
    dica.textContent = alvo.toFixed(1).replace(".", ",") + " km · " + Math.round(a) + " m · " + subida.toFixed(0).replace("-", "−") + "%";
    dica.hidden = false;
    var caixa = svg.getBoundingClientRect(), pai = dica.parentNode.getBoundingClientRect();
    var esq = caixa.left + px / svg.viewBox.baseVal.width * caixa.width - pai.left;
    dica.style.left = Math.max(4, Math.min(esq - dica.offsetWidth / 2, pai.width - dica.offsetWidth - 4)) + "px";
    [cursor, ponto].forEach(function (e) { e.removeAttribute("hidden"); }); marcador.setAttribute("visibility", "visible");
  }
  function esconder() {
    [cursor, ponto].forEach(function (e) { e.setAttribute("hidden", ""); }); marcador.setAttribute("visibility", "hidden"); dica.hidden = true;
  }
  function doGrafico(evento) {
    var caixa = svg.getBoundingClientRect(), x = (evento.clientX - caixa.left) / caixa.width * svg.viewBox.baseVal.width;
    posicionar(Math.min(1, Math.max(0, (x - x0) / largura)));
  }
  function doMapa(evento) {                          // ponto do traçado mais perto do mouse; longe do traçado, não mostra nada
    var p = mapa.createSVGPoint(); p.x = evento.clientX; p.y = evento.clientY;
    var m = mapa.getScreenCTM(); if (!m) return;
    p = p.matrixTransform(m.inverse());
    var melhor = -1, menor = Infinity;
    for (var k = 0; k < amostras.length; k++) {
      var dx = amostras[k].x - p.x, dy = amostras[k].y - p.y, dist = dx * dx + dy * dy;
      if (dist < menor) { menor = dist; melhor = k; }
    }
    if (Math.sqrt(menor) > LIMITE_NO_MAPA) esconder(); else posicionar(melhor / AMOSTRAS);
  }
  svg.addEventListener("pointermove", doGrafico); svg.addEventListener("pointerdown", doGrafico);
  mapa.addEventListener("pointermove", doMapa); mapa.addEventListener("pointerdown", doMapa);
  [svg, mapa].forEach(function (e) { e.addEventListener("pointerleave", esconder); e.addEventListener("pointercancel", esconder); });
})();
</script>
<script>document.getElementById("ano").textContent = new Date().getFullYear();</script>
<script>
  // Compartilhar: a folha de compartilhamento do aparelho, com a imagem do pedal (a mesma do WhatsApp) e o endereço; sem suporte, o botão fica escondido
  (function () {
    var botao = document.getElementById("compartilhar");
    if (!botao || !navigator.share) return;
    botao.hidden = false;
    botao.addEventListener("click", async function () {
      var titulo = document.querySelector("h1").textContent.trim(), url = document.querySelector('link[rel="canonical"]').href;
      var dados = { title: titulo, text: titulo, url: url };
      try {
        var imagem = new URL(document.querySelector('meta[property="og:image"]').content).pathname;
        if (imagem.indexOf("/pedais/compartilhar/") === 0) {
          var blob = await (await fetch(imagem)).blob(), arquivo = new File([blob], "pedal.jpg", { type: blob.type || "image/jpeg" });
          if (navigator.canShare && navigator.canShare({ files: [arquivo] })) dados = { title: titulo, text: titulo + "\n" + url, files: [arquivo] };   // com a imagem o endereço vai no texto
        }
      } catch (e) { /* sem a imagem, vai só o endereço */ }
      try {
        await navigator.share(dados);
        if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: "uso/pedal/compartilhar", title: "Compartilhar pedal", event: true });
      } catch (e) { /* a pessoa fechou a folha */ }
    });
  })();
</script>
<script data-goatcounter="https://brotenatrilha.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
<script>
  // O botão do gráfico de altimetria: as cores pela inclinação ou pelas subidas (sem script o gráfico fica pela inclinação e o botão não aparece)
  document.querySelectorAll(".perfil .vistas").forEach(function (vistas) {
    vistas.hidden = false;
    vistas.addEventListener("click", function (e) {
      var botao = e.target.closest("button");
      if (!botao) return;
      vistas.closest(".perfil").dataset.vista = botao.dataset.vista;
      vistas.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", b === botao ? "true" : "false"); });
    });
  });
</script>
<script src="/aviso-video.js?v=4" defer></script>
</body>
</html>
