import {
  BosqueSim,
  CargadorCerebros,
  extraerCaracteristicasHeroe,
  extraerCaracteristicasBestia,
  extraerCaracteristicasHeroeCom,
  extraerCaracteristicasBestiaCom,
  SIMBOLOS_SENAL,
  COLORES_SENAL,
  SIMBOLOS_SENAL_BESTIA,
  COLORES_SENAL_BESTIA,
} from "./bosque_engine.js?v=11";
import { SpritesWeb } from "./sprites_web.js?v=11";
import { AudioBosque, NarradorLore } from "./audio_bosque.js?v=11";

const APP_VERSION = "2026.12.16-v11";
const URL_PUBLICA = "https://felixlares.github.io/nano_ia/";

const TAM = 24;
const canvas = document.getElementById("bosqueCanvas");
const ctx = canvas.getContext("2d");
ctx.imageSmoothingEnabled = false;

const sprites = new SpritesWeb(TAM);
const sim = new BosqueSim(2, { comunicacion: true, modoCooperativo: true });
const cargadorClasico = new CargadorCerebros("cerebros");
const cargadorCom = new CargadorCerebros("cerebros_com");
const audio = new AudioBosque();
const narrador = new NarradorLore(audio);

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
  btnInfo: document.getElementById("btnInfo"),
  infoModal: document.getElementById("infoModal"),
  btnVelNarrar: document.getElementById("btnVelNarrar"),
  btnNarrar: document.getElementById("btnNarrar"),
  btnCerrarInfo: document.getElementById("btnCerrarInfo"),
  btnVolverBosque: document.getElementById("btnVolverBosque"),
  btnModoCom: document.getElementById("btnModoCom"),
  hudComBar: document.getElementById("hudComBar"),
  comH0: document.getElementById("comH0"),
  comH1: document.getElementById("comH1"),
  comB0: document.getElementById("comB0"),
  comB1: document.getElementById("comB1"),
  pingZona: document.getElementById("pingZona"),
  pingBtns: [...document.querySelectorAll(".ping-btn")],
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
  comunicacion: true,
  comDisponible: false,
  pausado: false,
  pausadoAntesDeInfo: false,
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
  senalPendienteH0: 0,
  accionMantenerH0: null,
  pasosUsuario: 0,
  timerLoop: null,
  timerAutoReset: null,
};

function cargadorActivo() {
  return estadoApp.comunicacion ? cargadorCom : cargadorClasico;
}

function textoEstadoPie() {
  const modoStr = estadoApp.comunicacion ? "🗣️ COM (αβγ vs ΩΨΔ)" : "Clásico";
  if (!audio.desbloqueado) {
    return `v11 · ${modoStr} · Toca la pantalla para activar sonido`;
  }
  return audio.habilitado
    ? `v11 · ${modoStr} · Audio 🔊`
    : `v11 · ${modoStr} · Audio silenciado 🔇`;
}

function temaMusicaActual() {
  if (ui.infoModal && !ui.infoModal.classList.contains("oculto")) {
    return "aventura";
  }
  return sim.faseJuego === 3 ? "terror" : "leyenda";
}

function limpiarResaltadoNarracion() {
  if (!ui.infoModal) return;
  for (const card of ui.infoModal.querySelectorAll(".info-card.narrando")) {
    card.classList.remove("narrando");
  }
}

function actualizarBotonNarrar(activo) {
  if (!ui.btnNarrar) return;
  if (!narrador.soportado) {
    ui.btnNarrar.classList.add("oculto");
    if (ui.btnVelNarrar) ui.btnVelNarrar.classList.add("oculto");
    return;
  }
  ui.btnNarrar.classList.toggle("activo", Boolean(activo));
  ui.btnNarrar.textContent = activo ? "⏹️ Detener" : "🎙️ Narrar";
}

function detenerNarracionLore() {
  narrador.detener();
  limpiarResaltadoNarracion();
  actualizarBotonNarrar(false);
}

function iniciarNarracionLore() {
  if (!ui.infoModal || !narrador.soportado) return;
  const tarjetas = [...ui.infoModal.querySelectorAll(".info-card")];
  const secciones = tarjetas.map((card) => ({
    elemento: card,
    texto: card.innerText || card.textContent || "",
  }));

  actualizarBotonNarrar(true);
  const ok = narrador.narrarSecciones(secciones, {
    onSeccion: (el) => {
      limpiarResaltadoNarracion();
      if (el) {
        el.classList.add("narrando");
        el.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    },
    onFin: () => {
      limpiarResaltadoNarracion();
      actualizarBotonNarrar(false);
    },
  });
  if (!ok) actualizarBotonNarrar(false);
}

function abrirInfoModal() {
  if (!ui.infoModal || !ui.infoModal.classList.contains("oculto")) return;
  estadoApp.pausadoAntesDeInfo = estadoApp.pausado;
  estadoApp.pausado = true;
  detenerBucle();
  ui.infoModal.classList.remove("oculto");

  // Música de obertura de aventura + inicio automático del narrador si el audio está activo
  audio.desbloquear("aventura");
  if (audio.habilitado) {
    audio.establecerMusica("aventura");
    iniciarNarracionLore();
  } else {
    actualizarBotonNarrar(false);
  }
  ui.estadoCarga.textContent = textoEstadoPie();
}

function cerrarInfoModal() {
  if (!ui.infoModal || ui.infoModal.classList.contains("oculto")) return;
  detenerNarracionLore();
  ui.infoModal.classList.add("oculto");
  if (audio.habilitado) {
    audio.establecerMusica(sim.faseJuego === 3 ? "terror" : "leyenda");
  }
  estadoApp.pausado = estadoApp.pausadoAntesDeInfo;
  ui.btnPausa.textContent = estadoApp.pausado ? "▶️ Seguir" : "⏸️ Pausar";
  programarBucle();
}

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

  ui.hudComBar.classList.toggle("oculto", !estadoApp.comunicacion);
  if (estadoApp.comunicacion) {
    const actualizarSlot = (el, entry, esBestia) => {
      if (!el || !entry) return;
      const edad = sim.pasosActuales - entry.paso;
      const activo = entry.simbolo > 0 && edad >= 0 && edad < sim.ttlSenal;
      const simCod = activo ? entry.simbolo : 0;
      const paletaSim = esBestia ? SIMBOLOS_SENAL_BESTIA : SIMBOLOS_SENAL;
      const paletaCol = esBestia ? COLORES_SENAL_BESTIA : COLORES_SENAL;
      el.textContent = paletaSim[simCod] || "·";
      el.style.color = activo ? paletaCol[simCod] : "";
    };
    actualizarSlot(ui.comH0, sim.senalesHeroes?.[0], false);
    actualizarSlot(ui.comH1, sim.senalesHeroes?.[1], false);
    actualizarSlot(ui.comB0, sim.senalesBestias?.[0], true);
    actualizarSlot(ui.comB1, sim.senalesBestias?.[1], true);
  }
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

  // 7b. Ondas sonoras y burbujas de Comunicación Emergente (atraviesan la niebla)
  if (estadoApp.comunicacion) {
    const emisores = [
      ...(sim.senalesHeroes || []).map((entry, idx) => ({ pref: "H", idx, entry, esDragon: false })),
      ...(sim.senalesBestias || []).map((entry, idx) => ({ pref: "B", idx, entry, esDragon: true })),
    ];
    for (const { pref, idx, entry, esDragon } of emisores) {
      const edad = sim.pasosActuales - entry.paso;
      const simCod = entry.simbolo;
      if (simCod > 0 && edad >= 0 && edad < sim.ttlSenal) {
        const paletaCol = esDragon ? COLORES_SENAL_BESTIA : COLORES_SENAL;
        const paletaSim = esDragon ? SIMBOLOS_SENAL_BESTIA : SIMBOLOS_SENAL;
        const color = paletaCol[simCod] || "#e0e0e0";
        const rec = Math.max(0.2, 1.0 - edad / sim.ttlSenal);
        const cx = entry.x * TAM + TAM / 2;
        const cy = entry.y * TAM + TAM / 2;
        const radio = 12 + edad * 11 + (estadoApp.frameRender % 4);

        const trazarOnda = (r) => {
          ctx.beginPath();
          if (esDragon) {
            // Rombo rúnico ancestral para los Dragones
            ctx.moveTo(cx, cy - r);
            ctx.lineTo(cx + r, cy);
            ctx.lineTo(cx, cy + r);
            ctx.lineTo(cx - r, cy);
            ctx.closePath();
          } else {
            // Onda circular suave para los Héroes
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
          }
          ctx.stroke();
        };

        ctx.save();
        ctx.globalAlpha = 0.78 * rec;
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        trazarOnda(radio);

        if (edad <= 1) {
          ctx.globalAlpha = 0.45 * rec;
          ctx.lineWidth = 1;
          trazarOnda(Math.max(6, radio - 8));
        }

        // Burbuja compacta sobre el emisor (H0:α / B1:Ψ)
        const txt = `${pref}${idx}:${paletaSim[simCod]}`;
        ctx.font = "bold 11px ui-monospace, Consolas, monospace";
        const tw = ctx.measureText(txt).width;
        const bw = tw + 8;
        const bh = 15;
        const bx = Math.max(2, Math.min(canvas.width - bw - 2, Math.round(cx - bw / 2)));
        const by = Math.max(2, Math.round(cy - TAM / 2 - bh - 3));

        ctx.globalAlpha = 0.88 * rec;
        ctx.fillStyle = "#10101a";
        ctx.fillRect(bx, by, bw, bh);
        ctx.strokeStyle = color;
        ctx.lineWidth = 1;
        ctx.strokeRect(bx + 0.5, by + 0.5, bw - 1, bh - 1);

        ctx.globalAlpha = Math.min(1.0, rec + 0.15);
        ctx.fillStyle = color;
        ctx.textBaseline = "middle";
        ctx.fillText(txt, bx + 4, by + bh / 2 + 0.5);
        ctx.restore();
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

function decidirHeroe(idx, estadosH) {
  if (sim.jugadores[idx].hp <= 0) return { accion: 4, senal: 0 };
  const red = idx === 0 ? estadoApp.redes.h0 : estadoApp.redes.h1;
  if (!red) {
    return {
      accion: Math.floor(Math.random() * 5),
      senal: estadoApp.comunicacion ? Math.floor(Math.random() * 4) : 0,
    };
  }
  if (estadoApp.comunicacion && red.tieneComunicacion) {
    return red.elegirDecisionCom(extraerCaracteristicasHeroeCom(estadosH[idx]));
  }
  return { accion: red.elegirAccion(extraerCaracteristicasHeroe(estadosH[idx])), senal: 0 };
}

function decidirBestia(idx, estadosB) {
  const red = idx === 0 ? estadoApp.redes.b0 : estadoApp.redes.b1;
  if (!red) {
    return {
      accion: Math.floor(Math.random() * 5),
      senal: estadoApp.comunicacion ? Math.floor(Math.random() * 4) : 0,
    };
  }
  if (estadoApp.comunicacion && red.tieneComunicacion) {
    return red.elegirDecisionCom(extraerCaracteristicasBestiaCom(estadosB[idx]));
  }
  return { accion: red.elegirAccion(extraerCaracteristicasBestia(estadosB[idx])), senal: 0 };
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
  if (evs.includes("fruta")) audio.sonidoFruta();
  if (evs.includes("cambio_fase")) audio.sonidoDescubrimiento();
  if (evs.includes("entrada_niebla")) audio.establecerMusica("terror");
  if (evs.includes("muerte_dragon")) {
    audio.sonidoRugidoDragon();
  } else if (evs.includes("mordida_dragon")) {
    audio.sonidoMordidaDragon();
  }
  if (evs.includes("victoria_heroes")) audio.sonidoVictoria();

  // Voces de hormiga solo para los Héroes (los Dragones no emiten voz por ahora)
  if (estadoApp.comunicacion && sim.eventosVozHeroes && sim.eventosVozHeroes.length > 0) {
    for (const voz of sim.eventosVozHeroes) {
      audio.sonidoHormigaHeroe(voz.idx, voz.sim);
    }
  }
}

function avanzarTurno() {
  if (sim.juegoTerminado) return;

  const estadosH = sim.obtenerEstadosHeroes();
  const estadosB = sim.obtenerEstadosBestias();

  let accH0;
  let senH0 = 0;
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
      if (estadoApp.comunicacion && estadoApp.senalPendienteH0 > 0) {
        senH0 = estadoApp.senalPendienteH0;
        estadoApp.senalPendienteH0 = 0;
      }
    } else {
      accH0 = 4;
    }
  } else {
    const decH0 = decidirHeroe(0, estadosH);
    accH0 = decH0.accion;
    senH0 = decH0.senal;
  }

  const decH1 = decidirHeroe(1, estadosH);
  const decB0 = decidirBestia(0, estadosB);
  const decB1 = decidirBestia(1, estadosB);

  const terminado = sim.step(
    [accH0, decH1.accion],
    [decB0.accion, decB1.accion],
    estadoApp.comunicacion ? [senH0, decH1.senal] : null,
    estadoApp.comunicacion ? [decB0.senal, decB1.senal] : null
  );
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
  estadoApp.senalPendienteH0 = 0;
  estadoApp.accionMantenerH0 = null;
  estadoApp.pasosUsuario = 0;
  ui.bannerOverlay.classList.add("oculto");
  sim.configurarModo({
    comunicacion: estadoApp.comunicacion,
    modoCooperativo: estadoApp.comunicacion,
  });
  sim.reset(cargadorActivo().catalogo?.record_top1 || 0);
  audio.establecerMusica("leyenda");
  dibujarBosque();
  programarBucle();
}

function actualizarVisibilidadPing() {
  if (!ui.pingZona) return;
  const mostrar = estadoApp.modo === "jugar" && estadoApp.comunicacion;
  ui.pingZona.classList.toggle("oculto", !mostrar);
}

function cambiarModo(nuevoModo) {
  estadoApp.modo = nuevoModo;
  estadoApp.pausado = false;
  estadoApp.colaAccionesH0 = [];
  estadoApp.senalPendienteH0 = 0;
  estadoApp.accionMantenerH0 = null;
  ui.btnPausa.textContent = "⏸️ Pausar";
  ui.btnModoIA.classList.toggle("activo", nuevoModo === "ia");
  ui.btnModoJugar.classList.toggle("activo", nuevoModo === "jugar");
  ui.dpadZona.classList.toggle("oculto", nuevoModo !== "jugar");
  actualizarVisibilidadPing();
  ui.selH0.disabled = nuevoModo === "jugar";
  reiniciarPartida();
}

async function cargarModoCerebros(usarCom) {
  estadoApp.comunicacion = Boolean(usarCom) && estadoApp.comDisponible;
  ui.btnModoCom.classList.toggle("activo", estadoApp.comunicacion);
  ui.btnModoCom.textContent = estadoApp.comunicacion ? "🗣️ COM" : "🌲 Clásico";
  actualizarVisibilidadPing();

  const carg = cargadorActivo();
  if (!carg.catalogo) {
    await carg.cargarCatalogo();
  }
  const cat = carg.catalogo;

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

  ui.estadoCarga.textContent = estadoApp.comunicacion
    ? "Descargando cerebros con comunicación..."
    : "Descargando cerebros clásicos...";
  await Promise.all([
    recargarRed("h0", ui.selH0.value),
    recargarRed("h1", ui.selH1.value),
    recargarRed("b0", ui.selB0.value),
    recargarRed("b1", ui.selB1.value),
  ]);
  ui.estadoCarga.textContent = textoEstadoPie();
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
  estadoApp.redes[slot] = await cargadorActivo().obtenerRed(idCerebro);
  ui.estadoCarga.textContent = textoEstadoPie();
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
    if (estadoApp.comunicacion && (e.key === "1" || e.key === "2" || e.key === "3")) {
      e.preventDefault();
      estadoApp.senalPendienteH0 = Number(e.key);
      return;
    }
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

  // 4. Botones táctiles α / β / γ para emitir señal como H0 en modo Jugar + COM
  for (const btn of ui.pingBtns) {
    btn.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      if (estadoApp.modo !== "jugar" || !estadoApp.comunicacion || sim.juegoTerminado) return;
      const s = Number(btn.dataset.sim || 0);
      if (s >= 1 && s <= 3) estadoApp.senalPendienteH0 = s;
    });
  }
}

async function iniciar() {
  try {
    if (await verificarActualizacionAutomatica()) return;
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") {
        verificarActualizacionAutomatica();
        audio.reanudar();
      } else {
        detenerNarracionLore();
        audio.suspender();
      }
    });

    // Desbloquear Web Audio en el primer toque o tecla (requisito de Safari/Chrome móvil)
    const desbloquearUnaVez = () => {
      audio.desbloquear(temaMusicaActual());
      ui.estadoCarga.textContent = textoEstadoPie();
      window.removeEventListener("pointerdown", desbloquearUnaVez);
      window.removeEventListener("keydown", desbloquearUnaVez);
    };
    window.addEventListener("pointerdown", desbloquearUnaVez, { passive: true });
    window.addEventListener("keydown", desbloquearUnaVez, { passive: true });

    ui.estadoCarga.textContent = "Cargando catálogos de cerebros...";
    try {
      await cargadorCom.cargarCatalogo();
      estadoApp.comDisponible = (cargadorCom.catalogo?.heroes?.length || 0) > 0;
    } catch {
      estadoApp.comDisponible = false;
    }
    if (!estadoApp.comDisponible) {
      ui.btnModoCom.classList.add("oculto");
    }

    ui.selH0.addEventListener("change", () => recargarRed("h0", ui.selH0.value));
    ui.selH1.addEventListener("change", () => recargarRed("h1", ui.selH1.value));
    ui.selB0.addEventListener("change", () => recargarRed("b0", ui.selB0.value));
    ui.selB1.addEventListener("change", () => recargarRed("b1", ui.selB1.value));

    ui.btnModoIA.addEventListener("click", () => cambiarModo("ia"));
    ui.btnModoJugar.addEventListener("click", () => cambiarModo("jugar"));
    ui.btnInfo.addEventListener("click", abrirInfoModal);
    const velocidadesNarrador = [
      { label: "1.2x", rate: 1.18 },
      { label: "1.4x", rate: 1.38 },
      { label: "1.0x", rate: 1.0 },
    ];
    let velNarrIdx = 0;
    ui.btnVelNarrar.addEventListener("click", () => {
      velNarrIdx = (velNarrIdx + 1) % velocidadesNarrador.length;
      const sel = velocidadesNarrador[velNarrIdx];
      narrador.velocidad = sel.rate;
      ui.btnVelNarrar.textContent = sel.label;
      if (narrador.narrando) iniciarNarracionLore();
    });
    ui.btnNarrar.addEventListener("click", () => {
      if (narrador.narrando) {
        detenerNarracionLore();
      } else {
        if (!audio.habilitado) {
          audio.alternarAudio("aventura");
          ui.btnAudio.textContent = "🔊";
        } else {
          audio.desbloquear("aventura");
          audio.establecerMusica("aventura");
        }
        iniciarNarracionLore();
        ui.estadoCarga.textContent = textoEstadoPie();
      }
    });
    ui.btnCerrarInfo.addEventListener("click", cerrarInfoModal);
    ui.btnVolverBosque.addEventListener("click", cerrarInfoModal);
    ui.infoModal.addEventListener("click", (ev) => {
      if (ev.target === ui.infoModal) cerrarInfoModal();
    });
    window.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && ui.infoModal && !ui.infoModal.classList.contains("oculto")) {
        cerrarInfoModal();
      }
    });
    ui.btnModoCom.addEventListener("click", () => {
      if (!estadoApp.comDisponible) return;
      cargarModoCerebros(!estadoApp.comunicacion);
    });
    ui.btnReiniciar.addEventListener("click", reiniciarPartida);
    ui.btnBannerReiniciar.addEventListener("click", reiniciarPartida);
    ui.btnCompartirWA.addEventListener("click", compartirPorWhatsApp);
    ui.btnBannerWhatsApp.addEventListener("click", compartirPorWhatsApp);
    ui.btnAudio.addEventListener("click", () => {
      const activo = audio.alternarAudio(temaMusicaActual());
      if (!activo) detenerNarracionLore();
      ui.btnAudio.textContent = activo ? "🔊" : "🔇";
      ui.estadoCarga.textContent = textoEstadoPie();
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
    await cargarModoCerebros(estadoApp.comDisponible);
  } catch (err) {
    console.error(err);
    ui.estadoCarga.textContent = `Error al cargar cerebros: ${err.message}`;
  }
}

iniciar();
