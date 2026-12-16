"""
Sintetizador procedural de voces de hormiga para los Héroes (H0 y H1)
en el modo Comunicación Emergente de El Bosque.

No requiere archivos .wav externos: genera en memoria ráfagas cortas de
estridulación y chirridos agudos (1.5–3.6 kHz) usando NumPy + pygame.mixer.
Los dragones permanecen en silencio por diseño.
"""

import time
import numpy as np
import pygame


class SintetizadorHormiga:
    """Genera y reproduce voces diminutas tipo hormiga para los símbolos α, β y γ."""

    SAMPLE_RATE = 22050

    def __init__(self, volumen=0.30, cooldown_seg=0.22):
        self.disponible = False
        self.silenciado = False
        self.volumen = float(volumen)
        self.cooldown_seg = float(cooldown_seg)
        self._ultimo_play = {}
        self._sonidos = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.SAMPLE_RATE,
                    size=-16,
                    channels=2,
                    buffer=512,
                )
            self._construir_banco_voces()
            self.disponible = True
        except pygame.error:
            self.disponible = False

    def _silaba_hormiga(self, f_ini, f_fin, dur_s, estridulacion_hz=125.0, ruido_amt=0.08):
        """Sintetiza una micro-sílaba aguda de insecto con barrido de frecuencia y trino."""
        n = max(1, int(self.SAMPLE_RATE * dur_s))
        t = np.linspace(0.0, dur_s, n, endpoint=False, dtype=np.float32)

        # Barrido suave de frecuencia (chirp) + vibrato diminuto
        frac = t / max(dur_s, 1e-6)
        freq = f_ini + (f_fin - f_ini) * (frac ** 0.85)
        fase = 2.0 * np.pi * np.cumsum(freq) / self.SAMPLE_RATE

        # Onda fundamental + segundo armónico brillante (timbre agudo/pequeño)
        onda = 0.72 * np.sin(fase) + 0.28 * np.sin(2.0 * fase + 0.4)

        # Estridulación rápida (modulación de amplitud típica de hormigas/insectos)
        trino = 0.65 + 0.35 * np.sin(2.0 * np.pi * estridulacion_hz * t)

        # Micro-textura quitinosa (clic sutil de alta frecuencia)
        rng = np.random.default_rng(int(f_ini * 13 + f_fin * 7 + dur_s * 10000))
        ruido = rng.uniform(-1.0, 1.0, size=n).astype(np.float32)
        # Filtro paso-alto simple (diferencia de primer orden) para sonido crujiente fino
        ruido_hp = np.diff(ruido, prepend=0.0) * 0.5

        # Envolvente rápida con ataque seco y caída limpia (sin clics de corte)
        env = np.sin(np.pi * frac) ** 0.55

        return ((onda * trino) + ruido_amt * ruido_hp) * env

    def _pausa(self, dur_s):
        return np.zeros(max(1, int(self.SAMPLE_RATE * dur_s)), dtype=np.float32)

    def _a_sound_pygame(self, mono_float, pan=0.0):
        """Convierte una señal mono [-1, 1] a Sound estéreo int16 con paneo sutil."""
        pico = float(np.max(np.abs(mono_float))) if mono_float.size > 0 else 1.0
        if pico > 1e-6:
            mono_float = mono_float / pico

        # Paneo leve: H0 ligeramente izquierda, H1 ligeramente derecha
        gan_izq = np.clip(1.0 - max(0.0, pan), 0.3, 1.0)
        gan_der = np.clip(1.0 + min(0.0, pan), 0.3, 1.0)

        izq = np.clip(mono_float * gan_izq * 26000.0, -32767, 32767).astype("<i2")
        der = np.clip(mono_float * gan_der * 26000.0, -32767, 32767).astype("<i2")
        estereo = np.empty(mono_float.size * 2, dtype="<i2")
        estereo[0::2] = izq
        estereo[1::2] = der

        snd = pygame.mixer.Sound(buffer=estereo.tobytes())
        snd.set_volume(self.volumen)
        return snd

    def _generar_voz(self, heroe_idx, simbolo):
        """
        Construye una "palabrita" de hormiga única para cada símbolo (α, β, γ):
          - α (1): 2 sílabas agudas ascendentes ("¡pi-pí!")
          - β (2): 3 clics rápidos descendentes ("¡tk-tk-tk!")
          - γ (3): 2 trinos vibrantes urgentes ("¡bzz-pip!")
        H1 suena un 14% más agudo que H0 para distinguir quién habla al oído.
        """
        pitch = 1.0 if heroe_idx == 0 else 1.14
        pan = -0.22 if heroe_idx == 0 else 0.22

        if simbolo == 1:  # α: curioso / llamada ascendente
            partes = [
                self._silaba_hormiga(1750 * pitch, 2350 * pitch, 0.022, estridulacion_hz=135.0, ruido_amt=0.07),
                self._pausa(0.010),
                self._silaba_hormiga(2200 * pitch, 3050 * pitch, 0.032, estridulacion_hz=150.0, ruido_amt=0.06),
            ]
        elif simbolo == 2:  # β: parloteo rápido de 3 clics (aviso / alerta)
            partes = [
                self._silaba_hormiga(2700 * pitch, 2000 * pitch, 0.015, estridulacion_hz=175.0, ruido_amt=0.14),
                self._pausa(0.008),
                self._silaba_hormiga(2500 * pitch, 1850 * pitch, 0.015, estridulacion_hz=175.0, ruido_amt=0.14),
                self._pausa(0.008),
                self._silaba_hormiga(2300 * pitch, 1600 * pitch, 0.020, estridulacion_hz=160.0, ruido_amt=0.12),
            ]
        else:  # γ (3): trino agudo doble (urgencia)
            partes = [
                self._silaba_hormiga(2100 * pitch, 3150 * pitch, 0.028, estridulacion_hz=195.0, ruido_amt=0.11),
                self._pausa(0.009),
                self._silaba_hormiga(3200 * pitch, 2400 * pitch, 0.024, estridulacion_hz=185.0, ruido_amt=0.11),
            ]

        onda = np.concatenate(partes)
        return self._a_sound_pygame(onda, pan=pan)

    def _construir_banco_voces(self):
        for h_idx in (0, 1):
            for sim in (1, 2, 3):
                self._sonidos[(h_idx, sim)] = self._generar_voz(h_idx, sim)

    def alternar_silencio(self):
        self.silenciado = not self.silenciado
        return self.silenciado

    def reproducir_heroe(self, heroe_idx, simbolo):
        """Reproduce la voz de hormiga del héroe si no está en cooldown ni silenciado."""
        if not self.disponible or self.silenciado or simbolo not in (1, 2, 3):
            return
        clave_h = int(heroe_idx) % 2
        ahora = time.monotonic()
        if ahora - self._ultimo_play.get(clave_h, 0.0) < self.cooldown_seg:
            return
        self._ultimo_play[clave_h] = ahora

        snd = self._sonidos.get((clave_h, int(simbolo)))
        if snd is not None:
            snd.play()
