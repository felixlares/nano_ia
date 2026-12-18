/**
 * Motor del entorno "El Bosque" + Inferencia DQN (242 entradas Héroe / 230 entradas Dragón)
 * Portado fielmente de `entorno/bosque_env.py` y `agentes/nano_ia.py` para correr a 0 ms en el celular.
 */

const COLS = 20;
const FILAS = 30;
const MAX_PASOS = 400;
const RADIO_NIEBLA = 2;

export const NUM_CARACTERISTICAS_COM = 13;
export const NUM_CARACTERISTICAS_MISION_HEROE = 18;
export const NUM_CARACTERISTICAS_MISION_BESTIA = 10;
export const TIPOS_TAREA_V3 = ["frutas", "switch", "gemas"];
const DELTAS_CARD = [
  [0, -1],
  [0, 1],
  [-1, 0],
  [1, 0],
];
export const SIMBOLOS_SENAL = { 0: "·", 1: "α", 2: "β", 3: "γ" };
export const COLORES_SENAL = { 1: "#40e6ff", 2: "#ffce40", 3: "#f460ff" };
// Lengua ancestral de los Dragones (glifos y paleta volcánica independiente)
export const SIMBOLOS_SENAL_BESTIA = { 0: "·", 1: "Ω", 2: "Ψ", 3: "Δ" };
export const COLORES_SENAL_BESTIA = { 1: "#ff4b4b", 2: "#ff8c2e", 3: "#4eff7a" };

function _decodificarCapa(c, bufferInt16) {
  const wLen = c.out * c.in;
  const bLen = c.out;
  const w = new Float32Array(wLen);
  const b = new Float32Array(bLen);
  for (let i = 0; i < wLen; i++) {
    w[i] = bufferInt16[c.w_offset + i] * c.w_scale;
  }
  for (let i = 0; i < bLen; i++) {
    b[i] = bufferInt16[c.b_offset + i] * c.b_scale;
  }
  return { inDim: c.in, outDim: c.out, w, b };
}

function _aplicarCapaLineal(capa, x, relu) {
  const { inDim, outDim, w, b } = capa;
  const out = new Float32Array(outDim);
  for (let o = 0; o < outDim; o++) {
    let suma = b[o];
    const filaOff = o * inDim;
    for (let i = 0; i < inDim; i++) {
      suma += w[filaOff + i] * x[i];
    }
    out[o] = relu && suma < 0 ? 0 : suma;
  }
  return out;
}

function _argmax(arr) {
  let mejorIdx = 0;
  let mejorVal = arr[0];
  for (let i = 1; i < arr.length; i++) {
    if (arr[i] > mejorVal) {
      mejorVal = arr[i];
      mejorIdx = i;
    }
  }
  return mejorIdx;
}

function _softmax(arr, temp = 1.0) {
  const n = arr.length;
  const out = new Float32Array(n);
  let maxV = -Infinity;
  for (let i = 0; i < n; i++) {
    if (arr[i] > maxV) maxV = arr[i];
  }
  const invT = 1.0 / Math.max(0.05, temp);
  let sum = 0;
  for (let i = 0; i < n; i++) {
    const e = Math.exp(Math.max(-20, (arr[i] - maxV) * invT));
    out[i] = e;
    sum += e;
  }
  if (sum > 0) {
    for (let i = 0; i < n; i++) out[i] /= sum;
  }
  return out;
}

export class RedNeuronalWeb {
  constructor(meta, bufferInt16) {
    this.meta = meta;
    this.numEntradas = meta.num_entradas;
    this.capas = meta.capas.map((c) => _decodificarCapa(c, bufferInt16));
    this.capaSenal = meta.capa_senal ? _decodificarCapa(meta.capa_senal, bufferInt16) : null;
    this.tieneComunicacion = Boolean(this.capaSenal);
  }

  _propagarTronco(entrada) {
    let x = entrada;
    // Capas ocultas compartidas (todas menos la última capa_salida)
    for (let idx = 0; idx < this.capas.length - 1; idx++) {
      x = _aplicarCapaLineal(this.capas[idx], x, true);
    }
    return x;
  }

  predecirQ(entrada) {
    const h = this._propagarTronco(entrada);
    return _aplicarCapaLineal(this.capas[this.capas.length - 1], h, false);
  }

  elegirAccion(entrada) {
    return _argmax(this.predecirQ(entrada));
  }

  elegirDecisionCom(entrada) {
    const h = this._propagarTronco(entrada);
    const qMov = _aplicarCapaLineal(this.capas[this.capas.length - 1], h, false);
    const accion = _argmax(qMov);
    if (!this.capaSenal) return { accion, senal: 0 };
    const qSen = _aplicarCapaLineal(this.capaSenal, h, false);
    return { accion, senal: _argmax(qSen) };
  }

  elegirDecisionDetallada(entrada) {
    const h = this._propagarTronco(entrada);
    const qMov = _aplicarCapaLineal(this.capas[this.capas.length - 1], h, false);
    const accion = _argmax(qMov);
    // Temperatura adaptativa para visualizar confianza relativa incluso con Q pequeños o grandes
    let qMin = Infinity, qMax = -Infinity;
    for (let i = 0; i < qMov.length; i++) {
      if (qMov[i] < qMin) qMin = qMov[i];
      if (qMov[i] > qMax) qMax = qMov[i];
    }
    const span = Math.max(0.25, (qMax - qMin) * 0.45);
    const probsMov = _softmax(qMov, span);

    let senal = 0;
    let qSen = null;
    let probsSen = null;
    if (this.capaSenal) {
      qSen = _aplicarCapaLineal(this.capaSenal, h, false);
      senal = _argmax(qSen);
      let sMin = Infinity, sMax = -Infinity;
      for (let i = 0; i < qSen.length; i++) {
        if (qSen[i] < sMin) sMin = qSen[i];
        if (qSen[i] > sMax) sMax = qSen[i];
      }
      probsSen = _softmax(qSen, Math.max(0.15, (sMax - sMin) * 0.45));
    }
    return { accion, senal, qMov, probsMov, qSen, probsSen };
  }
}

export class CargadorCerebros {
  constructor(rutaBase = "cerebros") {
    this.rutaBase = rutaBase;
    this.catalogo = null;
    this.cacheRedes = new Map();
  }

  async cargarCatalogo() {
    const resp = await fetch(`${this.rutaBase}/catalogo.json`, { cache: "no-cache" });
    if (!resp.ok) throw new Error(`No se pudo cargar catalogo.json (${resp.status})`);
    this.catalogo = await resp.json();
    return this.catalogo;
  }

  async obtenerRed(idCerebro) {
    if (!idCerebro || idCerebro === "random" || idCerebro === "humano") return null;
    if (this.cacheRedes.has(idCerebro)) return this.cacheRedes.get(idCerebro);

    const todos = [...(this.catalogo?.heroes || []), ...(this.catalogo?.bestias || [])];
    const meta = todos.find((m) => m.id === idCerebro);
    if (!meta) return null;

    const resp = await fetch(`${this.rutaBase}/${meta.archivo}`);
    if (!resp.ok) throw new Error(`No se pudo cargar ${meta.archivo}`);
    const ab = await resp.arrayBuffer();
    const int16 = new Int16Array(ab);
    const red = new RedNeuronalWeb(meta, int16);
    this.cacheRedes.set(idCerebro, red);
    return red;
  }
}

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function sign(v) {
  return v > 0 ? 1 : v < 0 ? -1 : 0;
}

function vectorMasCercano(mapa, y, x, valor) {
  const maxDist = FILAS + COLS;
  let bestDist = Infinity;
  let bx = 0;
  let by = 0;
  for (let r = 0; r < FILAS; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === valor) {
        const d = Math.abs(r - y) + Math.abs(c - x);
        if (d < bestDist) {
          bestDist = d;
          bx = c;
          by = r;
        }
      }
    }
  }
  if (!Number.isFinite(bestDist)) return [0, 0, 0, 0, 0, 1];
  const dx = bx - x;
  const dy = by - y;
  return [1, dx / COLS, dy / FILAS, sign(dx), sign(dy), bestDist / maxDist];
}

function escribirMemoria400(out, offset, estado, y, x) {
  const visitas = estado.memoriaVisitas;
  const ultimoPaso = estado.memoriaUltimoPaso;
  const pasos = estado.pasosActuales;
  const maxPasos = estado.maxPasos;

  let k = offset;
  // 1. Parche local 5x5 de visitas (25)
  for (let dy = -2; dy <= 2; dy++) {
    const ny = y + dy;
    for (let dx = -2; dx <= 2; dx++) {
      const nx = x + dx;
      if (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) {
        out[k++] = 0;
      } else {
        out[k++] = clamp(visitas[ny * COLS + nx] / 10.0, 0, 1);
      }
    }
  }

  // 2. Parche local 5x5 de recencia (25)
  for (let dy = -2; dy <= 2; dy++) {
    const ny = y + dy;
    for (let dx = -2; dx <= 2; dx++) {
      const nx = x + dx;
      if (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) {
        out[k++] = 0;
      } else {
        const u = ultimoPaso[ny * COLS + nx];
        out[k++] = u >= 0 ? clamp(1.0 - (pasos - u) / maxPasos, 0, 1) : 0;
      }
    }
  }

  // 3. Visitas inmediatas en las 4 direcciones cardinales (4)
  const visEn = (nx, ny) => {
    if (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) return 1.0;
    return Math.min(visitas[ny * COLS + nx], 10) / 10.0;
  };
  out[k++] = visEn(x, y - 1);
  out[k++] = visEn(x, y + 1);
  out[k++] = visEn(x - 1, y);
  out[k++] = visEn(x + 1, y);

  // 4. Densidad de casillas visitadas en los 4 cuadrantes (4)
  let norteSum = 0, norteCnt = 0;
  let surSum = 0, surCnt = 0;
  let oesteSum = 0, oesteCnt = 0;
  let esteSum = 0, esteCnt = 0;
  for (let r = 0; r < FILAS; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      const v = visitas[rowOff + c] > 0 ? 1 : 0;
      if (r < y) { norteSum += v; norteCnt++; }
      else if (r > y) { surSum += v; surCnt++; }
      if (c < x) { oesteSum += v; oesteCnt++; }
      else if (c > x) { esteSum += v; esteCnt++; }
    }
  }
  out[k++] = norteCnt > 0 ? norteSum / norteCnt : 1.0;
  out[k++] = surCnt > 0 ? surSum / surCnt : 1.0;
  out[k++] = oesteCnt > 0 ? oesteSum / oesteCnt : 1.0;
  out[k++] = esteCnt > 0 ? esteSum / esteCnt : 1.0;

  // 5. Últimas 2 acciones en one-hot (10)
  const [a1, a2] = estado.ultimasAcciones;
  for (let a = 0; a < 5; a++) out[k++] = a === a1 ? 1.0 : 0.0;
  for (let a = 0; a < 5; a++) out[k++] = a === a2 ? 1.0 : 0.0;

  // 6. Ratio de casillas únicas y progreso pasos/400 (2)
  out[k++] = clamp(estado.casillasUnicas / (pasos + 1), 0, 1);
  out[k++] = clamp(pasos / maxPasos, 0, 1);
}

export function extraerCaracteristicasHeroe(estado) {
  const out = new Float32Array(242);
  const mapa = estado.mapa;
  let y = -1, x = -1;
  for (let r = 0; r < FILAS && y === -1; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === 8) { y = r; x = c; break; }
    }
  }
  if (y === -1) return out;

  const maxDist = FILAS + COLS;
  const bloq = (nx, ny) => {
    if (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) return 1.0;
    return mapa[ny * COLS + nx] === 2 ? 1.0 : 0.0;
  };

  let k = 0;
  out[k++] = x / (COLS - 1);
  out[k++] = y / (FILAS - 1);
  out[k++] = bloq(x, y - 1);
  out[k++] = bloq(x, y + 1);
  out[k++] = bloq(x - 1, y);
  out[k++] = bloq(x + 1, y);

  for (const v of vectorMasCercano(mapa, y, x, 5)) out[k++] = v;
  for (const v of vectorMasCercano(mapa, y, x, 3)) out[k++] = v;

  const criat = vectorMasCercano(mapa, y, x, 4);
  for (const v of criat) out[k++] = v;
  out[k++] = criat[0] > 0 && criat[5] * maxDist <= 2.0001 ? 1.0 : 0.0;

  let enSombra = 0.0;
  for (let dy = -1; dy <= 1 && !enSombra; dy++) {
    const ny = y + dy;
    if (ny < 0 || ny >= FILAS) continue;
    for (let dx = -1; dx <= 1; dx++) {
      const nx = x + dx;
      if (nx >= 0 && nx < COLS && mapa[ny * COLS + nx] === 2) { enSombra = 1.0; break; }
    }
  }
  out[k++] = enSombra;
  for (const v of vectorMasCercano(mapa, y, x, 1)) out[k++] = v;

  const riv = vectorMasCercano(mapa, y, x, 7);
  out[k++] = riv[0];
  out[k++] = riv[1];
  out[k++] = riv[2];

  out[k++] = Math.min(estado.hp, 10) / 10.0;
  out[k++] = Math.min(estado.frutas, 10) / 10.0;

  let enNiebla = 0.0;
  for (let i = 0; i < mapa.length; i++) {
    if (mapa[i] === -1) { enNiebla = 1.0; break; }
  }
  out[k++] = enNiebla;

  if (enNiebla > 0) {
    const exp = estado.exploradasFase3;
    let bestDist = Infinity;
    let bx = 0, by = 0;
    for (let r = 0; r < FILAS; r++) {
      for (let c = 0; c < COLS; c++) {
        if (!exp.has(r * COLS + c)) {
          const d = Math.abs(r - y) + Math.abs(c - x);
          if (d < bestDist) { bestDist = d; bx = c; by = r; }
        }
      }
    }
    const pctExp = exp.size / (FILAS * COLS);
    if (Number.isFinite(bestDist)) {
      const ndx = bx - x, ndy = by - y;
      out[k++] = 1.0;
      out[k++] = ndx / COLS;
      out[k++] = ndy / FILAS;
      out[k++] = sign(ndx);
      out[k++] = sign(ndy);
      out[k++] = bestDist / maxDist;
      out[k++] = pctExp;
    } else {
      out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 1; out[k++] = 1;
    }
  } else {
    k += 7;
  }

  out[k++] = clamp(estado.puntuacionActual / 1500.0, -1, 1);
  out[k++] = estado.metaRanking > 0 ? clamp((estado.puntuacionActual - estado.metaRanking) / 1500.0, -1, 1) : 0.0;

  // Parche local 5x5 en 5 canales binarios (125)
  const canales = [2, 1, 3, 4, 5];
  for (let ch = 0; ch < 5; ch++) {
    const target = canales[ch];
    for (let dy = -2; dy <= 2; dy++) {
      const ny = y + dy;
      for (let dx = -2; dx <= 2; dx++) {
        const nx = x + dx;
        const val = (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) ? 2 : mapa[ny * COLS + nx];
        out[k++] = val === target ? 1.0 : 0.0;
      }
    }
  }

  escribirMemoria400(out, k, estado, y, x);
  return out;
}

export function extraerCaracteristicasBestia(estado) {
  const out = new Float32Array(230);
  const mapa = estado.mapa;
  let y = -1, x = -1;
  for (let r = 0; r < FILAS && y === -1; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === 8) { y = r; x = c; break; }
    }
  }
  if (y === -1) return out;

  const maxDist = FILAS + COLS;
  const bloq = (nx, ny) => {
    if (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) return 1.0;
    return mapa[ny * COLS + nx] === 2 ? 1.0 : 0.0;
  };

  let k = 0;
  out[k++] = x / (COLS - 1);
  out[k++] = y / (FILAS - 1);
  out[k++] = bloq(x, y - 1);
  out[k++] = bloq(x, y + 1);
  out[k++] = bloq(x - 1, y);
  out[k++] = bloq(x + 1, y);

  const heroes = [...estado.heroes].sort(
    (a, b) => (Math.abs(a.x - x) + Math.abs(a.y - y)) - (Math.abs(b.x - x) + Math.abs(b.y - y))
  );

  if (heroes.length >= 1) {
    const h1 = heroes[0];
    const dx1 = h1.x - x, dy1 = h1.y - y;
    out[k++] = 1.0;
    out[k++] = dx1 / COLS;
    out[k++] = dy1 / FILAS;
    out[k++] = sign(dx1);
    out[k++] = sign(dy1);
    out[k++] = (Math.abs(dx1) + Math.abs(dy1)) / maxDist;
    out[k++] = Math.min(h1.hp, 2) / 2.0;
    out[k++] = h1.enSombra ? 1.0 : 0.0;
  } else {
    out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 1; out[k++] = 0; out[k++] = 0;
  }

  if (heroes.length >= 2) {
    const h2 = heroes[1];
    const dx2 = h2.x - x, dy2 = h2.y - y;
    out[k++] = 1.0;
    out[k++] = dx2 / COLS;
    out[k++] = dy2 / FILAS;
    out[k++] = sign(dx2);
    out[k++] = sign(dy2);
    out[k++] = (Math.abs(dx2) + Math.abs(dy2)) / maxDist;
    out[k++] = h2.enSombra ? 1.0 : 0.0;
  } else {
    out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 0; out[k++] = 1; out[k++] = 0;
  }

  for (const v of vectorMasCercano(mapa, y, x, 7)) out[k++] = v;
  const sal = vectorMasCercano(mapa, y, x, 5);
  for (let i = 0; i < 5; i++) out[k++] = sal[i];

  out[k++] = estado.faseJuego / 3.0;
  out[k++] = heroes.length / Math.max(1, estado.numHeroesTotal);
  out[k++] = clamp(estado.puntuacionActual / 1500.0, -1, 1);

  // Parche local 5x5 en 5 canales binarios (125)
  const canales = [2, 1, 9, 7, 5];
  for (let ch = 0; ch < 5; ch++) {
    const target = canales[ch];
    for (let dy = -2; dy <= 2; dy++) {
      const ny = y + dy;
      for (let dx = -2; dx <= 2; dx++) {
        const nx = x + dx;
        const val = (nx < 0 || nx >= COLS || ny < 0 || ny >= FILAS) ? 2 : mapa[ny * COLS + nx];
        out[k++] = val === target ? 1.0 : 0.0;
      }
    }
  }

  escribirMemoria400(out, k, estado, y, x);
  return out;
}

function escribirComunicacion(out, offset, estado) {
  const com = estado.comunicacion || {};
  const mapa = estado.mapa;
  const maxDist = FILAS + COLS;

  // Inicializar bloque de 13 floats (dist por defecto = 1.0 en silencio)
  for (let i = 0; i < NUM_CARACTERISTICAS_COM; i++) out[offset + i] = 0.0;
  out[offset + 9] = 1.0;

  let y = -1, x = -1;
  for (let r = 0; r < FILAS && y === -1; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === 8) { y = r; x = c; break; }
    }
  }

  if (y !== -1 && com.pingActivo) {
    const sim = com.simbolo | 0;
    if (sim >= 1 && sim <= 3) {
      out[offset + 0] = 1.0;
      out[offset + sim] = 1.0;
      out[offset + 4] = clamp(com.recencia || 0.0, 0.0, 1.0);
      const dx = (com.x | 0) - x;
      const dy = (com.y | 0) - y;
      const dist = Math.abs(dx) + Math.abs(dy);
      out[offset + 5] = dx / COLS;
      out[offset + 6] = dy / FILAS;
      out[offset + 7] = sign(dx);
      out[offset + 8] = sign(dy);
      out[offset + 9] = dist / maxDist;
    }
  }

  const miSen = com.miUltimaSenal | 0;
  if (miSen >= 1 && miSen <= 3) {
    out[offset + 9 + miSen] = 1.0;
  }
}

export function extraerCaracteristicasHeroeCom(estado) {
  const base = extraerCaracteristicasHeroe(estado);
  const out = new Float32Array(base.length + NUM_CARACTERISTICAS_COM);
  out.set(base, 0);
  escribirComunicacion(out, base.length, estado);
  return out;
}

export function extraerCaracteristicasBestiaCom(estado) {
  const base = extraerCaracteristicasBestia(estado);
  const out = new Float32Array(base.length + NUM_CARACTERISTICAS_COM);
  out.set(base, 0);
  escribirComunicacion(out, base.length, estado);
  return out;
}

function escribirMisionHeroe(out, offset, estado) {
  for (let i = 0; i < NUM_CARACTERISTICAS_MISION_HEROE; i++) out[offset + i] = 0.0;
  out[offset + 10] = 1.0;
  out[offset + 17] = 1.0;

  const mis = estado.mision || {};
  if (!mis.activa) {
    out[offset + 0] = 1.0;
    out[offset + 1] = 1.0;
    return;
  }

  const mapa = estado.mapa;
  const maxDist = FILAS + COLS;
  let y = -1, x = -1;
  for (let r = 0; r < FILAS && y === -1; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === 8) { y = r; x = c; break; }
    }
  }
  if (y === -1) return;

  out[offset + 0] = mis.salidaAbierta ? 1.0 : 0.0;
  out[offset + 1] = clamp(mis.progresoTareas ?? 1.0, 0.0, 1.0);
  out[offset + 2] = mis.faltaFrutas ? 1.0 : 0.0;
  out[offset + 3] = mis.faltaSwitch ? 1.0 : 0.0;
  out[offset + 4] = mis.faltaGemas ? 1.0 : 0.0;

  if (mis.objetivoTarea) {
    const dx = mis.objetivoTarea.x - x;
    const dy = mis.objetivoTarea.y - y;
    out[offset + 5] = 1.0;
    out[offset + 6] = dx / COLS;
    out[offset + 7] = dy / FILAS;
    out[offset + 8] = sign(dx);
    out[offset + 9] = sign(dy);
    out[offset + 10] = (Math.abs(dx) + Math.abs(dy)) / maxDist;
  }

  out[offset + 11] = mis.yoParalizado ? 1.0 : 0.0;

  if (mis.compaParalizado) {
    const dxp = mis.compaParalizado.x - x;
    const dyp = mis.compaParalizado.y - y;
    out[offset + 12] = 1.0;
    out[offset + 13] = dxp / COLS;
    out[offset + 14] = dyp / FILAS;
    out[offset + 15] = sign(dxp);
    out[offset + 16] = sign(dyp);
    out[offset + 17] = (Math.abs(dxp) + Math.abs(dyp)) / maxDist;
  }
}

function escribirMisionBestia(out, offset, estado) {
  for (let i = 0; i < NUM_CARACTERISTICAS_MISION_BESTIA; i++) out[offset + i] = 0.0;
  out[offset + 9] = 1.0;

  const mis = estado.mision || {};
  if (!mis.activa) {
    out[offset + 5] = 1.0;
    return;
  }

  const mapa = estado.mapa;
  const maxDist = FILAS + COLS;
  let y = -1, x = -1;
  for (let r = 0; r < FILAS && y === -1; r++) {
    const rowOff = r * COLS;
    for (let c = 0; c < COLS; c++) {
      if (mapa[rowOff + c] === 8) { y = r; x = c; break; }
    }
  }
  if (y === -1) return;

  const cd = mis.fuegoCooldown | 0;
  const cdMax = Math.max(1, mis.fuegoCooldownMax || 6);
  out[offset + 0] = cd <= 0 ? 1.0 : 0.0;
  out[offset + 1] = clamp(cd / cdMax, 0.0, 1.0);
  out[offset + 2] = mis.heroeEnLinea ? 1.0 : 0.0;
  out[offset + 3] = mis.heroeEnLineaSombra ? 1.0 : 0.0;
  out[offset + 4] = mis.heroeEnLineaSalida ? 1.0 : 0.0;
  out[offset + 5] = mis.salidaAbierta ? 1.0 : 0.0;

  const pars = mis.paralizados || [];
  if (pars.length > 0) {
    let p0 = pars[0];
    let bestD = Math.abs(p0.x - x) + Math.abs(p0.y - y);
    for (let i = 1; i < pars.length; i++) {
      const d = Math.abs(pars[i].x - x) + Math.abs(pars[i].y - y);
      if (d < bestD) { bestD = d; p0 = pars[i]; }
    }
    const dx = p0.x - x;
    const dy = p0.y - y;
    out[offset + 6] = 1.0;
    out[offset + 7] = dx / COLS;
    out[offset + 8] = dy / FILAS;
    out[offset + 9] = bestD / maxDist;
  }
}

export function extraerCaracteristicasHeroeV3(estado) {
  const com = extraerCaracteristicasHeroeCom(estado);
  const out = new Float32Array(com.length + NUM_CARACTERISTICAS_MISION_HEROE);
  out.set(com, 0);
  escribirMisionHeroe(out, com.length, estado);
  return out;
}

export function extraerCaracteristicasBestiaV3(estado) {
  const com = extraerCaracteristicasBestiaCom(estado);
  const out = new Float32Array(com.length + NUM_CARACTERISTICAS_MISION_BESTIA);
  out.set(com, 0);
  escribirMisionBestia(out, com.length, estado);
  return out;
}

export class BosqueSim {
  constructor(numJugadores = 2, { comunicacion = false, modoCooperativo = false, modoMision = false } = {}) {
    this.columnas = COLS;
    this.filas = FILAS;
    this.numJugadores = numJugadores;
    this.comunicacion = Boolean(comunicacion);
    this.modoCooperativo = Boolean(modoCooperativo);
    this.modoMision = Boolean(modoMision);
    this.ttlSenal = 4;
    this.costoSenal = 0.05;
    this.cooldownFuegoMax = 6;
    this.alcanceFuego = 3;
    this.empujeFuego = 2;
    this.frutasMetaFase = 5;
    this.gemasMetaFase = 2;
    this.maxPasos = MAX_PASOS;
    this.radioNiebla = RADIO_NIEBLA;
    this.recompensaNiebla = 0.5;
    this.recompensaAcercamiento = 1.5;
    this.hpMaxHeroe = 2;
    this.metaRanking = 0;
    this.reset(0);
  }

  configurarModo({ comunicacion = false, modoCooperativo = false, modoMision = false } = {}) {
    this.comunicacion = Boolean(comunicacion);
    this.modoCooperativo = Boolean(modoCooperativo);
    this.modoMision = Boolean(modoMision);
  }

  _inicializarComunicacion() {
    this.senalesHeroes = this.jugadores.map((j) => ({
      simbolo: 0,
      x: j.x,
      y: j.y,
      paso: -999,
      ultimoTurno: 0,
    }));
    this.senalesBestias = this.criaturas.map((c) => ({
      simbolo: 0,
      x: c.x,
      y: c.y,
      paso: -999,
      ultimoTurno: 0,
    }));
    this.eventosVozHeroes = [];
  }

  _registrarSenal(esBestia, idx, x, y, senal, recLista) {
    const s = senal >= 1 && senal <= 3 ? (senal | 0) : 0;
    const canal = esBestia ? this.senalesBestias : this.senalesHeroes;
    if (idx >= canal.length) return;
    canal[idx].ultimoTurno = s;
    if (s > 0) {
      canal[idx].simbolo = s;
      canal[idx].x = x;
      canal[idx].y = y;
      canal[idx].paso = this.pasosActuales;
      // Solo los héroes emiten voz de hormiga (los dragones permanecen en silencio)
      if (this.comunicacion && !esBestia) {
        this.eventosVozHeroes.push({ idx, sim: s });
      }
      if (this.comunicacion && this.costoSenal > 0) {
        recLista[idx] -= this.costoSenal;
      }
    }
  }

  _obtenerInfoCom(esBestia, idx) {
    const canal = esBestia ? this.senalesBestias : this.senalesHeroes;
    const miUltimaSenal = idx < canal.length ? canal[idx].ultimoTurno : 0;
    let mejor = null;
    for (let k = 0; k < canal.length; k++) {
      if (k === idx) continue;
      const e = canal[k];
      const edad = this.pasosActuales - e.paso;
      if (e.simbolo > 0 && edad >= 0 && edad < this.ttlSenal) {
        if (!mejor || e.paso > mejor.paso) mejor = e;
      }
    }
    if (!mejor) {
      return { pingActivo: false, simbolo: 0, x: 0, y: 0, recencia: 0.0, miUltimaSenal };
    }
    const edad = this.pasosActuales - mejor.paso;
    return {
      pingActivo: true,
      simbolo: mejor.simbolo,
      x: mejor.x,
      y: mejor.y,
      recencia: Math.max(0.0, 1.0 - edad / this.ttlSenal),
      miUltimaSenal,
    };
  }

  _key(x, y) {
    return y * this.columnas + x;
  }

  _generarCoordenadaVacia() {
    const ocupadas = new Set();
    for (const a of this.arboles) ocupadas.add(this._key(a.x, a.y));
    for (const f of this.frutas) ocupadas.add(this._key(f.x, f.y));
    for (const c of this.criaturas) ocupadas.add(this._key(c.x, c.y));
    for (const g of (this.gemas || [])) ocupadas.add(this._key(g.x, g.y));
    if (this.entrada) ocupadas.add(this._key(this.entrada.x, this.entrada.y));
    if (this.salida) ocupadas.add(this._key(this.salida.x, this.salida.y));
    if (this.switchPos) ocupadas.add(this._key(this.switchPos.x, this.switchPos.y));
    for (const j of this.jugadores) ocupadas.add(this._key(j.x, j.y));
    if (ocupadas.size >= this.columnas * this.filas) return null;

    while (true) {
      const x = Math.floor(Math.random() * this.columnas);
      const y = Math.floor(Math.random() * this.filas);
      if (!ocupadas.has(this._key(x, y))) return { x, y };
    }
  }

  _generarCoordLejana(ref, distMin = 6) {
    for (let intento = 0; intento < 120; intento++) {
      const cand = this._generarCoordenadaVacia();
      if (!cand) return null;
      if (!ref) return cand;
      if (Math.abs(cand.x - ref.x) + Math.abs(cand.y - ref.y) >= distMin) return cand;
    }
    return this._generarCoordenadaVacia();
  }

  _configurarTareasFase(numTareas) {
    this.tareasActivas = [];
    this.switchPos = null;
    this.switchActivado = false;
    this.gemas = [];
    this.gemasRecogidasFase = 0;
    this.frutasFase = 0;

    if (!this.modoMision || numTareas <= 0) {
      this.salidaAbierta = true;
      return;
    }

    this.salidaAbierta = false;
    const pool = [...TIPOS_TAREA_V3];
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    const elegidas = pool.slice(0, Math.min(numTareas, pool.length));
    for (const tipo of elegidas) {
      if (tipo === "frutas") {
        this.tareasActivas.push({ tipo: "frutas", meta: this.frutasMetaFase, progreso: 0, completada: false });
        while (this.frutas.length < Math.max(this.frutasMetaFase + 2, this.numJugadores * 5)) {
          this._generarFrutaNueva();
        }
      } else if (tipo === "switch") {
        this.switchPos = this._generarCoordLejana(this.entrada, 5);
        this.switchActivado = false;
        this.tareasActivas.push({ tipo: "switch", meta: 1, progreso: 0, completada: false });
      } else if (tipo === "gemas") {
        this.gemas = [];
        for (let g = 0; g < this.gemasMetaFase; g++) {
          const p = this._generarCoordLejana(this.entrada, 5);
          if (p) this.gemas.push(p);
        }
        this.tareasActivas.push({ tipo: "gemas", meta: this.gemas.length, progreso: 0, completada: false });
      }
    }
  }

  _verificarDesbloqueoSalida(recH) {
    if (!this.modoMision || this.salidaAbierta) return false;
    if (this.tareasActivas.length > 0 && this.tareasActivas.every((t) => t.completada)) {
      this.salidaAbierta = true;
      this.eventosUltimoPaso.push("puerta_abierta");
      for (let k = 0; k < this.jugadores.length; k++) {
        if (this.jugadores[k].hp > 0) recH[k] += 60;
      }
      return true;
    }
    return false;
  }

  _objetivoTareaMasCercano(x, y, soloVisibles = false) {
    if (!this.modoMision || this.salidaAbierta) return null;
    const cands = [];
    for (const t of this.tareasActivas) {
      if (t.completada) continue;
      if (t.tipo === "switch" && this.switchPos) cands.push(this.switchPos);
      else if (t.tipo === "gemas") cands.push(...this.gemas);
      else if (t.tipo === "frutas") cands.push(...this.frutas);
    }
    const filtrados =
      soloVisibles && this.faseJuego === 3
        ? cands.filter((c) => Math.abs(c.x - x) <= this.radioNiebla && Math.abs(c.y - y) <= this.radioNiebla)
        : cands;
    if (filtrados.length === 0) return null;
    let mejor = filtrados[0];
    let bestD = Math.abs(mejor.x - x) + Math.abs(mejor.y - y);
    for (let i = 1; i < filtrados.length; i++) {
      const d = Math.abs(filtrados[i].x - x) + Math.abs(filtrados[i].y - y);
      if (d < bestD) { bestD = d; mejor = filtrados[i]; }
    }
    return mejor;
  }

  _buscarHeroeEnLineaFuego(bx, by) {
    let mejor = null;
    let mejorDist = 999;
    for (let dirId = 0; dirId < 4; dirId++) {
      const [dx, dy] = DELTAS_CARD[dirId];
      for (let paso = 1; paso <= this.alcanceFuego; paso++) {
        const tx = bx + dx * paso;
        const ty = by + dy * paso;
        if (!this._esMovimientoValido(tx, ty)) break;
        for (let hIdx = 0; hIdx < this.jugadores.length; hIdx++) {
          const j = this.jugadores[hIdx];
          if (j.hp > 0 && j.x === tx && j.y === ty && paso < mejorDist) {
            mejorDist = paso;
            const enSombra = this.enZonaSegura(tx, ty);
            const distSal = Math.abs(tx - this.salida.x) + Math.abs(ty - this.salida.y);
            mejor = { dirId, hIdx, enSombra, cercaSalida: this.salidaAbierta && distSal <= 3 };
          }
        }
      }
    }
    return mejor;
  }

  _ejecutarAlientoFuego(b, bx, by, recH, recB) {
    if (this.cooldownFuegoBestias[b] > 0) {
      recB[b] -= 2;
      return;
    }
    this.cooldownFuegoBestias[b] = this.cooldownFuegoMax;
    const obj = this._buscarHeroeEnLineaFuego(bx, by);
    const dirFuego = obj ? obj.dirId : this.dirBestias[b];
    this.dirBestias[b] = dirFuego;
    const [dx, dy] = DELTAS_CARD[dirFuego] || [1, 0];

    const celdas = [];
    for (let paso = 1; paso <= this.alcanceFuego; paso++) {
      const tx = bx + dx * paso;
      const ty = by + dy * paso;
      if (!this._esMovimientoValido(tx, ty)) break;
      celdas.push({ x: tx, y: ty });
    }
    this.llamasActivas.push({ bestia: b, dir: dirFuego, celdas, ttl: 2 });
    this.eventosUltimoPaso.push("fuego_dragon");

    let impacto = false;
    for (let hIdx = 0; hIdx < this.jugadores.length; hIdx++) {
      const j = this.jugadores[hIdx];
      if (j.hp <= 0) continue;
      if (celdas.some((c) => c.x === j.x && c.y === j.y)) {
        impacto = true;
        const enSombraAntes = this.enZonaSegura(j.x, j.y);
        const distSalAntes = Math.abs(j.x - this.salida.x) + Math.abs(j.y - this.salida.y);

        let nx = j.x, ny = j.y;
        for (let p = 0; p < this.empujeFuego; p++) {
          if (this._esMovimientoValido(nx + dx, ny + dy)) {
            nx += dx;
            ny += dy;
          } else {
            break;
          }
        }
        j.x = nx;
        j.y = ny;
        const enSombraDesp = this.enZonaSegura(nx, ny);
        const distSalDesp = Math.abs(nx - this.salida.x) + Math.abs(ny - this.salida.y);

        recH[hIdx] -= 8;
        let premio = 45;
        if (enSombraAntes && !enSombraDesp) premio += 90;
        if (this.salidaAbierta && distSalAntes <= 3 && distSalDesp > distSalAntes) premio += 60;
        recB[b] += premio;
        if (this.comunicacion || this.modoCooperativo) {
          for (let otroB = 0; otroB < this.criaturas.length; otroB++) {
            if (otroB !== b) recB[otroB] += 20;
          }
        }
        this.eventosUltimoPaso.push("fuego_impacto");
      }
    }
    if (!impacto) recB[b] -= 3;
  }

  _generarFrutaNueva() {
    const p = this._generarCoordenadaVacia();
    if (p) this.frutas.push(p);
  }

  _esMovimientoValido(x, y) {
    if (x < 0 || x >= this.columnas || y < 0 || y >= this.filas) return false;
    return !this.arboles.some((a) => a.x === x && a.y === y);
  }

  _moverEntidad(x, y, accion) {
    let nx = x, ny = y;
    if (accion === 0) ny -= 1;
    else if (accion === 1) ny += 1;
    else if (accion === 2) nx -= 1;
    else if (accion === 3) nx += 1;
    if (this._esMovimientoValido(nx, ny)) return { x: nx, y: ny };
    return { x, y };
  }

  enZonaSegura(x, y) {
    return this.arboles.some((a) => Math.abs(a.x - x) <= 1 && Math.abs(a.y - y) <= 1);
  }

  _celdasEnVision(x, y) {
    const s = new Set();
    for (let dy = -this.radioNiebla; dy <= this.radioNiebla; dy++) {
      const ny = y + dy;
      if (ny < 0 || ny >= this.filas) continue;
      for (let dx = -this.radioNiebla; dx <= this.radioNiebla; dx++) {
        const nx = x + dx;
        if (nx >= 0 && nx < this.columnas) s.add(ny * this.columnas + nx);
      }
    }
    return s;
  }

  _inicializarExploracionFase3() {
    this.exploradasFase3 = this.jugadores.map((j) =>
      j.hp > 0 ? this._celdasEnVision(j.x, j.y) : new Set()
    );
  }

  _inicializarMemoria() {
    const total = this.filas * this.columnas;
    this.histHeroes = this.jugadores.map(() => []);
    this.visHeroes = this.jugadores.map((j) => {
      const a = new Int16Array(total);
      a[j.y * this.columnas + j.x] = 1;
      return a;
    });
    this.ultHeroes = this.jugadores.map((j) => {
      const a = new Int16Array(total).fill(-1);
      a[j.y * this.columnas + j.x] = 0;
      return a;
    });

    this.histBestias = this.criaturas.map(() => []);
    this.visBestias = this.criaturas.map((c) => {
      const a = new Int16Array(total);
      a[c.y * this.columnas + c.x] = 1;
      return a;
    });
    this.ultBestias = this.criaturas.map((c) => {
      const a = new Int16Array(total).fill(-1);
      a[c.y * this.columnas + c.x] = 0;
      return a;
    });
  }

  _registrarMov(esBestia, idx, x, y, accion) {
    const hist = esBestia ? this.histBestias[idx] : this.histHeroes[idx];
    const vis = esBestia ? this.visBestias[idx] : this.visHeroes[idx];
    const ult = esBestia ? this.ultBestias[idx] : this.ultHeroes[idx];
    hist.push(accion);
    if (hist.length > this.maxPasos) hist.shift();
    const k = y * this.columnas + x;
    vis[k] += 1;
    ult[k] = this.pasosActuales;
  }

  reset(metaRanking = null) {
    if (metaRanking !== null) this.metaRanking = metaRanking;
    this.entrada = null;
    this.salida = null;
    this.arboles = [];
    this.frutas = [];
    this.criaturas = [];
    this.jugadores = [];
    this.switchPos = null;
    this.switchActivado = false;
    this.gemas = [];
    this.tareasActivas = [];
    this.llamasActivas = [];

    this.entrada = this._generarCoordenadaVacia();
    while (true) {
      const cand = this._generarCoordenadaVacia();
      const d = Math.abs(this.entrada.x - cand.x) + Math.abs(this.entrada.y - cand.y);
      if (d >= 6) { this.salida = cand; break; }
    }

    for (let i = 0; i < this.numJugadores * 2; i++) this.arboles.push(this._generarCoordenadaVacia());
    for (let i = 0; i < this.numJugadores * 5; i++) this.frutas.push(this._generarCoordenadaVacia());
    for (let i = 0; i < this.numJugadores; i++) this.criaturas.push(this._generarCoordenadaVacia());

    for (let i = 0; i < this.numJugadores; i++) {
      this.jugadores.push({
        id: i,
        x: this.entrada.x,
        y: this.entrada.y,
        hp: 2,
        paralizado: false,
        frutasComidas: 0,
        puntuacionActual: 0,
      });
    }

    this.puntuacionesBestias = this.criaturas.map(() => 0);
    this.cooldownFuegoBestias = this.criaturas.map(() => 0);
    this.dirBestias = this.criaturas.map((_, idx) => (idx % 2 === 0 ? 3 : 2));
    this.juegoTerminado = false;
    this.pasosActuales = 0;
    this.faseJuego = 1;
    this.ganadorId = null;
    this.ganadorBando = null;
    this.flashAlerta = 0;
    this.eventosUltimoPaso = [];
    this.exploradasFase3 = this.jugadores.map(() => new Set());
    this._configurarTareasFase(this.modoMision ? 1 : 0);
    this._inicializarMemoria();
    this._inicializarComunicacion();
  }

  step(acciones, accionesBestias, senales = null, senalesBestias = null) {
    this.eventosUltimoPaso = [];
    this.eventosVozHeroes = [];
    if (this.juegoTerminado) return true;
    this.pasosActuales += 1;

    if (this.llamasActivas && this.llamasActivas.length > 0) {
      this.llamasActivas = this.llamasActivas
        .map((ll) => ({ ...ll, ttl: ll.ttl - 1 }))
        .filter((ll) => ll.ttl > 0);
    }
    for (let b = 0; b < (this.cooldownFuegoBestias || []).length; b++) {
      if (this.cooldownFuegoBestias[b] > 0) this.cooldownFuegoBestias[b] -= 1;
    }

    const recH = this.jugadores.map(() => 0);
    const recB = this.criaturas.map(() => 0);
    const posHeroesAnt = this.jugadores.map((j) => ({ x: j.x, y: j.y }));
    let faseCambiada = false;

    // 1. Mover héroes
    for (let i = 0; i < this.jugadores.length; i++) {
      const j = this.jugadores[i];
      if (j.hp <= 0) {
        if (this.modoMision && j.paralizado && this.comunicacion) {
          const senI = senales && i < senales.length ? senales[i] : 0;
          this._registrarSenal(false, i, j.x, j.y, senI, recH);
        }
        continue;
      }

      const xAnt = j.x, yAnt = j.y;
      let objAntes = this.salida;
      let objVisAntes =
        this.faseJuego < 3 ||
        (Math.abs(xAnt - this.salida.x) <= this.radioNiebla &&
          Math.abs(yAnt - this.salida.y) <= this.radioNiebla);
      if (this.modoMision && !this.salidaAbierta) {
        objAntes = this._objetivoTareaMasCercano(xAnt, yAnt, true);
        objVisAntes = Boolean(objAntes);
      }
      const distAnt = objAntes ? Math.abs(xAnt - objAntes.x) + Math.abs(yAnt - objAntes.y) : 0;

      const mov = this._moverEntidad(j.x, j.y, acciones[i]);
      j.x = mov.x;
      j.y = mov.y;
      this._registrarMov(false, i, j.x, j.y, acciones[i]);
      if (this.comunicacion) {
        const senI = senales && i < senales.length ? senales[i] : 0;
        this._registrarSenal(false, i, j.x, j.y, senI, recH);
      }

      if (xAnt === j.x && yAnt === j.y && acciones[i] !== 4) recH[i] -= 5;
      else recH[i] -= 1;

      if (objVisAntes && objAntes) {
        const distNueva = Math.abs(j.x - objAntes.x) + Math.abs(j.y - objAntes.y);
        recH[i] += (distAnt - distNueva) * this.recompensaAcercamiento;
      }

      // Rescate cooperativo en Motor v3
      if (this.modoMision) {
        for (let k = 0; k < this.jugadores.length; k++) {
          const otro = this.jugadores[k];
          if (k !== i && otro.paralizado && otro.hp <= 0 && otro.x === j.x && otro.y === j.y) {
            otro.hp = 1;
            otro.paralizado = false;
            recH[i] += 90;
            recH[k] += 60;
            for (let b = 0; b < recB.length; b++) recB[b] -= 30;
            this.eventosUltimoPaso.push("rescate");
            if (this.faseJuego === 3) {
              for (const c of this._celdasEnVision(otro.x, otro.y)) this.exploradasFase3[k].add(c);
            }
          }
        }
      }

      const fIdx = this.frutas.findIndex((f) => f.x === j.x && f.y === j.y);
      if (fIdx !== -1) {
        j.hp = Math.min(this.hpMaxHeroe, j.hp + 1);
        j.frutasComidas += 1;
        this.frutas.splice(fIdx, 1);
        recH[i] += 20;
        this.eventosUltimoPaso.push("fruta");
        if (this.modoMision) {
          for (const t of this.tareasActivas) {
            if (t.tipo === "frutas" && !t.completada) {
              this.frutasFase += 1;
              t.progreso = Math.min(t.meta, this.frutasFase);
              recH[i] += 15;
              if (this.modoCooperativo) {
                for (let k = 0; k < this.jugadores.length; k++) {
                  if (k !== i && this.jugadores[k].hp > 0) recH[k] += 10;
                }
              }
              if (t.progreso >= t.meta) {
                t.completada = true;
                recH[i] += 40;
                this.eventosUltimoPaso.push("tarea_completada");
              } else if (this.frutas.length < t.meta - t.progreso) {
                this._generarFrutaNueva();
              }
            }
          }
          this._verificarDesbloqueoSalida(recH);
        }
      }

      // Switch Rúnico y Gemas en Motor v3
      if (this.modoMision && !this.salidaAbierta) {
        if (this.switchPos && !this.switchActivado && j.x === this.switchPos.x && j.y === this.switchPos.y) {
          this.switchActivado = true;
          for (const t of this.tareasActivas) {
            if (t.tipo === "switch" && !t.completada) { t.progreso = 1; t.completada = true; }
          }
          recH[i] += 70;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 45;
            }
          }
          this.eventosUltimoPaso.push("switch_activado");
          this._verificarDesbloqueoSalida(recH);
        }

        const gIdx = this.gemas.findIndex((g) => g.x === j.x && g.y === j.y);
        if (gIdx !== -1) {
          this.gemas.splice(gIdx, 1);
          this.gemasRecogidasFase += 1;
          recH[i] += 45;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 25;
            }
          }
          this.eventosUltimoPaso.push("gema");
          for (const t of this.tareasActivas) {
            if (t.tipo === "gemas" && !t.completada) {
              t.progreso = Math.min(t.meta, this.gemasRecogidasFase);
              if (t.progreso >= t.meta) {
                t.completada = true;
                recH[i] += 45;
                this.eventosUltimoPaso.push("tarea_completada");
              }
            }
          }
          this._verificarDesbloqueoSalida(recH);
        }
      }

      if (this.faseJuego === 3) {
        const vis = this._celdasEnVision(j.x, j.y);
        let nuevas = 0;
        for (const c of vis) {
          if (!this.exploradasFase3[i].has(c)) {
            this.exploradasFase3[i].add(c);
            nuevas++;
          }
        }
        recH[i] += nuevas * this.recompensaNiebla;
      }

      if (j.x === this.salida.x && j.y === this.salida.y && !faseCambiada) {
        if (this.modoMision && !this.salidaAbierta) {
          recH[i] -= 2;
        } else if (this.faseJuego === 1) {
          recH[i] += 100;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 70;
            }
          }
          this.frutas = [];
          for (let f = 0; f < this.numJugadores * 5; f++) this._generarFrutaNueva();
          if (this.modoMision) {
            this.entrada = this.salida;
            this.salida = this._generarCoordLejana(this.entrada, 8) || this.entrada;
            this.faseJuego = 2;
            this._configurarTareasFase(2);
          } else {
            const tmp = this.entrada;
            this.entrada = this.salida;
            this.salida = tmp;
            this.faseJuego = 2;
          }
          faseCambiada = true;
          this.eventosUltimoPaso.push("cambio_fase");
        } else if (this.faseJuego === 2) {
          recH[i] += 200;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 150;
            }
          }
          if (this.modoMision) {
            this.entrada = this.salida;
            this.salida = this._generarCoordLejana(this.entrada, 8) || this.entrada;
            this.faseJuego = 3;
            this._configurarTareasFase(0);
          } else {
            const tmp = this.entrada;
            this.entrada = this.salida;
            this.salida = tmp;
            this.faseJuego = 3;
          }
          this._inicializarExploracionFase3();
          faseCambiada = true;
          this.eventosUltimoPaso.push("cambio_fase");
          this.eventosUltimoPaso.push("entrada_niebla");
        } else if (this.faseJuego === 3) {
          recH[i] += 1000;
          if (this.modoCooperativo) {
            const compasVivos = [];
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) compasVivos.push(k);
            }
            if (compasVivos.length > 0) {
              recH[i] += 200;
              for (const k of compasVivos) recH[k] += 800;
            }
          }
          this.ganadorId = i;
          this.ganadorBando = "heroes";
          this.juegoTerminado = true;
          this.eventosUltimoPaso.push("victoria_heroes");
          for (let b = 0; b < recB.length; b++) recB[b] -= 200;
          return this._finalizar(recH, recB);
        }
      }
    }

    // 2. Mover dragones (b0, b1) + Aliento de Fuego v3
    const posBestiasAnt = this.criaturas.map((c) => ({ x: c.x, y: c.y }));
    const vivosPos = this.jugadores.filter((j) => j.hp > 0).map((j) => ({ x: j.x, y: j.y }));

    for (let b = 0; b < this.criaturas.length; b++) {
      const c = this.criaturas[b];
      const accB = accionesBestias[b];
      const distAnt = vivosPos.length
        ? Math.min(...vivosPos.map((h) => Math.abs(c.x - h.x) + Math.abs(c.y - h.y)))
        : 0;

      if (this.modoMision && accB === 5) {
        this._registrarMov(true, b, c.x, c.y, 4);
        if (this.comunicacion) {
          const senB = senalesBestias && b < senalesBestias.length ? senalesBestias[b] : 0;
          this._registrarSenal(true, b, c.x, c.y, senB, recB);
        }
        recB[b] -= 1;
        this._ejecutarAlientoFuego(b, c.x, c.y, recH, recB);
        continue;
      }

      if (accB >= 0 && accB <= 3) this.dirBestias[b] = accB;
      const mov = this._moverEntidad(c.x, c.y, accB);
      const choco = mov.x === c.x && mov.y === c.y && accB !== 4;
      c.x = mov.x;
      c.y = mov.y;
      this._registrarMov(true, b, c.x, c.y, accB);
      if (this.comunicacion) {
        const senB = senalesBestias && b < senalesBestias.length ? senalesBestias[b] : 0;
        this._registrarSenal(true, b, c.x, c.y, senB, recB);
      }

      recB[b] += choco ? -5 : -1;
      if (vivosPos.length) {
        const distNueva = Math.min(...vivosPos.map((h) => Math.abs(c.x - h.x) + Math.abs(c.y - h.y)));
        recB[b] += (distAnt - distNueva) * this.recompensaAcercamiento;
      }

      const fIdx = this.frutas.findIndex((f) => f.x === c.x && f.y === c.y);
      if (fIdx !== -1) {
        this.frutas.splice(fIdx, 1);
        this._generarFrutaNueva();
        recB[b] += 10;
      }
    }

    // 3. Colisiones directas (2 toques fuera de sombra = parálisis en v3 o eliminación)
    for (let i = 0; i < this.jugadores.length; i++) {
      const j = this.jugadores[i];
      if (j.hp <= 0) continue;

      const tocadores = [];
      for (let b = 0; b < this.criaturas.length; b++) {
        const cb = this.criaturas[b];
        const cruce =
          j.x === posBestiasAnt[b].x &&
          j.y === posBestiasAnt[b].y &&
          cb.x === posHeroesAnt[i].x &&
          cb.y === posHeroesAnt[i].y;
        if ((j.x === cb.x && j.y === cb.y) || cruce) tocadores.push(b);
      }

      if (tocadores.length > 0 && !this.enZonaSegura(j.x, j.y)) {
        j.hp -= 1;
        recH[i] -= 20;
        this.flashAlerta = 4;
        for (const b of tocadores) recB[b] += 150;
        if (this.comunicacion || this.modoCooperativo) {
          for (let otroB = 0; otroB < this.criaturas.length; otroB++) {
            if (!tocadores.includes(otroB)) recB[otroB] += 40;
          }
        }
        if (j.hp <= 0) {
          recH[i] -= 50;
          if (this.modoMision) {
            j.paralizado = true;
            this.eventosUltimoPaso.push("paralizado");
          }
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] -= this.modoMision ? 25 : 30;
            }
          }
          if (!this.modoMision) {
            for (let f = 0; f < j.frutasComidas; f++) this._generarFrutaNueva();
            j.frutasComidas = 0;
          }
          for (const b of tocadores) recB[b] += 400;
          if (this.comunicacion || this.modoCooperativo) {
            for (let otroB = 0; otroB < this.criaturas.length; otroB++) {
              if (!tocadores.includes(otroB)) recB[otroB] += 100;
            }
          }
          this.eventosUltimoPaso.push("muerte_dragon");
        } else {
          this.eventosUltimoPaso.push("mordida_dragon");
        }
      }
    }

    if (this.jugadores.every((j) => j.hp <= 0)) {
      this.juegoTerminado = true;
      this.ganadorBando = "bestias";
      for (let b = 0; b < recB.length; b++) recB[b] += 800;
      return this._finalizar(recH, recB);
    }

    if (this.pasosActuales >= this.maxPasos) {
      this.juegoTerminado = true;
      for (let i = 0; i < recH.length; i++) recH[i] -= 20;
      for (let b = 0; b < recB.length; b++) recB[b] -= 20;
      return this._finalizar(recH, recB);
    }

    return this._finalizar(recH, recB);
  }

  _finalizar(recH, recB) {
    for (let i = 0; i < this.jugadores.length; i++) this.jugadores[i].puntuacionActual += recH[i];
    for (let b = 0; b < this.criaturas.length; b++) this.puntuacionesBestias[b] += recB[b];
    return this.juegoTerminado;
  }

  _contarUnicas(vis) {
    let n = 0;
    for (let i = 0; i < vis.length; i++) if (vis[i] > 0) n++;
    return n;
  }

  obtenerEstadosHeroes() {
    return this.jugadores.map((j, i) => {
      const mapa = new Int8Array(this.filas * this.columnas);
      for (const a of this.arboles) {
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            const nx = a.x + dx, ny = a.y + dy;
            if (nx >= 0 && nx < this.columnas && ny >= 0 && ny < this.filas) mapa[ny * this.columnas + nx] = 1;
          }
        }
      }
      for (const a of this.arboles) mapa[a.y * this.columnas + a.x] = 2;
      for (const f of this.frutas) mapa[f.y * this.columnas + f.x] = 3;
      for (const c of this.criaturas) mapa[c.y * this.columnas + c.x] = 4;
      mapa[this.entrada.y * this.columnas + this.entrada.x] = 6;
      mapa[this.salida.y * this.columnas + this.salida.x] = 5;
      for (let k = 0; k < this.jugadores.length; k++) {
        if (k !== i && this.jugadores[k].hp > 0) {
          mapa[this.jugadores[k].y * this.columnas + this.jugadores[k].x] = 7;
        }
      }
      if (j.hp > 0 || (this.modoMision && j.paralizado)) mapa[j.y * this.columnas + j.x] = 8;

      if (this.faseJuego === 3) {
        for (let r = 0; r < this.filas; r++) {
          for (let c = 0; c < this.columnas; c++) {
            if (Math.abs(c - j.x) > this.radioNiebla || Math.abs(r - j.y) > this.radioNiebla) {
              mapa[r * this.columnas + c] = -1;
            }
          }
        }
      }

      let mision = { activa: false, salidaAbierta: true };
      if (this.modoMision) {
        const totT = Math.max(1, this.tareasActivas.length);
        const compT = this.tareasActivas.filter((t) => t.completada).length;
        let compaPar = null;
        for (let k = 0; k < this.jugadores.length; k++) {
          const otro = this.jugadores[k];
          if (k !== i && otro.hp <= 0 && otro.paralizado) {
            const vis =
              this.faseJuego < 3 ||
              (Math.abs(otro.x - j.x) <= this.radioNiebla && Math.abs(otro.y - j.y) <= this.radioNiebla);
            if (vis) compaPar = { x: otro.x, y: otro.y };
          }
        }
        mision = {
          activa: true,
          salidaAbierta: this.salidaAbierta,
          progresoTareas: this.salidaAbierta ? 1.0 : compT / totT,
          faltaFrutas: this.tareasActivas.some((t) => t.tipo === "frutas" && !t.completada),
          faltaSwitch: this.tareasActivas.some((t) => t.tipo === "switch" && !t.completada),
          faltaGemas: this.tareasActivas.some((t) => t.tipo === "gemas" && !t.completada),
          objetivoTarea: this._objetivoTareaMasCercano(j.x, j.y, true),
          yoParalizado: Boolean(j.paralizado),
          compaParalizado: compaPar,
        };
      }

      const h = this.histHeroes[i];
      return {
        mapa,
        hp: j.hp,
        paralizado: Boolean(j.paralizado),
        frutas: j.frutasComidas,
        exploradasFase3: this.faseJuego === 3 ? this.exploradasFase3[i] : new Set(),
        puntuacionActual: j.puntuacionActual,
        metaRanking: this.metaRanking,
        memoriaVisitas: this.visHeroes[i],
        memoriaUltimoPaso: this.ultHeroes[i],
        ultimasAcciones: [h.length >= 1 ? h[h.length - 1] : -1, h.length >= 2 ? h[h.length - 2] : -1],
        pasosActuales: this.pasosActuales,
        maxPasos: this.maxPasos,
        casillasUnicas: this._contarUnicas(this.visHeroes[i]),
        comunicacion: this._obtenerInfoCom(false, i),
        mision,
      };
    });
  }

  obtenerEstadosBestias() {
    const heroesVivos = this.jugadores
      .filter((j) => j.hp > 0)
      .map((j) => ({ x: j.x, y: j.y, hp: j.hp, enSombra: this.enZonaSegura(j.x, j.y) }));
    const paralizados = this.jugadores
      .filter((j) => j.hp <= 0 && j.paralizado)
      .map((j) => ({ x: j.x, y: j.y }));

    return this.criaturas.map((c, b) => {
      const mapa = new Int8Array(this.filas * this.columnas);
      for (const a of this.arboles) {
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            const nx = a.x + dx, ny = a.y + dy;
            if (nx >= 0 && nx < this.columnas && ny >= 0 && ny < this.filas) mapa[ny * this.columnas + nx] = 1;
          }
        }
      }
      for (const a of this.arboles) mapa[a.y * this.columnas + a.x] = 2;
      for (const f of this.frutas) mapa[f.y * this.columnas + f.x] = 3;
      mapa[this.entrada.y * this.columnas + this.entrada.x] = 6;
      mapa[this.salida.y * this.columnas + this.salida.x] = 5;
      for (let k = 0; k < this.criaturas.length; k++) {
        if (k !== b) mapa[this.criaturas[k].y * this.columnas + this.criaturas[k].x] = 7;
      }
      for (const h of heroesVivos) mapa[h.y * this.columnas + h.x] = 9;
      mapa[c.y * this.columnas + c.x] = 8;

      const fuegoObj = this.modoMision ? this._buscarHeroeEnLineaFuego(c.x, c.y) : null;
      const hist = this.histBestias[b];
      return {
        mapa,
        heroes: heroesVivos,
        faseJuego: this.faseJuego,
        numHeroesTotal: this.numJugadores,
        puntuacionActual: this.puntuacionesBestias[b],
        memoriaVisitas: this.visBestias[b],
        memoriaUltimoPaso: this.ultBestias[b],
        ultimasAcciones: [hist.length >= 1 ? hist[hist.length - 1] : -1, hist.length >= 2 ? hist[hist.length - 2] : -1],
        pasosActuales: this.pasosActuales,
        maxPasos: this.maxPasos,
        casillasUnicas: this._contarUnicas(this.visBestias[b]),
        comunicacion: this._obtenerInfoCom(true, b),
        mision: {
          activa: this.modoMision,
          salidaAbierta: this.salidaAbierta,
          fuegoCooldown: this.cooldownFuegoBestias?.[b] || 0,
          fuegoCooldownMax: this.cooldownFuegoMax,
          heroeEnLinea: Boolean(fuegoObj),
          heroeEnLineaSombra: Boolean(fuegoObj?.enSombra),
          heroeEnLineaSalida: Boolean(fuegoObj?.cercaSalida),
          paralizados,
        },
      };
    });
  }
}
