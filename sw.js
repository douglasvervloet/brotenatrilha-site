// Service worker do site: só para o aviso de vídeo novo (notificação). Não guarda páginas em cache.
// Quem manda o aviso é o robô ferramentas/avisar_video.py, com o título, a capa e o link do vídeo.

self.addEventListener("push", (evento) => {
  let dados = {};
  try { dados = evento.data ? evento.data.json() : {}; } catch (e) { dados = {}; }
  const titulo = dados.titulo || "Vídeo novo no Brote na Trilha";
  evento.waitUntil(self.registration.showNotification(titulo, {
    body: dados.texto || "Saiu vídeo novo no canal.",
    icon: "/icone-192.png",
    image: dados.imagem,
    tag: dados.tag || "video-novo",
    data: { url: dados.url || "https://www.youtube.com/@BroteNaTrilha/videos" },
  }));
});

// tocar no aviso abre o vídeo
self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  evento.waitUntil(clients.openWindow(evento.notification.data.url));
});
