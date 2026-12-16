/**
 * Motor del entorno "El Bosque" + Inferencia DQN (242 entradas Héroe / 230 entradas Dragón)
 * Portado fielmente de `entorno/bosque_env.py` y `agentes/nano_ia.py` para correr a 0 ms en el celular.
 */

const COLS = 20;
const FILAS = 30;
const MAX_PASOS = 400;
const RADIO_NIEBLA = 2;

export const NUM_CARACTERISTICAS_COM = 13;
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

export class BosqueSim {
  constructor(numJugadores = 2, { comunicacion = false, modoCooperativo = false } = {}) {
    this.columnas = COLS;
    this.filas = FILAS;
    this.numJugadores = numJugadores;
    this.comunicacion = Boolean(comunicacion);
    this.modoCooperativo = Boolean(modoCooperativo);
    this.ttlSenal = 4;
    this.costoSenal = 0.05;
    this.maxPasos = MAX_PASOS;
    this.radioNiebla = RADIO_NIEBLA;
    this.recompensaNiebla = 0.5;
    this.recompensaAcercamiento = 1.5;
    this.hpMaxHeroe = 2;
    this.metaRanking = 0;
    this.reset(0);
  }

  configurarModo({ comunicacion = false, modoCooperativo = false } = {}) {
    this.comunicacion = Boolean(comunicacion);
    this.modoCooperativo = Boolean(modoCooperativo);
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
    if (this.entrada) ocupadas.add(this._key(this.entrada.x, this.entrada.y));
    if (this.salida) ocupadas.add(this._key(this.salida.x, this.salida.y));
    for (const j of this.jugadores) ocupadas.add(this._key(j.x, j.y));
    if (ocupadas.size >= this.columnas * this.filas) return null;

    while (true) {
      const x = Math.floor(Math.random() * this.columnas);
      const y = Math.floor(Math.random() * this.filas);
      if (!ocupadas.has(this._key(x, y))) return { x, y };
    }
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
        frutasComidas: 0,
        puntuacionActual: 0,
      });
    }

    this.puntuacionesBestias = this.criaturas.map(() => 0);
    this.juegoTerminado = false;
    this.pasosActuales = 0;
    this.faseJuego = 1;
    this.ganadorId = null;
    this.ganadorBando = null;
    this.flashAlerta = 0;
    this.eventosUltimoPaso = [];
    this.exploradasFase3 = this.jugadores.map(() => new Set());
    this._inicializarMemoria();
    this._inicializarComunicacion();
  }

  step(acciones, accionesBestias, senales = null, senalesBestias = null) {
    this.eventosUltimoPaso = [];
    this.eventosVozHeroes = [];
    if (this.juegoTerminado) return true;
    this.pasosActuales += 1;

    const recH = this.jugadores.map(() => 0);
    const recB = this.criaturas.map(() => 0);
    const posHeroesAnt = this.jugadores.map((j) => ({ x: j.x, y: j.y }));
    let faseCambiada = false;

    // 1. Mover héroes
    for (let i = 0; i < this.jugadores.length; i++) {
      const j = this.jugadores[i];
      if (j.hp <= 0) continue;

      const xAnt = j.x, yAnt = j.y;
      const salidaVisAntes =
        this.faseJuego < 3 ||
        (Math.abs(xAnt - this.salida.x) <= this.radioNiebla &&
          Math.abs(yAnt - this.salida.y) <= this.radioNiebla);
      const distAnt = Math.abs(xAnt - this.salida.x) + Math.abs(yAnt - this.salida.y);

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

      if (salidaVisAntes) {
        const distNueva = Math.abs(j.x - this.salida.x) + Math.abs(j.y - this.salida.y);
        recH[i] += (distAnt - distNueva) * this.recompensaAcercamiento;
      }

      const fIdx = this.frutas.findIndex((f) => f.x === j.x && f.y === j.y);
      if (fIdx !== -1) {
        j.hp = Math.min(this.hpMaxHeroe, j.hp + 1);
        j.frutasComidas += 1;
        this.frutas.splice(fIdx, 1);
        recH[i] += 20;
        this.eventosUltimoPaso.push("fruta");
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
        if (this.faseJuego === 1) {
          recH[i] += 100;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 70;
            }
          }
          this.frutas = [];
          for (let f = 0; f < this.numJugadores * 5; f++) this._generarFrutaNueva();
          const tmp = this.entrada;
          this.entrada = this.salida;
          this.salida = tmp;
          this.faseJuego = 2;
          faseCambiada = true;
          this.eventosUltimoPaso.push("cambio_fase");
        } else if (this.faseJuego === 2) {
          recH[i] += 200;
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] += 150;
            }
          }
          const tmp = this.entrada;
          this.entrada = this.salida;
          this.salida = tmp;
          this.faseJuego = 3;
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

    // 2. Mover dragones (b0, b1)
    const posBestiasAnt = this.criaturas.map((c) => ({ x: c.x, y: c.y }));
    const vivosPos = this.jugadores.filter((j) => j.hp > 0).map((j) => ({ x: j.x, y: j.y }));

    for (let b = 0; b < this.criaturas.length; b++) {
      const c = this.criaturas[b];
      const accB = accionesBestias[b];
      const distAnt = vivosPos.length
        ? Math.min(...vivosPos.map((h) => Math.abs(c.x - h.x) + Math.abs(c.y - h.y)))
        : 0;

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

    // 3. Colisiones directas (2 toques fuera de sombra = eliminación)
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
          if (this.modoCooperativo) {
            for (let k = 0; k < this.jugadores.length; k++) {
              if (k !== i && this.jugadores[k].hp > 0) recH[k] -= 30;
            }
          }
          for (let f = 0; f < j.frutasComidas; f++) this._generarFrutaNueva();
          j.frutasComidas = 0;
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
      if (j.hp > 0) mapa[j.y * this.columnas + j.x] = 8;

      if (this.faseJuego === 3) {
        for (let r = 0; r < this.filas; r++) {
          for (let c = 0; c < this.columnas; c++) {
            if (Math.abs(c - j.x) > this.radioNiebla || Math.abs(r - j.y) > this.radioNiebla) {
              mapa[r * this.columnas + c] = -1;
            }
          }
        }
      }

      const h = this.histHeroes[i];
      return {
        mapa,
        hp: j.hp,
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
      };
    });
  }

  obtenerEstadosBestias() {
    const heroesVivos = this.jugadores
      .filter((j) => j.hp > 0)
      .map((j) => ({ x: j.x, y: j.y, hp: j.hp, enSombra: this.enZonaSegura(j.x, j.y) }));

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
      };
    });
  }
}
