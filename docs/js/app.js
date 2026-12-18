import {
  BosqueSim,
  CargadorCerebros,
  extraerCaracteristicasHeroe,
  extraerCaracteristicasBestia,
  extraerCaracteristicasHeroeCom,
  extraerCaracteristicasBestiaCom,
  extraerCaracteristicasHeroeV3,
  extraerCaracteristicasBestiaV3,
  SIMBOLOS_SENAL,
  COLORES_SENAL,
  SIMBOLOS_SENAL_BESTIA,
  COLORES_SENAL_BESTIA,
} from "./bosque_engine.js?v=12";
import { SpritesWeb } from "./sprites_web.js?v=12";
import { AudioBosque, NarradorLore } from "./audio_bosque.js?v=12";

const APP_VERSION = "2026.12.17-v12";
const URL_PUBLICA = "https://felixlares.github.io/nano_ia/";

const TAM = 24;
const canvas = document.getElementById("bosqueCanvas");
const ctx = canvas.getContext("2d");
ctx.imageSmoothingEnabled = false;

const sprites = new SpritesWeb(TAM);
const sim = new BosqueSim(2, { comunicacion: true, modoCooperativo: true, modoMision: true });
const cargadorClasico = new CargadorCerebros("cerebros");
const cargadorCom = new CargadorCerebros("cerebros_com");
const cargadorV3 = new CargadorCerebros("cerebros_v3");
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
  btnRayosX: document.getElementById("btnRayosX"),
  xrayPanel: document.getElementById("xrayPanel"),
  xrayFocoBtns: [...document.querySelectorAll(".xray-focos .xray-pill")],
  btnXrayMem: document.getElementById("btnXrayMem"),
  btnXrayDic: document.getElementById("btnXrayDic"),
  xrayMente: document.getElementById("xrayMente"),
  xrayRadio: document.getElementById("xrayRadio"),
  xrayDicCard: document.getElementById("xrayDicCard"),
  xrayDicBody: document.getElementById("xrayDicBody"),
  btnCerrarDic: document.getElementById("btnCerrarDic"),
  hudComBar: document.getElementById("hudComBar"),
  hudTareasBar: document.getElementById("hudTareasBar"),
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
  modoGen: "v3", // "v3" | "com" | "clasico"
  comunicacion: true,
  modoMision: true,
  comDisponible: false,
  v3Disponible: false,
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
  xray: {
    activo: false,
    foco: "all", // "all" | "h0" | "h1" | "b0" | "b1"
    memoria: true,
    dicAbierto: false,
    ultimaRadio: null,
  },
  diagnostico: { h0: null, h1: null, b0: null, b1: null },
};

function cargadorActivo() {
  if (estadoApp.modoGen === "v3" && estadoApp.v3Disponible) return cargadorV3;
  if (estadoApp.modoGen === "com" && estadoApp.comDisponible) return cargadorCom;
  return cargadorClasico;
}

function textoEstadoPie() {
  const modoStr =
    estadoApp.modoGen === "v3"
      ? "🔥 V3 Táctico (Tareas+Fuego+COM)"
      : estadoApp.modoGen === "com"
      ? "🗣️ COM (αβγ vs ΩΨΔ)"
      : "🌲 Clásico";
  if (!audio.desbloqueado) {
    return `v12 · ${modoStr} · Toca la pantalla para activar sonido`;
  }
  return audio.habilitado
    ? `v12 · ${modoStr} · Audio 🔊`
    : `v12 · ${modoStr} · Audio silenciado 🔇`;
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

function renderizarCorazones(j) {
  if (j.hp <= 0) {
    return sim.modoMision && j.paralizado
      ? '<span class="paralizado-txt">❄️ PARALIZADO</span>'
      : '<span class="ko">CAÍDO</span>';
  }
  return "❤️".repeat(j.hp);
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
  ui.h0Hp.innerHTML = renderizarCorazones(h0);
  ui.h0Pts.textContent = `${Math.round(h0.puntuacionActual)} pts · 🍎${h0.frutasComidas}`;
  ui.h1Hp.innerHTML = renderizarCorazones(h1);
  ui.h1Pts.textContent = `${Math.round(h1.puntuacionActual)} pts · 🍎${h1.frutasComidas}`;

  if (ui.hudTareasBar) {
    const mostrarTareas = sim.modoMision && sim.faseJuego < 3;
    ui.hudTareasBar.classList.toggle("oculto", !mostrarTareas);
    if (mostrarTareas) {
      ui.hudTareasBar.classList.toggle("abierta", sim.salidaAbierta);
      if (sim.salidaAbierta) {
        ui.hudTareasBar.innerHTML = "🔓 <b>¡PORTAL ABIERTO!</b> Cruza la salida";
      } else {
        const chips = (sim.tareasActivas || []).map((t) => {
          const cls = t.completada ? "tarea-chip ok" : "tarea-chip";
          if (t.tipo === "frutas") return `<span class="${cls}">🍎 ${t.progreso}/${t.meta}</span>`;
          if (t.tipo === "switch") return `<span class="${cls}">🔘 Switch ${t.progreso}/1</span>`;
          return `<span class="${cls}">💎 Gemas ${t.progreso}/${t.meta}</span>`;
        });
        ui.hudTareasBar.innerHTML = `<span>🔒 Portal:</span> ${chips.join(" ")}`;
      }
    }
  }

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

  // 2b. Rayos-X: Mapa de calor de memoria episódica (400 pasos)
  if (estadoApp.xray.activo && estadoApp.xray.memoria) {
    dibujarMapaMemoriaXray();
  }

  // 3. Portales (entrada azul y salida dorada animada o trancada 🔒 en v3)
  ctx.drawImage(sprites.entrada, sim.entrada.x * TAM, sim.entrada.y * TAM);
  const spriteSalida = sprites.salidas[Math.floor(estadoApp.frameRender / 4) % 2];
  ctx.drawImage(spriteSalida, sim.salida.x * TAM, sim.salida.y * TAM);
  if (sim.modoMision && !sim.salidaAbierta) {
    const sx = sim.salida.x * TAM;
    const sy = sim.salida.y * TAM;
    ctx.save();
    ctx.fillStyle = "rgba(18, 12, 30, 0.62)";
    ctx.fillRect(sx, sy, TAM, TAM);
    ctx.strokeStyle = "#ff5c6c";
    ctx.lineWidth = 2;
    ctx.strokeRect(sx + 1.5, sy + 1.5, TAM - 3, TAM - 3);
    ctx.beginPath();
    ctx.moveTo(sx + 4, sy + 4);
    ctx.lineTo(sx + TAM - 4, sy + TAM - 4);
    ctx.moveTo(sx + TAM - 4, sy + 4);
    ctx.lineTo(sx + 4, sy + TAM - 4);
    ctx.stroke();
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("🔒", sx + TAM / 2, sy + TAM / 2 + 1);
    ctx.restore();
  }

  // 3b. Objetos de tareas v3 (Switch Rúnico 🔘 y Gemas 💎)
  if (sim.modoMision) {
    if (sim.switchPos) {
      const swx = sim.switchPos.x * TAM;
      const swy = sim.switchPos.y * TAM;
      const pulso = 0.72 + 0.28 * Math.sin(estadoApp.frameRender * 0.45);
      const colSw = sim.switchActivado ? "#5af296" : `rgba(255, 204, 64, ${pulso.toFixed(2)})`;
      ctx.save();
      ctx.fillStyle = "#241d35";
      ctx.fillRect(swx + 3, swy + 3, TAM - 6, TAM - 6);
      ctx.strokeStyle = colSw;
      ctx.lineWidth = 2;
      ctx.strokeRect(swx + 3, swy + 3, TAM - 6, TAM - 6);
      ctx.fillStyle = colSw;
      ctx.beginPath();
      ctx.arc(swx + TAM / 2, swy + TAM / 2, 4.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    for (const g of (sim.gemas || [])) {
      const cx = g.x * TAM + TAM / 2;
      const cy = g.y * TAM + TAM / 2 + Math.sin(estadoApp.frameRender * 0.35 + g.x) * 1.5;
      ctx.save();
      ctx.fillStyle = "#42ecff";
      ctx.strokeStyle = "#e6fcff";
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(cx, cy - 8);
      ctx.lineTo(cx + 7, cy);
      ctx.lineTo(cx, cy + 8);
      ctx.lineTo(cx - 7, cy);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }
  }

  // 4. Árboles y frutas
  for (const a of sim.arboles) ctx.drawImage(sprites.arbol, a.x * TAM, a.y * TAM);
  for (const f of sim.frutas) ctx.drawImage(sprites.fruta, f.x * TAM, f.y * TAM);

  // 4b. Llamaradas activas de Aliento de Fuego de los Dragones (v3)
  if (sim.llamasActivas && sim.llamasActivas.length > 0) {
    ctx.save();
    for (const ll of sim.llamasActivas) {
      const intensidad = ll.ttl >= 2 ? 0.92 : 0.52;
      ctx.globalAlpha = intensidad;
      for (const c of ll.celdas) {
        const cx = c.x * TAM + TAM / 2;
        const cy = c.y * TAM + TAM / 2;
        const grad = ctx.createRadialGradient(cx, cy, 2, cx, cy, TAM * 0.56);
        grad.addColorStop(0, "#fff48c");
        grad.addColorStop(0.48, "#ff8b26");
        grad.addColorStop(1, "rgba(235, 42, 18, 0.15)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, TAM * 0.54, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.restore();
  }

  // 5. Dragones IA animados (B0 carmesí, B1 obsidiana/esmeralda)
  sim.criaturas.forEach((c, idx) => {
    const frameAla = (Math.floor(estadoApp.frameRender / 3) + idx) % 2;
    ctx.drawImage(sprites.dragones[idx % 2][frameAla], c.x * TAM, c.y * TAM);
  });

  // 6. Héroes estilo Link (activos y paralizados ❄️ en v3)
  sim.jugadores.forEach((j, idx) => {
    const px = j.x * TAM;
    const py = j.y * TAM;
    if (j.hp <= 0) {
      if (sim.modoMision && j.paralizado) {
        ctx.save();
        ctx.globalAlpha = 0.72;
        ctx.drawImage(sprites.heroes[idx % 2], px, py);
        ctx.globalAlpha = 1.0;
        ctx.fillStyle = "rgba(102, 214, 255, 0.38)";
        ctx.fillRect(px + 1, py + 1, TAM - 2, TAM - 2);
        ctx.strokeStyle = "#8cf0ff";
        ctx.lineWidth = 2;
        ctx.strokeRect(px + 1.5, py + 1.5, TAM - 3, TAM - 3);
        ctx.font = "10px sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("❄️", px + TAM / 2, py + 5);
        ctx.restore();
      }
      return;
    }

    if (sim.enZonaSegura(j.x, j.y)) {
      ctx.beginPath();
      ctx.strokeStyle = "rgba(120, 238, 168, 0.9)";
      ctx.lineWidth = 1.5;
      ctx.arc(px + TAM / 2, py + TAM / 2, TAM / 2 - 1, 0, Math.PI * 2);
      ctx.stroke();
    } else if (estadoApp.modo === "jugar" && idx === 0) {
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

  // 7c. Rayos-X Cerebral: flechas de Q-values y enlaces acústicos
  if (estadoApp.xray.activo) {
    dibujarOverlayRayosX();
    actualizarPanelRayosX();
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

const ICONOS_ACCION = ["⬆️", "⬇️", "⬅️", "➡️", "⏸️", "🔥"];
const DELTAS_ACCION = [
  [0, -1],
  [0, 1],
  [-1, 0],
  [1, 0],
  [0, 0],
  [0, 0],
];

function obtenerDiccionarioLenguaje() {
  return cargadorActivo().catalogo?.diccionario_lenguaje || null;
}

function traducirSenalEmergente(esDragon, simCod) {
  const dic = obtenerDiccionarioLenguaje();
  const bloque = esDragon ? dic?.bestias : dic?.heroes;
  const info = bloque?.simbolos?.[String(simCod)];
  if (!info) return null;
  return info;
}

function dibujarMapaMemoriaXray() {
  const foco = estadoApp.xray.foco;
  const capas = [];
  if (foco === "all") {
    capas.push({ vis: sim.visHeroes[0], ult: sim.ultHeroes[0], rgb: "78, 220, 120" });
    capas.push({ vis: sim.visHeroes[1], ult: sim.ultHeroes[1], rgb: "92, 178, 250" });
  } else if (foco === "h0") {
    capas.push({ vis: sim.visHeroes[0], ult: sim.ultHeroes[0], rgb: "78, 220, 120" });
  } else if (foco === "h1") {
    capas.push({ vis: sim.visHeroes[1], ult: sim.ultHeroes[1], rgb: "92, 178, 250" });
  } else if (foco === "b0") {
    capas.push({ vis: sim.visBestias[0], ult: sim.ultBestias[0], rgb: "255, 85, 85" });
  } else if (foco === "b1") {
    capas.push({ vis: sim.visBestias[1], ult: sim.ultBestias[1], rgb: "255, 165, 56" });
  }

  const cols = sim.columnas;
  const filas = sim.filas;
  const pasoAct = Math.max(1, sim.pasosActuales);

  for (const capa of capas) {
    if (!capa.vis || !capa.ult) continue;
    for (let y = 0; y < filas; y++) {
      const off = y * cols;
      for (let x = 0; x < cols; x++) {
        const v = capa.vis[off + x];
        if (v <= 0) continue;
        const u = capa.ult[off + x];
        const rec = u >= 0 ? Math.max(0.15, 1.0 - (pasoAct - u) / Math.max(40, sim.maxPasos * 0.5)) : 0.15;
        const intensidad = Math.min(1.0, v / 5.0) * 0.22 + rec * 0.24;
        const alpha = foco === "all" ? intensidad * 0.55 : intensidad;
        ctx.fillStyle = `rgba(${capa.rgb}, ${alpha.toFixed(3)})`;
        ctx.fillRect(x * TAM + 2, y * TAM + 2, TAM - 4, TAM - 4);
      }
    }
  }
}

function dibujarFlechaQ(cx, cy, dx, dy, largo, color, alpha, grueso) {
  const ex = cx + dx * largo;
  const ey = cy + dy * largo;
  ctx.save();
  ctx.globalAlpha = alpha;
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = grueso;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(cx + dx * 6, cy + dy * 6);
  ctx.lineTo(ex, ey);
  ctx.stroke();

  // Punta de flecha
  const ang = Math.atan2(dy, dx);
  const head = 4.5 + grueso * 0.6;
  ctx.beginPath();
  ctx.moveTo(ex, ey);
  ctx.lineTo(ex - head * Math.cos(ang - 0.55), ey - head * Math.sin(ang - 0.55));
  ctx.lineTo(ex - head * Math.cos(ang + 0.55), ey - head * Math.sin(ang + 0.55));
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function dibujarOverlayRayosX() {
  const foco = estadoApp.xray.foco;
  const entidades = [
    { key: "h0", esDragon: false, idx: 0, x: sim.jugadores[0].x, y: sim.jugadores[0].y, vivo: sim.jugadores[0].hp > 0, color: "#5cf278" },
    { key: "h1", esDragon: false, idx: 1, x: sim.jugadores[1].x, y: sim.jugadores[1].y, vivo: sim.jugadores[1].hp > 0, color: "#66beff" },
    { key: "b0", esDragon: true, idx: 0, x: sim.criaturas[0].x, y: sim.criaturas[0].y, vivo: true, color: "#ff5c5c" },
    { key: "b1", esDragon: true, idx: 1, x: sim.criaturas[1].x, y: sim.criaturas[1].y, vivo: true, color: "#ffaa44" },
  ];

  // 1. Enlaces acústicos: si un agente está oyendo una señal vigente de su compañero
  if (estadoApp.comunicacion) {
    for (const ent of entidades) {
      if (!ent.vivo) continue;
      if (foco !== "all" && foco !== ent.key) continue;
      const canal = ent.esDragon ? sim.senalesBestias : sim.senalesHeroes;
      const otro = canal?.[1 - ent.idx];
      if (!otro) continue;
      const edad = sim.pasosActuales - otro.paso;
      if (otro.simbolo > 0 && edad >= 0 && edad < sim.ttlSenal) {
        const paletaCol = ent.esDragon ? COLORES_SENAL_BESTIA : COLORES_SENAL;
        const col = paletaCol[otro.simbolo] || ent.color;
        const sx = otro.x * TAM + TAM / 2;
        const sy = otro.y * TAM + TAM / 2;
        const tx = ent.x * TAM + TAM / 2;
        const ty = ent.y * TAM + TAM / 2;
        ctx.save();
        ctx.strokeStyle = col;
        ctx.globalAlpha = 0.52 * Math.max(0.25, 1.0 - edad / sim.ttlSenal);
        ctx.lineWidth = 1.6;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.lineTo(tx, ty);
        ctx.stroke();
        ctx.restore();
      }
    }
  }

  // 2. Flechas de intención (Q-values) alrededor de cada agente inspeccionado
  for (const ent of entidades) {
    if (!ent.vivo) continue;
    if (foco !== "all" && foco !== ent.key) continue;
    const diag = estadoApp.diagnostico[ent.key];
    const cx = ent.x * TAM + TAM / 2;
    const cy = ent.y * TAM + TAM / 2;

    // Aro de foco seleccionado
    if (foco === ent.key) {
      ctx.save();
      ctx.strokeStyle = "#f460ff";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, TAM * 0.68, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    if (!diag || !diag.probsMov) continue;

    const esSolo = foco === ent.key;
    const escala = esSolo ? 24 : 18;
    for (let a = 0; a < 4; a++) {
      const p = diag.probsMov[a] || 0;
      const ganadora = a === diag.accion;
      if (!ganadora && p < 0.12) continue;
      const [dx, dy] = DELTAS_ACCION[a];
      const largo = 9 + p * escala;
      const color = ganadora ? "#ffe052" : ent.color;
      const alpha = ganadora ? 0.96 : Math.min(0.68, 0.22 + p * 0.7);
      const grueso = ganadora ? (esSolo ? 2.8 : 2.2) : 1.3;
      dibujarFlechaQ(cx, cy, dx, dy, largo, color, alpha, grueso);
    }

    // Si decidió quedarse quieto (4) o lanzar Fuego 🔥 (5)
    if (diag.accion === 4 || diag.accion === 5) {
      ctx.save();
      ctx.strokeStyle = diag.accion === 5 ? "#ff7024" : "#ffe052";
      ctx.globalAlpha = 0.9;
      ctx.lineWidth = diag.accion === 5 ? 2.6 : 1.8;
      ctx.setLineDash(diag.accion === 5 ? [] : [3, 2]);
      ctx.beginPath();
      ctx.arc(cx, cy, TAM * 0.58, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    // Etiqueta de Q máximo sobre el agente enfocado
    if (esSolo && diag.qMov) {
      const qMax = diag.qMov[diag.accion];
      const conf = Math.round((diag.probsMov[diag.accion] || 0) * 100);
      const tag = `${ent.key.toUpperCase()} Q:${qMax >= 0 ? "+" : ""}${qMax.toFixed(1)} (${conf}%)`;
      ctx.save();
      ctx.font = "bold 10px ui-monospace, Consolas, monospace";
      const tw = ctx.measureText(tag).width + 8;
      const bx = Math.max(2, Math.min(canvas.width - tw - 2, Math.round(cx - tw / 2)));
      const by = Math.min(canvas.height - 16, Math.round(cy + TAM / 2 + 4));
      ctx.fillStyle = "rgba(14, 11, 24, 0.86)";
      ctx.fillRect(bx, by, tw, 14);
      ctx.strokeStyle = ent.color;
      ctx.lineWidth = 1;
      ctx.strokeRect(bx + 0.5, by + 0.5, tw - 1, 13);
      ctx.fillStyle = "#fff";
      ctx.textBaseline = "middle";
      ctx.fillText(tag, bx + 4, by + 7.5);
      ctx.restore();
    }
  }
}

function actualizarPanelRayosX() {
  if (!ui.xrayMente || !ui.xrayRadio) return;
  const foco = estadoApp.xray.foco;

  if (foco === "all") {
    const chips = ["h0", "h1", "b0", "b1"].map((k) => {
      const d = estadoApp.diagnostico[k];
      if (!d || !d.probsMov) return `<span class="xray-q-chip">${k.toUpperCase()}:--</span>`;
      const conf = Math.round((d.probsMov[d.accion] || 0) * 100);
      return `<span class="xray-q-chip top">${k.toUpperCase()} ${ICONOS_ACCION[d.accion]}${conf}%</span>`;
    });
    ui.xrayMente.innerHTML = chips.join("");
  } else {
    const d = estadoApp.diagnostico[foco];
    if (!d || !d.qMov) {
      const nota = foco === "h0" && estadoApp.modo === "jugar" ? "Controlado por ti (humano)" : "Sin cerebro activo";
      ui.xrayMente.innerHTML = `<span class="xray-q-chip">${foco.toUpperCase()}: ${nota}</span>`;
    } else {
      const esDragon = foco.startsWith("b");
      const chipsMov = [];
      for (let a = 0; a < d.qMov.length; a++) {
        const cls = a === d.accion ? "xray-q-chip top" : "xray-q-chip";
        const ic = ICONOS_ACCION[a] || `A${a}`;
        chipsMov.push(`<span class="${cls}">${ic}${d.qMov[a].toFixed(1)}</span>`);
      }
      if (estadoApp.comunicacion && d.qSen) {
        const pal = esDragon ? SIMBOLOS_SENAL_BESTIA : SIMBOLOS_SENAL;
        const simTxt = pal[d.senal] || "·";
        const confS = Math.round((d.probsSen?.[d.senal] || 0) * 100);
        chipsMov.push(`<span class="xray-q-chip top">🗣️${simTxt} ${confS}%</span>`);
      }
      ui.xrayMente.innerHTML = chipsMov.join("");
    }
  }

  // Radio / Traductor del lenguaje emergente en vivo
  if (!estadoApp.comunicacion) {
    ui.xrayRadio.textContent = "📡 Modo Clásico (sin canal de comunicación)";
    return;
  }

  // Buscar la señal más reciente emitida (o filtrada por foco si hay un agente seleccionado)
  const candidatas = [];
  (sim.senalesHeroes || []).forEach((e, idx) => {
    const key = `h${idx}`;
    if (foco !== "all" && foco !== key) return;
    const edad = sim.pasosActuales - e.paso;
    if (e.simbolo > 0 && edad >= 0 && edad < sim.ttlSenal) {
      candidatas.push({ key, esDragon: false, sim: e.simbolo, paso: e.paso });
    }
  });
  (sim.senalesBestias || []).forEach((e, idx) => {
    const key = `b${idx}`;
    if (foco !== "all" && foco !== key) return;
    const edad = sim.pasosActuales - e.paso;
    if (e.simbolo > 0 && edad >= 0 && edad < sim.ttlSenal) {
      candidatas.push({ key, esDragon: true, sim: e.simbolo, paso: e.paso });
    }
  });
  candidatas.sort((a, b) => b.paso - a.paso);

  if (candidatas.length > 0) {
    estadoApp.xray.ultimaRadio = candidatas[0];
  }

  const r = estadoApp.xray.ultimaRadio;
  if (!r) {
    ui.xrayRadio.textContent = "📡 Silencio en el bosque — esperando señal...";
    return;
  }
  const palSim = r.esDragon ? SIMBOLOS_SENAL_BESTIA : SIMBOLOS_SENAL;
  const palCol = r.esDragon ? COLORES_SENAL_BESTIA : COLORES_SENAL;
  const glifo = palSim[r.sim] || "?";
  const color = palCol[r.sim] || "#40e6ff";
  const trad = traducirSenalEmergente(r.esDragon, r.sim);
  const glosa = trad ? trad.significado : "Señal emergente";
  const liftTxt = trad && trad.lift_principal > 1.05 ? ` · ${trad.lift_principal}x` : "";
  const oyTxt = trad?.oyente?.cambio_pct ? ` · ${trad.oyente.cambio_pct}% infl.` : "";
  ui.xrayRadio.style.borderLeftColor = color;
  ui.xrayRadio.innerHTML =
    `📡 <b>${r.key.toUpperCase()}</b> [<span style="color:${color};font-weight:900">${glifo}</span>] → ` +
    `<b>${glosa}</b><span style="opacity:.78">${liftTxt}${oyTxt}</span>`;
}

function renderizarDiccionarioEmergente() {
  if (!ui.xrayDicBody) return;
  const dic = obtenerDiccionarioLenguaje();
  if (!dic) {
    ui.xrayDicBody.innerHTML =
      `<p style="color:var(--muted);margin:0">Activa el modo <b>🗣️ COM</b> para consultar el diccionario causal generado con <code>analizar_lenguaje.py</code>.</p>`;
    return;
  }

  const renderGrupo = (titulo, grupo, palCol) => {
    const filas = ["1", "2", "3"].map((cod) => {
      const s = grupo?.simbolos?.[cod];
      if (!s) return "";
      const col = palCol[Number(cod)] || "#fff";
      const ctxs = (s.contextos || [])
        .slice(0, 2)
        .map((c) => `${c.corta} (${c.prob_pct}%, ${c.lift}x)`)
        .join(" · ");
      const oy = s.oyente?.resumen || "Sin medición";
      return `
        <div class="dic-row">
          <div class="dic-row-top">
            <span class="dic-sym" style="color:${col}">${s.simbolo}</span>
            <span class="dic-glosa">${s.significado}</span>
            <span class="dic-freq">${s.frecuencia_pct}%</span>
          </div>
          <div class="dic-meta">${ctxs || "Uso exploratorio general"}</div>
          <div class="dic-meta">↳ Oyente: ${oy}</div>
        </div>`;
    });
    return `<div class="dic-sec-title">${titulo} <span style="opacity:.65;font-weight:600">(silencio ${grupo?.silencio_pct ?? 0}%)</span></div>${filas.join("")}`;
  };

  const res = dic.resumen || {};
  const cabecera = `<div class="dic-meta">Evaluado en ${dic.episodios_evaluados || 0} partidas deterministas · Héroes ${res.victorias_heroes_pct ?? 0}% vs Dragones ${res.victorias_dragones_pct ?? 0}%</div>`;
  ui.xrayDicBody.innerHTML =
    cabecera +
    renderGrupo("🗣️ Héroes (H0 ↔ H1)", dic.heroes, COLORES_SENAL) +
    renderGrupo("🐉 Dragones (B0 ↔ B1)", dic.bestias, COLORES_SENAL_BESTIA);
}

function seleccionarFocoXray(nuevoFoco) {
  estadoApp.xray.foco = nuevoFoco;
  estadoApp.xray.ultimaRadio = null;
  for (const btn of ui.xrayFocoBtns) {
    btn.classList.toggle("activo", btn.dataset.foco === nuevoFoco);
  }
  dibujarBosque();
}

function alternarRayosX(forzar = null) {
  estadoApp.xray.activo = forzar === null ? !estadoApp.xray.activo : Boolean(forzar);
  ui.btnRayosX.classList.toggle("activo", estadoApp.xray.activo);
  ui.xrayPanel.classList.toggle("oculto", !estadoApp.xray.activo);
  if (!estadoApp.xray.activo) {
    estadoApp.xray.dicAbierto = false;
    ui.xrayDicCard.classList.add("oculto");
    ui.btnXrayDic.classList.remove("activo");
  }
  dibujarBosque();
}

function decidirHeroe(idx, estadosH) {
  const key = idx === 0 ? "h0" : "h1";
  const j = sim.jugadores[idx];
  const paralizado = sim.modoMision && j.hp <= 0 && j.paralizado;
  if (j.hp <= 0 && !paralizado) {
    estadoApp.diagnostico[key] = null;
    return { accion: 4, senal: 0 };
  }
  const red = idx === 0 ? estadoApp.redes.h0 : estadoApp.redes.h1;
  if (!red) {
    estadoApp.diagnostico[key] = null;
    return {
      accion: paralizado ? 4 : Math.floor(Math.random() * 5),
      senal: estadoApp.comunicacion ? Math.floor(Math.random() * 4) : 0,
    };
  }
  let feat;
  if (red.numEntradas === 273) {
    feat = extraerCaracteristicasHeroeV3(estadosH[idx]);
  } else if (estadoApp.comunicacion && red.tieneComunicacion) {
    feat = extraerCaracteristicasHeroeCom(estadosH[idx]);
  } else {
    feat = extraerCaracteristicasHeroe(estadosH[idx]);
  }
  const det = red.elegirDecisionDetallada(feat);
  estadoApp.diagnostico[key] = det;
  return {
    accion: paralizado ? 4 : det.accion,
    senal: estadoApp.comunicacion && red.tieneComunicacion ? det.senal : 0,
  };
}

function decidirBestia(idx, estadosB) {
  const key = idx === 0 ? "b0" : "b1";
  const red = idx === 0 ? estadoApp.redes.b0 : estadoApp.redes.b1;
  if (!red) {
    estadoApp.diagnostico[key] = null;
    return {
      accion: Math.floor(Math.random() * (sim.modoMision ? 6 : 5)),
      senal: estadoApp.comunicacion ? Math.floor(Math.random() * 4) : 0,
    };
  }
  let feat;
  if (red.numEntradas === 253) {
    feat = extraerCaracteristicasBestiaV3(estadosB[idx]);
  } else if (estadoApp.comunicacion && red.tieneComunicacion) {
    feat = extraerCaracteristicasBestiaCom(estadosB[idx]);
  } else {
    feat = extraerCaracteristicasBestia(estadosB[idx]);
  }
  const det = red.elegirDecisionDetallada(feat);
  estadoApp.diagnostico[key] = det;
  return { accion: det.accion, senal: estadoApp.comunicacion && red.tieneComunicacion ? det.senal : 0 };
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
  if (evs.includes("switch_activado")) audio.sonidoSwitch();
  if (evs.includes("gema")) audio.sonidoGema();
  if (evs.includes("puerta_abierta")) audio.sonidoPuertaAbierta();
  if (evs.includes("rescate")) audio.sonidoRescate();
  if (evs.includes("fuego_dragon")) audio.sonidoFuegoDragon();
  if (evs.includes("cambio_fase")) audio.sonidoDescubrimiento();
  if (evs.includes("entrada_niebla")) audio.establecerMusica("terror");
  if (evs.includes("paralizado")) {
    audio.sonidoParalizado();
  } else if (evs.includes("muerte_dragon")) {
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
    estadoApp.diagnostico.h0 = null;
    if (sim.jugadores[0].hp > 0) {
      if (estadoApp.colaAccionesH0.length > 0) {
        accH0 = estadoApp.colaAccionesH0.shift();
      } else if (estadoApp.accionMantenerH0 !== null) {
        accH0 = estadoApp.accionMantenerH0;
      } else {
        accH0 = 4;
      }
      if (accH0 !== 4) estadoApp.pasosUsuario += 1;
      if (estadoApp.comunicacion && estadoApp.senalPendienteH0 > 0) {
        senH0 = estadoApp.senalPendienteH0;
        estadoApp.senalPendienteH0 = 0;
      }
    } else {
      accH0 = 4;
      // Si el jugador está paralizado en v3, todavía puede emitir señales α/β/γ para pedir rescate
      if (sim.modoMision && sim.jugadores[0].paralizado && estadoApp.comunicacion && estadoApp.senalPendienteH0 > 0) {
        senH0 = estadoApp.senalPendienteH0;
        estadoApp.senalPendienteH0 = 0;
      }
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
  estadoApp.xray.ultimaRadio = null;
  estadoApp.diagnostico = { h0: null, h1: null, b0: null, b1: null };
  ui.bannerOverlay.classList.add("oculto");
  sim.configurarModo({
    comunicacion: estadoApp.comunicacion,
    modoCooperativo: estadoApp.comunicacion,
    modoMision: estadoApp.modoMision,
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

async function cargarModoCerebros(modoDeseado) {
  let gen = modoDeseado;
  if (gen === true) gen = estadoApp.v3Disponible ? "v3" : (estadoApp.comDisponible ? "com" : "clasico");
  if (gen === false) gen = "clasico";
  if (gen === "v3" && !estadoApp.v3Disponible) gen = estadoApp.comDisponible ? "com" : "clasico";
  if (gen === "com" && !estadoApp.comDisponible) gen = "clasico";

  estadoApp.modoGen = gen;
  estadoApp.comunicacion = gen === "v3" || gen === "com";
  estadoApp.modoMision = gen === "v3";

  ui.btnModoCom.classList.toggle("activo", estadoApp.comunicacion);
  ui.btnModoCom.classList.toggle("modo-v3", gen === "v3");
  ui.btnModoCom.textContent = gen === "v3" ? "🔥 V3" : (gen === "com" ? "🗣️ COM" : "🌲 Clásico");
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

  ui.estadoCarga.textContent =
    gen === "v3"
      ? "Descargando cerebros v3 (Tareas+Fuego+COM)..."
      : gen === "com"
      ? "Descargando cerebros con comunicación..."
      : "Descargando cerebros clásicos...";
  await Promise.all([
    recargarRed("h0", ui.selH0.value),
    recargarRed("h1", ui.selH1.value),
    recargarRed("b0", ui.selB0.value),
    recargarRed("b1", ui.selB1.value),
  ]);
  ui.estadoCarga.textContent = textoEstadoPie();
  renderizarDiccionarioEmergente();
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
    // En Visor IA con Rayos-X activo, tocar un agente lo enfoca directamente
    if (estadoApp.modo === "ia" && estadoApp.xray.activo) {
      const rect = canvas.getBoundingClientRect();
      const gx = ((ev.clientX - rect.left) / rect.width) * sim.columnas;
      const gy = ((ev.clientY - rect.top) / rect.height) * sim.filas;
      const ents = [
        { k: "h0", x: sim.jugadores[0].x + 0.5, y: sim.jugadores[0].y + 0.5 },
        { k: "h1", x: sim.jugadores[1].x + 0.5, y: sim.jugadores[1].y + 0.5 },
        { k: "b0", x: sim.criaturas[0].x + 0.5, y: sim.criaturas[0].y + 0.5 },
        { k: "b1", x: sim.criaturas[1].x + 0.5, y: sim.criaturas[1].y + 0.5 },
      ];
      let mejor = null;
      let dMin = 2.0;
      for (const e of ents) {
        const d = Math.hypot(e.x - gx, e.y - gy);
        if (d < dMin) {
          dMin = d;
          mejor = e.k;
        }
      }
      if (mejor) seleccionarFocoXray(mejor === estadoApp.xray.foco ? "all" : mejor);
      return;
    }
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
      await cargadorV3.cargarCatalogo();
      estadoApp.v3Disponible = (cargadorV3.catalogo?.heroes?.length || 0) > 0;
    } catch {
      estadoApp.v3Disponible = false;
    }
    try {
      await cargadorCom.cargarCatalogo();
      estadoApp.comDisponible = (cargadorCom.catalogo?.heroes?.length || 0) > 0;
    } catch {
      estadoApp.comDisponible = false;
    }
    if (!estadoApp.comDisponible && !estadoApp.v3Disponible) {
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
      const orden = [];
      if (estadoApp.v3Disponible) orden.push("v3");
      if (estadoApp.comDisponible) orden.push("com");
      orden.push("clasico");
      const idxActual = orden.indexOf(estadoApp.modoGen);
      const sig = orden[(idxActual + 1) % orden.length];
      cargarModoCerebros(sig);
    });
    ui.btnRayosX.addEventListener("click", () => alternarRayosX());
    for (const btn of ui.xrayFocoBtns) {
      btn.addEventListener("click", () => seleccionarFocoXray(btn.dataset.foco || "all"));
    }
    ui.btnXrayMem.addEventListener("click", () => {
      estadoApp.xray.memoria = !estadoApp.xray.memoria;
      ui.btnXrayMem.classList.toggle("activo", estadoApp.xray.memoria);
      dibujarBosque();
    });
    ui.btnXrayDic.addEventListener("click", () => {
      estadoApp.xray.dicAbierto = !estadoApp.xray.dicAbierto;
      ui.btnXrayDic.classList.toggle("activo", estadoApp.xray.dicAbierto);
      ui.xrayDicCard.classList.toggle("oculto", !estadoApp.xray.dicAbierto);
      if (estadoApp.xray.dicAbierto) renderizarDiccionarioEmergente();
    });
    ui.btnCerrarDic.addEventListener("click", () => {
      estadoApp.xray.dicAbierto = false;
      ui.btnXrayDic.classList.remove("activo");
      ui.xrayDicCard.classList.add("oculto");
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
    const modoInicial = estadoApp.v3Disponible ? "v3" : (estadoApp.comDisponible ? "com" : "clasico");
    await cargarModoCerebros(modoInicial);
  } catch (err) {
    console.error(err);
    ui.estadoCarga.textContent = `Error al cargar cerebros: ${err.message}`;
  }
}

iniciar();
