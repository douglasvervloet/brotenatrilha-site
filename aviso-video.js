// Os cartões do app, no início e no fim de cada pedal:
//  - "Aviso de vídeo novo": o navegador cria uma inscrição de notificação, que vai para /api/avisos (o sw.js mostra o aviso);
//  - "Instalar o app": no Android usa o pedido de instalação do próprio navegador; no iPhone mostra como adicionar à tela de início.
// A página precisa ter os elementos #aviso-caixa, #aviso-video, #aviso-sub, #app-caixa, #app-instalar, #app-sub e #dica-aviso.
(function () {
  const CHAVE_PUBLICA = "BNIRVD8s-GKX04bbRV-0KEmcInHdqVc15sbd-MLwWXEWgQ-2g6spQTBZqOdHkjjdLDjnw7Sl1kcm-VwYFk4Oh34";   // a privada fica só no segredo VAPID_PRIVADA do GitHub
  const el = (id) => document.getElementById(id);
  const dica = el("dica-aviso");
  const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent);
  const instalado = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  // celular ou tablet pelo próprio navegador (o iPad se apresenta como Mac, mas tem toque); no computador o cartão do app não aparece
  const celular = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

  function mostrarDica(texto) { dica.textContent = texto; dica.hidden = false; }

  // ---------- Instalar o app ----------
  const app = el("app-caixa"), instalar = el("app-instalar");
  let pedido = null;                                   // o pedido de instalação que o Chrome guarda para a gente
  let fechado = false;                                 // a pessoa tocou no × antes: não mostra mais neste aparelho
  try { fechado = localStorage.getItem("app-fechado") === "1"; } catch (e) {}
  el("app-fechar").addEventListener("click", () => {
    app.hidden = true;
    try { localStorage.setItem("app-fechado", "1"); } catch (e) {}
  });
  if (!instalado && celular && !fechado) {
    if (iphone) {                                       // o Safari não tem botão de instalar: só o caminho pelo menu
      el("app-sub").textContent = "No iPhone, toque em Compartilhar e depois em “Adicionar à Tela de Início”. Instalado, ele também avisa quando sai vídeo novo.";
      instalar.hidden = true;
      app.hidden = false;
    }
    window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); pedido = e; app.hidden = false; });
    window.addEventListener("appinstalled", () => { app.hidden = true; });
    instalar.addEventListener("click", async () => {
      if (!pedido) return;
      pedido.prompt();
      const escolha = await pedido.userChoice;
      pedido = null;
      if (escolha.outcome === "accepted") app.hidden = true;
    });
  }

  // ---------- Aviso de vídeo novo ----------
  const caixa = el("aviso-caixa"), botao = el("aviso-video"), sub = el("aviso-sub");
  const suporta = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  if (!suporta) return;                                 // no iPhone sem o app instalado, o cartão do app já explica

  function mostrar(ligado) {
    botao.setAttribute("aria-pressed", ligado ? "true" : "false");
    botao.textContent = ligado ? "Desligar" : "Ativar";
    sub.textContent = ligado ? "Ligado neste aparelho." : "Receba uma notificação quando sair vídeo no canal.";
    caixa.hidden = false;
  }
  function chaveEmBytes(b64) {
    const s = atob((b64 + "=".repeat((4 - b64.length % 4) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
    return Uint8Array.from(s, (c) => c.charCodeAt(0));
  }
  async function inscricaoAtual() {
    const reg = await navigator.serviceWorker.getRegistration("/");
    return reg ? reg.pushManager.getSubscription() : null;
  }
  async function enviar(metodo, inscricao) {
    const r = await fetch("/api/avisos", { method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(inscricao) });
    if (!r.ok) throw new Error("o site respondeu " + r.status);
  }

  inscricaoAtual().then((i) => mostrar(!!i)).catch(() => mostrar(false));
  botao.addEventListener("click", async () => {
    botao.disabled = true; dica.hidden = true;
    try {
      const atual = await inscricaoAtual();
      if (atual) {                                                       // desligar
        await enviar("DELETE", atual.toJSON()).catch(() => {});
        await atual.unsubscribe();
        mostrar(false);
      } else {                                                           // ligar
        const permissao = await Notification.requestPermission();
        if (permissao !== "granted") throw new Error("bloqueado");
        const reg = await navigator.serviceWorker.register("/sw.js");
        await navigator.serviceWorker.ready;
        const nova = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chaveEmBytes(CHAVE_PUBLICA) });
        try { await enviar("POST", nova.toJSON()); } catch (e) { await nova.unsubscribe(); throw e; }   // sem o site guardar, desfaz
        mostrar(true);
      }
    } catch (e) {
      mostrarDica(e.message === "bloqueado"
        ? "As notificações estão bloqueadas para este site. Libere nas configurações do navegador e tente de novo."
        : "Não deu para ligar o aviso agora. Tente de novo mais tarde.");
    }
    botao.disabled = false;
  });
})();
