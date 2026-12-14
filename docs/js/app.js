import {
  BosqueSim,
  CargadorCerebros,
  extraerCaracteristicasHeroe,
  extraerCaracteristicasBestia,
} from "./bosque_engine.js?v=5";
import { SpritesWeb } from "./sprites_web.js?v=5";
import { AudioBosque } from "./audio_bosque.js?v=5";

const APP_VERSION = "2026.12.13-v5";
const URL_PUBLICA = "https://felixlares.github.io/nano_ia/";

const TAM = 24;
const canvas = document.getElementById("bosqueCanvas");
const ctx = canvas.getContext("2d");
ctx.imageSmoothingEnabled = false;

const sprites = new SpritesWeb(TAM);
const sim = new BosqueSim(2);
const cargador = new CargadorCerebros("cerebros");
const audio = new AudioBosque();

const ui = {
  faseBadge: document.getElementById("faseBadge"),
  turnosTxt: document.getElementById("turnosTxt"),
  recordTxt: document.getElementById("recordTxt"),
  h0Label: document.getElementById("h0Label"),
  h0Hp: document.getElementById("h0Hp"),
  h0Pts: document.getElementById("h0Pts"),
  h1Hp: document.getElementById("h1Hp"),
  h1Pts: document.getElementById("h1Pts"),
  btnModoIA: document.getElementById("btnModoIA"),
  btnModoJugar: document.getElementById("btnModoJugar"),
  btnPausa: document.getElementById("btnPausa"),
  btnReiniciar: document.getElementById("btnReiniciar"),
  btnVelocidad: document.getElementById("btnVelocidad"),
  btnToggleCerebros: document.getElementById("btnToggleCerebros"),
  panelCerebros: document.getElementById("panelCerebros"),
  dpadZona: document.getElementById("dpadZona"),
  dpadPad: document.getElementById("dpadPad"),
  dpadArrows: [
    document.getElementById("dpadArrow0"),
    document.getElementById("dpadArrow1"),
    document.getElementById("dpadArrow2"),
    document.getElementById("dpadArrow3"),
  ],
  selH0: document.getElementById("selH0"),
  selH1: document.getElementById("selH1"),
  selB0: document.getElementById("selB0"),
  selB1: document.getElementById("selB1"),
  bannerOverlay: document.getElementById("bannerOverlay"),
  bannerTitulo: document.getElementById("bannerTitulo"),
  bannerSub: document.getElementById("bannerSub"),
  btnBannerReiniciar: document.getElementById("btnBannerReiniciar"),
  btnBannerWhatsApp: document.getElementById("btnBannerWhatsApp"),
  btnCompartirWA: document.getElementById("btnCompartirWA"),
  btnAudio: document.getElementById("btnAudio"),
  estadoCarga: document.getElementById("estadoCarga"),
};

const estadoApp = {
  modo: "ia", // "ia" | "jugar"
  pausado: false,
  velocidadIdx: 0,
  velocidadesIA: [
    { label: "1x", ms: 125 },
    { label: "2x", ms: 65 },
    { label: "4x", ms: 32 },
  ],
  velocidadesJugar: [
    { label: "1x", ms: 260 },
    { label: "2x", ms: 170 },
    { label: "4x", ms: 110 },
  ],
  frameRender: 0,
  redes: { h0: null, h1: null, b0: null, b1: null },
  selecciones: { h0: "", h1: "", b0: "", b1: "" },
  colaAccionesH0: [],
  accionMantenerH0: null,
  pasosUsuario: 0,
  timerLoop: null,
  timerAutoReset: null,
};

function obtenerVelocidadActual() {
  const tabla = estadoApp.modo === "jugar" ? estadoApp.velocidadesJugar : estadoApp.velocidadesIA;
  return tabla[estadoApp.velocidadIdx];
}

function renderizarCorazones(hp) {
  if (hp <= 0) return '<span class="ko">CAÍDO</span>';
  return "❤️".repeat(hp);
}

function actualizarHUD() {
  ui.faseBadge.textContent = sim.faseJuego === 3 ? "FASE 3/3 · NIEBLA" : `FASE ${sim.faseJuego}/3`;
  ui.faseBadge.classList.toggle("fase-niebla", sim.faseJuego === 3);
  ui.turnosTxt.textContent =
    estadoApp.modo === "jugar"
      ? `${sim.pasosActuales}/${sim.maxPasos} · Movs:${estadoApp.pasosUsuario}`
      : `${sim.pasosActuales}/${sim.maxPasos}`;
  if (sim.metaRanking > 0) {
    ui.recordTxt.textContent = `🏆 ${Math.round(sim.metaRanking)}`;
  }

  const h0 = sim.jugadores[0];
  const h1 = sim.jugadores[1];
  ui.h0Label.textContent = estadoApp.modo === "jugar" ? "H0 (TÚ)" : "H0";
  ui.h0Hp.innerHTML = renderizarCorazones(h0.hp);
  ui.h0Pts.textContent = `${Math.round(h0.puntuacionActual)} pts · 🍎${h0.frutasComidas}`;
  ui.h1Hp.innerHTML = renderizarCorazones(h1.hp);
  ui.h1Pts.textContent = `${Math.round(h1.puntuacionActual)} pts · 🍎${h1.frutasComidas}`;
}

function dibujarBosque() {
  estadoApp.frameRender++;
  const cols = sim.columnas;
  const filas = sim.filas;

  // 1. Suelo de pasto texturizado
  for (let y = 0; y < filas; y++) {
    for (let x = 0; x < cols; x++) {
      ctx.drawImage(sprites.obtenerSuelo(x, y), x * TAM, y * TAM);
    }
  }

  // 2. Zonas seguras (sombras 3x3 alrededor de árboles)
  const sombras = new Set();
  for (const a of sim.arboles) {
    for (let dx = -1; dx <= 1; dx++) {
      for (let dy = -1; dy <= 1; dy++) {
        const nx = a.x + dx, ny = a.y + dy;
        const k = ny * cols + nx;
        if (nx >= 0 && nx < cols && ny >= 0 && ny < filas && !sombras.has(k)) {
          sombras.add(k);
          ctx.fillStyle = "rgba(12, 42, 22, 0.34)";
          ctx.fillRect(nx * TAM, ny * TAM, TAM, TAM);
          ctx.strokeStyle = "rgba(46, 168, 92, 0.38)";
          ctx.lineWidth = 1;
          ctx.strokeRect(nx * TAM + 0.5, ny * TAM + 0.5, TAM - 1, TAM - 1);
        }
      }
    }
  }

  // 3. Portales (entrada azul y salida dorada animada)
  ctx.drawImage(sprites.entrada, sim.entrada.x * TAM, sim.entrada.y * TAM);
  const spriteSalida = sprites.salidas[Math.floor(estadoApp.frameRender / 4) % 2];
  ctx.drawImage(spriteSalida, sim.salida.x * TAM, sim.salida.y * TAM);

  // 4. Árboles y frutas
  for (const a of sim.arboles) ctx.drawImage(sprites.arbol, a.x * TAM, a.y * TAM);
  for (const f of sim.frutas) ctx.drawImage(sprites.fruta, f.x * TAM, f.y * TAM);

  // 5. Dragones IA animados (B0 carmesí, B1 obsidiana/esmeralda)
  sim.criaturas.forEach((c, idx) => {
    const frameAla = (Math.floor(estadoApp.frameRender / 3) + idx) % 2;
    ctx.drawImage(sprites.dragones[idx % 2][frameAla], c.x * TAM, c.y * TAM);
  });

  // 6. Héroes estilo Link
  sim.jugadores.forEach((j, idx) => {
    if (j.hp <= 0) return;
    const px = j.x * TAM;
    const py = j.y * TAM;

    if (sim.enZonaSegura(j.x, j.y)) {
      ctx.beginPath();
      ctx.strokeStyle = "rgba(120, 238, 168, 0.9)";
      ctx.lineWidth = 1.5;
      ctx.arc(px + TAM / 2, py + TAM / 2, TAM / 2 - 1, 0, Math.PI * 2);
      ctx.stroke();
    } else if (estadoApp.modo === "jugar" && idx === 0) {
      // Aro dorado sutil para localizar rápido a tu personaje en el celular
      ctx.beginPath();
      ctx.strokeStyle = "rgba(255, 224, 96, 0.85)";
      ctx.lineWidth = 1.5;
      ctx.arc(px + TAM / 2, py + TAM / 2, TAM / 2 - 1, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.drawImage(sprites.heroes[idx % 2], px, py);
  });

  // 7. Niebla de guerra de 2 niveles en Fase 3
  if (sim.faseJuego === 3) {
    const exploradasGlobal = new Set();
    for (const s of sim.exploradasFase3) {
      for (const c of s) exploradasGlobal.add(c);
    }

    for (let y = 0; y < filas; y++) {
      for (let x = 0; x < cols; x++) {
        let visible = false;
        for (const j of sim.jugadores) {
          if (j.hp > 0 && Math.abs(x - j.x) <= sim.radioNiebla && Math.abs(y - j.y) <= sim.radioNiebla) {
            visible = true;
            break;
          }
        }
        if (!visible) {
          const explorada = exploradasGlobal.has(y * cols + x);
          ctx.fillStyle = explorada ? "rgba(14, 22, 34, 0.54)" : "rgba(6, 8, 14, 0.92)";
          ctx.fillRect(x * TAM, y * TAM, TAM, TAM);
        }
      }
    }
  }

  // 8. Destello rojo si un dragón golpeó a un héroe
  if (sim.flashAlerta > 0) {
    ctx.strokeStyle = "#eb3434";
    ctx.lineWidth = 6;
    ctx.strokeRect(3, 3, canvas.width - 6, canvas.height - 6);
    sim.flashAlerta--;
  }

  actualizarHUD();
}

function decidirAccionHeroe(idx, estadosH) {
  if (sim.jugadores[idx].hp <= 0) return 4;
  const red = idx === 0 ? estadoApp.redes.h0 : estadoApp.redes.h1;
  if (!red) return Math.floor(Math.random() * 5);
  return red.elegirAccion(extraerCaracteristicasHeroe(estadosH[idx]));
}

function decidirAccionBestia(idx, estadosB) {
  const red = idx === 0 ? estadoApp.redes.b0 : estadoApp.redes.b1;
  if (!red) return Math.floor(Math.random() * 5);
  return red.elegirAccion(extraerCaracteristicasBestia(estadosB[idx]));
}

function mostrarFinPartida() {
  let titulo = "⏱️ Tiempo agotado";
  let sub = "Nadie logró completar su objetivo en 400 turnos.";

  if (sim.ganadorBando === "heroes") {
    const esHumano = estadoApp.modo === "jugar" && sim.ganadorId === 0;
    const pts = Math.round(sim.jugadores[sim.ganadorId].puntuacionActual);
    titulo = esHumano ? "🏆 ¡ESCAPASTE DEL BOSQUE!" : `🏆 ¡Héroe h${sim.ganadorId} escapó!`;
    sub = `Superó las 3 fases con ${pts} pts en ${sim.pasosActuales} turnos.`;
  } else if (sim.ganadorBando === "bestias") {
    titulo = "🐉 ¡Los Dragones b0 y b1 ganaron!";
    sub = `Acorralaron y eliminaron a ambos héroes en ${sim.pasosActuales} turnos.`;
  }

  ui.bannerTitulo.textContent = titulo;
  ui.bannerSub.textContent = sub;
  ui.bannerOverlay.classList.remove("oculto");

  if (estadoApp.modo === "ia") {
    clearTimeout(estadoApp.timerAutoReset);
    estadoApp.timerAutoReset = setTimeout(() => {
      if (estadoApp.modo === "ia" && !estadoApp.pausado) reiniciarPartida();
    }, 2400);
  }
}

function reproducirEventosPaso() {
  const evs = sim.eventosUltimoPaso || [];
  if (evs.length === 0) return;

  if (evs.includes("fruta")) audio.sonidoFruta();
  if (evs.includes("cambio_fase")) audio.sonidoDescubrimiento();
  if (evs.includes("entrada_niebla")) audio.establecerMusica("terror");
  if (evs.includes("muerte_dragon")) {
    audio.sonidoRugidoDragon();
  } else if (evs.includes("mordida_dragon")) {
    audio.sonidoMordidaDragon();
  }
  if (evs.includes("victoria_heroes")) audio.sonidoVictoria();
}

function avanzarTurno() {
  if (sim.juegoTerminado) return;

  const estadosH = sim.obtenerEstadosHeroes();
  const estadosB = sim.obtenerEstadosBestias();

  let accH0;
  if (estadoApp.modo === "jugar") {
    if (sim.jugadores[0].hp > 0) {
      if (estadoApp.colaAccionesH0.length > 0) {
        accH0 = estadoApp.colaAccionesH0.shift();
      } else if (estadoApp.accionMantenerH0 !== null) {
        accH0 = estadoApp.accionMantenerH0;
      } else {
        accH0 = 4; // Si el usuario no se mueve, se queda quieto pero el reloj y las IAs continúan
      }
      if (accH0 !== 4) estadoApp.pasosUsuario += 1;
    } else {
      accH0 = 4;
    }
  } else {
    accH0 = decidirAccionHeroe(0, estadosH);
  }

  const accH1 = decidirAccionHeroe(1, estadosH);
  const accB0 = decidirAccionBestia(0, estadosB);
  const accB1 = decidirAccionBestia(1, estadosB);

  const terminado = sim.step([accH0, accH1], [accB0, accB1]);
  reproducirEventosPaso();
  dibujarBosque();

  if (terminado) {
    detenerBucle();
    mostrarFinPartida();
  }
}

function detenerBucle() {
  if (estadoApp.timerLoop) {
    clearInterval(estadoApp.timerLoop);
    estadoApp.timerLoop = null;
  }
  clearTimeout(estadoApp.timerAutoReset);
}

function programarBucle() {
  detenerBucle();
  if (estadoApp.pausado || sim.juegoTerminado) return;

  const { ms } = obtenerVelocidadActual();
  estadoApp.timerLoop = setInterval(() => {
    if (!sim.juegoTerminado && !estadoApp.pausado) {
      avanzarTurno();
    }
  }, ms);
}

function reiniciarPartida() {
  clearTimeout(estadoApp.timerAutoReset);
  estadoApp.colaAccionesH0 = [];
  estadoApp.accionMantenerH0 = null;
  estadoApp.pasosUsuario = 0;
  ui.bannerOverlay.classList.add("oculto");
  sim.reset(cargador.catalogo?.record_top1 || 0);
  audio.establecerMusica("leyenda");
  dibujarBosque();
  programarBucle();
}

function cambiarModo(nuevoModo) {
  estadoApp.modo = nuevoModo;
  estadoApp.pausado = false;
  estadoApp.colaAccionesH0 = [];
  estadoApp.accionMantenerH0 = null;
  ui.btnPausa.textContent = "⏸️ Pausar";
  ui.btnModoIA.classList.toggle("activo", nuevoModo === "ia");
  ui.btnModoJugar.classList.toggle("activo", nuevoModo === "jugar");
  ui.dpadZona.classList.toggle("oculto", nuevoModo !== "jugar");
  ui.selH0.disabled = nuevoModo === "jugar";
  reiniciarPartida();
}

async function verificarActualizacionAutomatica() {
  try {
    const resp = await fetch(`version.json?t=${Date.now()}`, { cache: "no-store" });
    if (!resp.ok) return false;
    const data = await resp.json();
    const remota = data?.version;
    if (!remota || remota === APP_VERSION) return false;

    const yaIntentada = sessionStorage.getItem("nano_ia_reload_ver");
    if (yaIntentada === remota) return false;

    sessionStorage.setItem("nano_ia_reload_ver", remota);
    const url = new URL(window.location.href);
    url.searchParams.set("v", remota);
    window.location.replace(url.toString());
    return true;
  } catch {
    return false;
  }
}

async function recargarRed(slot, idCerebro) {
  ui.estadoCarga.textContent = `Cargando ${slot.toUpperCase()}...`;
  estadoApp.selecciones[slot] = idCerebro;
  estadoApp.redes[slot] = await cargador.obtenerRed(idCerebro);
  ui.estadoCarga.textContent = `v5 · 100% local · Toca la pantalla para activar sonido`;
}

function compartirPorWhatsApp() {
  let texto = `🌲 ¡Mira Nano IA: El Bosque! Héroes vs Dragones IA (Double DQN) jugando en vivo desde el celular:\n${URL_PUBLICA}`;
  if (sim.juegoTerminado) {
    if (sim.ganadorBando === "heroes" && estadoApp.modo === "jugar" && sim.ganadorId === 0) {
      const pts = Math.round(sim.jugadores[0].puntuacionActual);
      texto = `🏆 ¡Logré escapar de los Dragones IA en Nano IA: El Bosque con ${pts} pts en ${sim.pasosActuales} turnos! ¿Puedes superarme?\n${URL_PUBLICA}`;
    } else if (sim.ganadorBando === "bestias" && estadoApp.modo === "jugar") {
      texto = `🐉 ¡Los Dragones IA (b0 y b1) me acorralaron en Nano IA: El Bosque! Intenta escapar tú en tu celular:\n${URL_PUBLICA}`;
    }
  }
  window.open(`https://wa.me/?text=${encodeURIComponent(texto)}`, "_blank", "noopener");
}

function poblarSelect(selectEl, lista, valorInicial) {
  selectEl.innerHTML = "";
  for (const item of lista) {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = item.etiqueta;
    selectEl.appendChild(opt);
  }
  const optRnd = document.createElement("option");
  optRnd.value = "random";
  optRnd.textContent = "🎲 Aleatorio (sin cerebro)";
  selectEl.appendChild(optRnd);

  if (valorInicial && [...selectEl.options].some((o) => o.value === valorInicial)) {
    selectEl.value = valorInicial;
  }
}

function actualizarFlechaActiva(acc) {
  for (let i = 0; i < 4; i++) {
    if (ui.dpadArrows[i]) ui.dpadArrows[i].classList.toggle("activa", acc === i);
  }
}

function configurarControlesTactilesYTeclado() {
  const encolarAccion = (acc) => {
    if (estadoApp.modo !== "jugar" || sim.juegoTerminado || sim.jugadores[0].hp <= 0) return;
    if (estadoApp.colaAccionesH0.length < 2) {
      estadoApp.colaAccionesH0.push(acc);
    } else {
      estadoApp.colaAccionesH0[1] = acc;
    }
  };

  // 1. Cruceta táctil unificada: permite deslizar el pulgar entre direcciones sin levantar el dedo
  let dpadPointerId = null;
  const calcularDireccionDpad = (clientX, clientY) => {
    const rect = ui.dpadPad.getBoundingClientRect();
    const dx = clientX - (rect.left + rect.width / 2);
    const dy = clientY - (rect.top + rect.height / 2);
    if (Math.hypot(dx, dy) < 14) return 4; // Zona muerta central = quieto
    if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? 3 : 2;
    return dy > 0 ? 1 : 0;
  };

  const aplicarPuntoDpad = (clientX, clientY, esInicio) => {
    const acc = calcularDireccionDpad(clientX, clientY);
    const cambio = acc !== estadoApp.accionMantenerH0;
    estadoApp.accionMantenerH0 = acc === 4 ? null : acc;
    actualizarFlechaActiva(acc === 4 ? null : acc);
    if (acc !== 4 && (esInicio || cambio)) {
      encolarAccion(acc);
    }
  };

  const soltarDpad = (ev) => {
    if (dpadPointerId !== null && ev.pointerId !== undefined && ev.pointerId !== dpadPointerId) return;
    dpadPointerId = null;
    estadoApp.accionMantenerH0 = null;
    ui.dpadPad.classList.remove("tocando");
    actualizarFlechaActiva(null);
  };

  ui.dpadPad.addEventListener("pointerdown", (ev) => {
    ev.preventDefault();
    dpadPointerId = ev.pointerId;
    ui.dpadPad.classList.add("tocando");
    if (ui.dpadPad.setPointerCapture) ui.dpadPad.setPointerCapture(ev.pointerId);
    aplicarPuntoDpad(ev.clientX, ev.clientY, true);
  });
  ui.dpadPad.addEventListener("pointermove", (ev) => {
    if (dpadPointerId === null || ev.pointerId !== dpadPointerId) return;
    ev.preventDefault();
    aplicarPuntoDpad(ev.clientX, ev.clientY, false);
  });
  ui.dpadPad.addEventListener("pointerup", soltarDpad);
  ui.dpadPad.addEventListener("pointercancel", soltarDpad);

  // 2. Arrastre continuo directo sobre el canvas (mantén y desliza el dedo para caminar seguido)
  let canvasPointerId = null;
  let canvasStartX = 0;
  let canvasStartY = 0;

  const soltarCanvas = (ev) => {
    if (canvasPointerId !== null && ev.pointerId !== undefined && ev.pointerId !== canvasPointerId) return;
    canvasPointerId = null;
    estadoApp.accionMantenerH0 = null;
    actualizarFlechaActiva(null);
  };

  canvas.addEventListener("pointerdown", (ev) => {
    if (estadoApp.modo !== "jugar") return;
    ev.preventDefault();
    canvasPointerId = ev.pointerId;
    canvasStartX = ev.clientX;
    canvasStartY = ev.clientY;
    if (canvas.setPointerCapture) canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener("pointermove", (ev) => {
    if (canvasPointerId === null || ev.pointerId !== canvasPointerId || estadoApp.modo !== "jugar") return;
    ev.preventDefault();
    const dx = ev.clientX - canvasStartX;
    const dy = ev.clientY - canvasStartY;
    if (Math.hypot(dx, dy) < 16) return;
    const acc = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 3 : 2) : (dy > 0 ? 1 : 0);
    if (acc !== estadoApp.accionMantenerH0) {
      estadoApp.accionMantenerH0 = acc;
      actualizarFlechaActiva(acc);
      encolarAccion(acc);
    }
  });
  canvas.addEventListener("pointerup", soltarCanvas);
  canvas.addEventListener("pointercancel", soltarCanvas);

  // 3. Teclado en PC (WASD / Flechas / Espacio) con soporte de mantener tecla presionada
  const mapaTeclas = {
    ArrowUp: 0, w: 0, W: 0,
    ArrowDown: 1, s: 1, S: 1,
    ArrowLeft: 2, a: 2, A: 2,
    ArrowRight: 3, d: 3, D: 3,
    " ": 4,
  };
  window.addEventListener("keydown", (e) => {
    if (estadoApp.modo !== "jugar") return;
    if (e.key in mapaTeclas) {
      e.preventDefault();
      const acc = mapaTeclas[e.key];
      estadoApp.accionMantenerH0 = acc === 4 ? null : acc;
      actualizarFlechaActiva(acc === 4 ? null : acc);
      if (!e.repeat && acc !== 4) encolarAccion(acc);
    }
  });
  window.addEventListener("keyup", (e) => {
    if (e.key in mapaTeclas && estadoApp.accionMantenerH0 === mapaTeclas[e.key]) {
      estadoApp.accionMantenerH0 = null;
      actualizarFlechaActiva(null);
    }
  });
}

async function iniciar() {
  try {
    if (await verificarActualizacionAutomatica()) return;
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") {
        verificarActualizacionAutomatica();
        audio.reanudar();
      } else {
        audio.suspender();
      }
    });

    // Desbloquear Web Audio en el primer toque o tecla (requisito de Safari/Chrome móvil)
    const desbloquearUnaVez = () => {
      audio.desbloquear(sim.faseJuego === 3 ? "terror" : "leyenda");
      ui.estadoCarga.textContent = audio.habilitado
        ? "v5 · Audio activo 🔊 · 100% local"
        : "v5 · Audio silenciado 🔇 · 100% local";
      window.removeEventListener("pointerdown", desbloquearUnaVez);
      window.removeEventListener("keydown", desbloquearUnaVez);
    };
    window.addEventListener("pointerdown", desbloquearUnaVez, { passive: true });
    window.addEventListener("keydown", desbloquearUnaVez, { passive: true });

    ui.estadoCarga.textContent = "Cargando catálogo de cerebros...";
    const cat = await cargador.cargarCatalogo();

    const defH0 = cat.heroes[0]?.id || "random";
    const defH1 =
      cat.heroes.find((h) => h.id.includes("elite_top1"))?.id ||
      cat.heroes[1]?.id ||
      defH0;
    const defB0 = cat.bestias.find((b) => b.id.includes("b0"))?.id || cat.bestias[0]?.id || "random";
    const defB1 = cat.bestias.find((b) => b.id.includes("b1"))?.id || cat.bestias[1]?.id || defB0;

    poblarSelect(ui.selH0, cat.heroes, defH0);
    poblarSelect(ui.selH1, cat.heroes, defH1);
    poblarSelect(ui.selB0, cat.bestias, defB0);
    poblarSelect(ui.selB1, cat.bestias, defB1);

    ui.estadoCarga.textContent = "Descargando cerebros DQN (~800 KB)...";
    await Promise.all([
      recargarRed("h0", ui.selH0.value),
      recargarRed("h1", ui.selH1.value),
      recargarRed("b0", ui.selB0.value),
      recargarRed("b1", ui.selB1.value),
    ]);

    ui.selH0.addEventListener("change", () => recargarRed("h0", ui.selH0.value));
    ui.selH1.addEventListener("change", () => recargarRed("h1", ui.selH1.value));
    ui.selB0.addEventListener("change", () => recargarRed("b0", ui.selB0.value));
    ui.selB1.addEventListener("change", () => recargarRed("b1", ui.selB1.value));

    ui.btnModoIA.addEventListener("click", () => cambiarModo("ia"));
    ui.btnModoJugar.addEventListener("click", () => cambiarModo("jugar"));
    ui.btnReiniciar.addEventListener("click", reiniciarPartida);
    ui.btnBannerReiniciar.addEventListener("click", reiniciarPartida);
    ui.btnCompartirWA.addEventListener("click", compartirPorWhatsApp);
    ui.btnBannerWhatsApp.addEventListener("click", compartirPorWhatsApp);
    ui.btnAudio.addEventListener("click", () => {
      const activo = audio.alternarAudio(sim.faseJuego === 3 ? "terror" : "leyenda");
      ui.btnAudio.textContent = activo ? "🔊" : "🔇";
      ui.estadoCarga.textContent = activo
        ? "v5 · Audio activo 🔊 · 100% local"
        : "v5 · Audio silenciado 🔇 · 100% local";
    });

    ui.btnPausa.addEventListener("click", () => {
      estadoApp.pausado = !estadoApp.pausado;
      ui.btnPausa.textContent = estadoApp.pausado ? "▶️ Seguir" : "⏸️ Pausar";
      programarBucle();
    });

    ui.btnVelocidad.addEventListener("click", () => {
      estadoApp.velocidadIdx = (estadoApp.velocidadIdx + 1) % estadoApp.velocidadesIA.length;
      ui.btnVelocidad.textContent = `⚡ ${obtenerVelocidadActual().label}`;
      programarBucle();
    });

    ui.btnToggleCerebros.addEventListener("click", () => {
      ui.panelCerebros.classList.toggle("oculto");
    });

    configurarControlesTactilesYTeclado();
    reiniciarPartida();
  } catch (err) {
    console.error(err);
    ui.estadoCarga.textContent = `Error al cargar cerebros: ${err.message}`;
  }
}

iniciar();
