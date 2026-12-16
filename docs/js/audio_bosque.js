/**
 * Motor de audio y música 16-bit procedural (Web Audio API).
 * Cero archivos MP3 externos: 100% ligero, compatible con MIT y móvil (Android/iOS).
 */

export class AudioBosque {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.musicGain = null;
    this.sfxGain = null;
    this.ruidoBuffer = null;

    this.habilitado = true;
    this.desbloqueado = false;
    this.temaActual = null; // "leyenda" | "terror" | null
    this.timerMusica = null;
    this.pasoMelodia = 0;
    this._ultimoVozHormiga = { 0: 0, 1: 0 };
  }

  _asegurarContexto() {
    if (this.ctx) return true;
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return false;

    this.ctx = new AudioCtx();
    this.masterGain = this.ctx.createGain();
    this.masterGain.gain.value = this.habilitado ? 0.85 : 0.0;
    this.masterGain.connect(this.ctx.destination);

    this.musicGain = this.ctx.createGain();
    this.musicGain.gain.value = 0.24; // Música de fondo suave
    this.musicGain.connect(this.masterGain);

    this.sfxGain = this.ctx.createGain();
    this.sfxGain.gain.value = 0.72; // Efectos claros sobre la música
    this.sfxGain.connect(this.masterGain);

    // Pre-generar buffer de ruido blanco (1.5s) para rugidos y viento de terror
    const sr = this.ctx.sampleRate;
    const len = Math.floor(sr * 1.5);
    this.ruidoBuffer = this.ctx.createBuffer(1, len, sr);
    const data = this.ruidoBuffer.getChannelData(0);
    for (let i = 0; i < len; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    return true;
  }

  desbloquear(temaInicial = "leyenda") {
    if (!this._asegurarContexto()) return;
    if (this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    this.desbloqueado = true;
    if (this.habilitado && !this.timerMusica && temaInicial) {
      this.establecerMusica(temaInicial);
    }
  }

  alternarAudio(temaDeseado = "leyenda") {
    this.habilitado = !this.habilitado;
    if (!this._asegurarContexto()) return this.habilitado;

    const now = this.ctx.currentTime;
    if (this.habilitado) {
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
      this.desbloqueado = true;
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setTargetAtTime(0.85, now, 0.05);
      this.establecerMusica(temaDeseado);
    } else {
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setTargetAtTime(0.0, now, 0.05);
      this.detenerMusica();
    }
    return this.habilitado;
  }

  suspender() {
    if (this.ctx && this.ctx.state === "running") {
      this.ctx.suspend().catch(() => {});
    }
  }

  reanudar() {
    if (this.ctx && this.habilitado && this.desbloqueado && this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
  }

  // --- HELPER DE NOTAS ---
  _tocarNota(freq, duracion, tipo = "triangle", vol = 0.25, destino = null, delay = 0, attack = 0.02) {
    if (!this.ctx || !this.habilitado) return;
    const now = this.ctx.currentTime + delay;
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = tipo;
    osc.frequency.setValueAtTime(freq, now);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(vol, now + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duracion);

    osc.connect(gain);
    gain.connect(destino || this.sfxGain);
    osc.start(now);
    osc.stop(now + duracion + 0.03);
  }

  // =======================================================
  // EFECTOS DE SONIDO (SFX)
  // =======================================================

  /** 🐜 Voz diminuta tipo hormiga al hablar un Héroe (α, β, γ). Dragones en silencio. */
  sonidoHormigaHeroe(heroeIdx, simbolo) {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    if (this.ctx.state !== "running") return;
    if (simbolo < 1 || simbolo > 3) return;

    const claveH = heroeIdx % 2;
    const ahoraMs = performance.now();
    if (ahoraMs - (this._ultimoVozHormiga[claveH] || 0) < 220) return;
    this._ultimoVozHormiga[claveH] = ahoraMs;

    const pitch = claveH === 0 ? 1.0 : 1.14;
    const panVal = claveH === 0 ? -0.22 : 0.22;
    const baseNow = this.ctx.currentTime;

    // Nodo de paneo estéreo opcional (fallback directo a sfxGain si el navegador no lo soporta)
    let destino = this.sfxGain;
    if (typeof this.ctx.createStereoPanner === "function") {
      const panner = this.ctx.createStereoPanner();
      panner.pan.setValueAtTime(panVal, baseNow);
      panner.connect(this.sfxGain);
      destino = panner;
    }

    const silaba = (fIni, fFin, dur, delay, trinoHz, ruidoVol) => {
      const t0 = baseNow + delay;
      const osc = this.ctx.createOscillator();
      const oscArm = this.ctx.createOscillator();
      const lfo = this.ctx.createOscillator();
      const lfoGain = this.ctx.createGain();
      const envGain = this.ctx.createGain();
      const armGain = this.ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(fIni, t0);
      osc.frequency.exponentialRampToValueAtTime(Math.max(200, fFin), t0 + dur);

      oscArm.type = "triangle";
      oscArm.frequency.setValueAtTime(fIni * 2.0, t0);
      oscArm.frequency.exponentialRampToValueAtTime(Math.max(400, fFin * 2.0), t0 + dur);
      armGain.gain.setValueAtTime(0.28, t0);

      // Estridulación rápida de hormiga (modulación AM)
      lfo.type = "sine";
      lfo.frequency.setValueAtTime(trinoHz, t0);
      lfoGain.gain.setValueAtTime(0.06, t0);

      envGain.gain.setValueAtTime(0.0001, t0);
      envGain.gain.linearRampToValueAtTime(0.16, t0 + Math.min(0.005, dur * 0.25));
      envGain.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);

      osc.connect(envGain);
      oscArm.connect(armGain);
      armGain.connect(envGain);
      lfo.connect(lfoGain);
      lfoGain.connect(envGain.gain);
      envGain.connect(destino);

      osc.start(t0);
      oscArm.start(t0);
      lfo.start(t0);
      osc.stop(t0 + dur + 0.015);
      oscArm.stop(t0 + dur + 0.015);
      lfo.stop(t0 + dur + 0.015);

      // Micro-clic quitinoso de alta frecuencia
      if (this.ruidoBuffer && ruidoVol > 0) {
        const noise = this.ctx.createBufferSource();
        noise.buffer = this.ruidoBuffer;
        const hp = this.ctx.createBiquadFilter();
        hp.type = "highpass";
        hp.frequency.setValueAtTime(2800, t0);
        const ng = this.ctx.createGain();
        ng.gain.setValueAtTime(0.0001, t0);
        ng.gain.linearRampToValueAtTime(ruidoVol, t0 + 0.003);
        ng.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
        noise.connect(hp);
        hp.connect(ng);
        ng.connect(destino);
        noise.start(t0, Math.random() * 0.8, dur + 0.01);
      }
    };

    if (simbolo === 1) {
      // α: 2 sílabas agudas ascendentes ("pi-pí")
      silaba(1750 * pitch, 2350 * pitch, 0.022, 0.0, 135, 0.025);
      silaba(2200 * pitch, 3050 * pitch, 0.032, 0.032, 150, 0.02);
    } else if (simbolo === 2) {
      // β: 3 micro-clics rápidos descendentes ("tk-tk-tk")
      silaba(2700 * pitch, 2000 * pitch, 0.015, 0.0, 175, 0.045);
      silaba(2500 * pitch, 1850 * pitch, 0.015, 0.023, 175, 0.045);
      silaba(2300 * pitch, 1600 * pitch, 0.020, 0.046, 160, 0.04);
    } else {
      // γ: 2 trinos vibrantes urgentes ("bzz-pip")
      silaba(2100 * pitch, 3150 * pitch, 0.028, 0.0, 195, 0.035);
      silaba(3200 * pitch, 2400 * pitch, 0.024, 0.037, 185, 0.035);
    }
  }

  /** 🍎 Aprobación suave al comer una fruta */
  sonidoFruta() {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    // Dos notas dulces y cálidas (Mi5 -> La5)
    this._tocarNota(659.25, 0.14, "sine", 0.24, this.sfxGain, 0.0, 0.01);
    this._tocarNota(880.0, 0.22, "triangle", 0.20, this.sfxGain, 0.075, 0.01);
  }

  /** ✨ Sonido de descubrimiento al pasar de un mundo/fase a otro */
  sonidoDescubrimiento() {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    // Arpegio mágico ascendente estilo "secreto descubierto" (Re mayor brillante)
    const notas = [587.33, 739.99, 880.0, 1174.66, 1479.98];
    notas.forEach((f, i) => {
      const esUltima = i === notas.length - 1;
      this._tocarNota(f, esUltima ? 0.55 : 0.18, "triangle", esUltima ? 0.30 : 0.22, this.sfxGain, i * 0.08, 0.01);
      this._tocarNota(f * 0.5, esUltima ? 0.50 : 0.15, "sine", 0.12, this.sfxGain, i * 0.08, 0.01);
    });
  }

  /** 🏆 Fanfarria heroica al escapar de la Fase 3 */
  sonidoVictoria() {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    const seq = [
      [392.0, 0.0, 0.14],
      [493.88, 0.11, 0.14],
      [587.33, 0.22, 0.16],
      [783.99, 0.36, 0.58],
    ];
    for (const [f, d, dur] of seq) {
      this._tocarNota(f, dur, "triangle", 0.28, this.sfxGain, d, 0.012);
      this._tocarNota(f * 0.5, dur, "sine", 0.14, this.sfxGain, d, 0.012);
    }
  }

  /** 🐉 Gruñido corto en 1er toque de dragón (aún queda 1 HP) */
  sonidoMordidaDragon() {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(165, now);
    osc.frequency.exponentialRampToValueAtTime(72, now + 0.22);
    g.gain.setValueAtTime(0.001, now);
    g.gain.linearRampToValueAtTime(0.28, now + 0.02);
    g.gain.exponentialRampToValueAtTime(0.001, now + 0.25);

    const filtro = this.ctx.createBiquadFilter();
    filtro.type = "lowpass";
    filtro.frequency.setValueAtTime(520, now);

    osc.connect(filtro);
    filtro.connect(g);
    g.connect(this.sfxGain);
    osc.start(now);
    osc.stop(now + 0.27);
  }

  /** 🐉🔥 Rugido feroz de dragón cuando mata a un héroe */
  sonidoRugidoDragon() {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) return;
    const now = this.ctx.currentTime;
    const dur = 1.05;

    // Capa 1: Rugido gutural FM (sawtooth grave modulado para textura feroz)
    const carrier = this.ctx.createOscillator();
    const mod = this.ctx.createOscillator();
    const modGain = this.ctx.createGain();
    const filtroVoz = this.ctx.createBiquadFilter();
    const vozGain = this.ctx.createGain();

    carrier.type = "sawtooth";
    carrier.frequency.setValueAtTime(155, now);
    carrier.frequency.linearRampToValueAtTime(190, now + 0.14);
    carrier.frequency.exponentialRampToValueAtTime(52, now + dur);

    mod.type = "sine";
    mod.frequency.setValueAtTime(34, now);
    mod.frequency.linearRampToValueAtTime(18, now + dur);
    modGain.gain.setValueAtTime(48, now);
    modGain.gain.exponentialRampToValueAtTime(12, now + dur);

    filtroVoz.type = "lowpass";
    filtroVoz.frequency.setValueAtTime(780, now);
    filtroVoz.frequency.exponentialRampToValueAtTime(190, now + dur);
    filtroVoz.Q.value = 3.5;

    vozGain.gain.setValueAtTime(0.001, now);
    vozGain.gain.linearRampToValueAtTime(0.45, now + 0.06);
    vozGain.gain.setValueAtTime(0.40, now + 0.35);
    vozGain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    mod.connect(modGain);
    modGain.connect(carrier.frequency);
    carrier.connect(filtroVoz);
    filtroVoz.connect(vozGain);
    vozGain.connect(this.sfxGain);

    carrier.start(now);
    mod.start(now);
    carrier.stop(now + dur + 0.04);
    mod.stop(now + dur + 0.04);

    // Capa 2: Aliento rugiente (ruido blanco con barrido pasa-banda)
    if (this.ruidoBuffer) {
      const noise = this.ctx.createBufferSource();
      noise.buffer = this.ruidoBuffer;
      const bp = this.ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime(950, now);
      bp.frequency.exponentialRampToValueAtTime(210, now + dur);
      bp.Q.value = 1.6;

      const nGain = this.ctx.createGain();
      nGain.gain.setValueAtTime(0.001, now);
      nGain.gain.linearRampToValueAtTime(0.38, now + 0.07);
      nGain.gain.exponentialRampToValueAtTime(0.001, now + dur);

      noise.connect(bp);
      bp.connect(nGain);
      nGain.connect(this.sfxGain);
      noise.start(now);
      noise.stop(now + dur + 0.04);
    }
  }

  // =======================================================
  // MÚSICA DE FONDO PROCEDURAL (MUNDO DE LEYENDA Y TERROR)
  // =======================================================

  detenerMusica() {
    if (this.timerMusica) {
      clearInterval(this.timerMusica);
      this.timerMusica = null;
    }
    this.temaActual = null;
  }

  establecerMusica(tema) {
    if (!this.habilitado || !this.desbloqueado || !this._asegurarContexto()) {
      this.temaActual = tema;
      return;
    }
    if (this.temaActual === tema && this.timerMusica) return;

    this.detenerMusica();
    this.temaActual = tema;
    this.pasoMelodia = 0;

    if (tema === "leyenda") {
      this._iniciarMusicaLeyenda();
    } else if (tema === "terror") {
      this._iniciarMusicaTerror();
    }
  }

  /** 🎵 Música leve de "Mundo de Leyenda" (Fases 1 y 2) */
  _iniciarMusicaLeyenda() {
    // Motivo suave estilo aventura medieval en Re dórico (arpa + flauta tenue)
    const melodia = [
      293.66, 349.23, 440.0, 392.0, 349.23, 329.63, 293.66, 0,
      349.23, 440.0, 523.25, 440.0, 392.0, 349.23, 329.63, 0,
      293.66, 392.0, 440.0, 587.33, 523.25, 440.0, 392.0, 349.23,
      329.63, 349.23, 392.0, 329.63, 293.66, 0, 293.66, 0,
    ];
    const bajos = [
      146.83, 0, 220.0, 0, 174.61, 0, 146.83, 0,
      174.61, 0, 261.63, 0, 196.0, 0, 164.81, 0,
      146.83, 0, 196.0, 0, 220.0, 0, 174.61, 0,
      164.81, 0, 196.0, 0, 146.83, 0, 146.83, 0,
    ];

    const tick = () => {
      if (!this.habilitado || this.temaActual !== "leyenda" || !this.ctx || this.ctx.state !== "running") return;
      const idx = this.pasoMelodia % melodia.length;
      const fMel = melodia[idx];
      const fBaj = bajos[idx];

      if (fMel > 0) {
        // Flauta/arpa dulce
        this._tocarNota(fMel, 0.42, "triangle", 0.24, this.musicGain, 0.0, 0.03);
        this._tocarNota(fMel * 2, 0.22, "sine", 0.06, this.musicGain, 0.02, 0.02);
      }
      if (fBaj > 0) {
        // Bajo cálido leve
        this._tocarNota(fBaj, 0.65, "sine", 0.26, this.musicGain, 0.0, 0.04);
      }
      this.pasoMelodia++;
    };

    tick();
    this.timerMusica = setInterval(tick, 340);
  }

  /** 👻 Música de fondo de terror / tensión (Fase 3: Niebla de Guerra) */
  _iniciarMusicaTerror() {
    // Notas oscuras en tritono y semitonos (tensión de niebla)
    const notasOscuras = [
      0, 311.13, 0, 0, 293.66, 0, 0, 207.65,
      0, 0, 311.13, 293.66, 0, 0, 277.18, 0,
    ];

    const tick = () => {
      if (!this.habilitado || this.temaActual !== "terror" || !this.ctx || this.ctx.state !== "running") return;
      const step = this.pasoMelodia;
      const now = this.ctx.currentTime;

      // 1. Latido grave lento tipo corazón cada 4 pasos (boom-boom)
      if (step % 4 === 0) {
        this._tocarNota(58, 0.26, "sine", 0.55, this.musicGain, 0.0, 0.01);
        this._tocarNota(52, 0.22, "sine", 0.42, this.musicGain, 0.17, 0.01);
      }

      // 2. Drone oscuro profundo con filtro paso-bajo cada 8 pasos
      if (step % 8 === 0) {
        const osc = this.ctx.createOscillator();
        const flt = this.ctx.createBiquadFilter();
        const g = this.ctx.createGain();
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(65.41, now); // Do2 grave
        osc.frequency.linearRampToValueAtTime(61.74, now + 2.8); // Desafina a Si1
        flt.type = "lowpass";
        flt.frequency.setValueAtTime(175, now);
        g.gain.setValueAtTime(0.001, now);
        g.gain.linearRampToValueAtTime(0.24, now + 0.6);
        g.gain.exponentialRampToValueAtTime(0.001, now + 3.0);
        osc.connect(flt);
        flt.connect(g);
        g.connect(this.musicGain);
        osc.start(now);
        osc.stop(now + 3.05);
      }

      // 3. Nota espectral disonante dispersa
      const f = notasOscuras[step % notasOscuras.length];
      if (f > 0) {
        this._tocarNota(f, 0.85, "sine", 0.18, this.musicGain, 0.04, 0.12);
        this._tocarNota(f * 1.414, 0.55, "triangle", 0.06, this.musicGain, 0.08, 0.1);
      }

      // 4. Viento sombrío ocasional en la niebla
      if (step % 12 === 6 && this.ruidoBuffer) {
        const src = this.ctx.createBufferSource();
        src.buffer = this.ruidoBuffer;
        const bp = this.ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.frequency.setValueAtTime(340, now);
        bp.frequency.linearRampToValueAtTime(520, now + 1.2);
        bp.Q.value = 4.0;
        const g = this.ctx.createGain();
        g.gain.setValueAtTime(0.001, now);
        g.gain.linearRampToValueAtTime(0.14, now + 0.5);
        g.gain.exponentialRampToValueAtTime(0.001, now + 1.4);
        src.connect(bp);
        bp.connect(g);
        g.connect(this.musicGain);
        src.start(now);
        src.stop(now + 1.45);
      }

      this.pasoMelodia++;
    };

    tick();
    this.timerMusica = setInterval(tick, 380);
  }
}
