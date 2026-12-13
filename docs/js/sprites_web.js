/**
 * Biblioteca de sprites pixel-art 16-bit procedurales para HTML5 Canvas.
 * Portada de `entorno/sprites_bosque.py` (cero assets externos, 100% MIT).
 */

function crearSpritePixelArt(matriz, paleta, tam) {
  const filas = matriz.length;
  const cols = matriz[0].length;
  const base = document.createElement("canvas");
  base.width = cols;
  base.height = filas;
  const bctx = base.getContext("2d");

  for (let y = 0; y < filas; y++) {
    const fila = matriz[y];
    for (let x = 0; x < cols; x++) {
      const color = paleta[fila[x]];
      if (color) {
        bctx.fillStyle = color;
        bctx.fillRect(x, y, 1, 1);
      }
    }
  }

  const scaled = document.createElement("canvas");
  scaled.width = tam;
  scaled.height = tam;
  const sctx = scaled.getContext("2d");
  sctx.imageSmoothingEnabled = false;
  sctx.drawImage(base, 0, 0, tam, tam);
  return scaled;
}

export class SpritesWeb {
  constructor(tam = 24) {
    this.tam = tam;
    this.suelos = [0, 1, 2, 3].map((v) => this._crearSuelo(v));
    this.arbol = this._crearArbol();
    this.fruta = this._crearFruta();
    this.entrada = this._crearEntrada();
    this.salidas = [this._crearSalida(0), this._crearSalida(1)];
    this.heroes = [
      this._crearHeroe({ T: "#249e38", t: "#167026", L: "#4ecc56" }), // H0 Verde Link
      this._crearHeroe({ T: "#2a80d6", t: "#18529c", L: "#5cb2fa" }), // H1 Azul Zafiro
    ];
    this.dragones = [
      [
        this._crearDragon(false, { W: "#761a62", w: "#a4307e", R: "#b01e38", r: "#7c122a", H: "#f4d476", E: "#ffec30", F: "#ff7c18" }),
        this._crearDragon(true,  { W: "#761a62", w: "#a4307e", R: "#b01e38", r: "#7c122a", H: "#f4d476", E: "#ffec30", F: "#ff7c18" }),
      ],
      [
        this._crearDragon(false, { W: "#186c74", w: "#30a8a2", R: "#2e345c", r: "#1c203e", H: "#e8e0b2", E: "#ff7024", F: "#70f4d2" }),
        this._crearDragon(true,  { W: "#186c74", w: "#30a8a2", R: "#2e345c", r: "#1c203e", H: "#e8e0b2", E: "#ff7024", F: "#70f4d2" }),
      ],
    ];
  }

  _crearSuelo(variante) {
    const pal = {
      ".": "#2e7c30",
      a: "#368836",
      b: "#266c2a",
      g: "#449a3e",
      y: "#f6e060",
      w: "#f2f6ee",
      p: "#768070",
    };
    const mapas = [
      [
        "................", "..a.............", ".......b........", "................",
        "...........a....", "....g...........", "....b...........", "................",
        "..........g.....", "..........b.....", "..b.............", "................",
        ".......a........", ".............g..", ".............b..", "................",
      ],
      [
        "................", ".....g..........", ".....b.....a....", "................",
        "..a.............", "........b.......", "............g...", "............b...",
        "................", "....a...........", ".........a......", "................",
        "..g.............", "..b.......b.....", "................", "................",
      ],
      [
        "................", ".......a........", "................", "....g...........",
        "...gyg..........", "....b...........", "...........a....", "................",
        "................", ".........g......", ".........b......", "..a.............",
        "................", ".............a..", ".....b..........", "................",
      ],
      [
        "................", "..a.............", "................", "..........w.....",
        ".........wgw....", "..........b.....", "................", "....b...........",
        "................", "................", "......pp........", "......b.........",
        "............g...", "............b...", "................", "................",
      ],
    ];
    return crearSpritePixelArt(mapas[variante], pal, this.tam);
  }

  _crearArbol() {
    return crearSpritePixelArt(
      [
        ".....DDDDDD.....", "...DDLLLLGGDD...", "..DLLHHLLLGGGD..", ".DLLHLLLLLGGGGD.",
        ".DLLLLLLGGGGGGD.", "DDLLGGGGGGGGGGDD", "DGGGGLLGGGGGGDGD", "DGGGGGGGGGGDDDDD",
        ".DGGGGGGGGDDDDD.", "..DDDDDDDDDDDD..", "...ssDddddDss...", "....ssdrBdss....",
        ".....sdrBds.....", ".....sdrBds.....", "....sddrBdds....", "...ssssssssss...",
      ],
      {
        s: "rgba(16,46,20,0.58)", D: "#144a1e", G: "#22722c", L: "#409e3e",
        H: "#6cc256", B: "#704222", d: "#4a2812", r: "#8e5830",
      },
      this.tam
    );
  }

  _crearFruta() {
    return crearSpritePixelArt(
      [
        "................", "........bb......", ".......b.ggG....", "........bG......",
        "....oooo..oooo..", "...oRRRRooRRRRo.", "..oRRhhRRRRrrro.", "..oRhhRRRRRrrro.",
        "..oRRRRRRRRrrro.", "..oRRRRRRRrrrro.", "...oRRRRrrrrro..", "...oRRRrrrrrro..",
        "....oorrrrrro...", ".....ooooooo....", "....sssssssss...", "................",
      ],
      {
        s: "rgba(18,46,20,0.5)", b: "#6a3e1a", g: "#40c044", G: "#20862a",
        o: "#7a1216", r: "#d62226", R: "#f44438", h: "#ffe4d6",
      },
      this.tam
    );
  }

  _crearEntrada() {
    return crearSpritePixelArt(
      [
        "....kkkkkkkk....", "..kkSSSSSSSSkk..", ".kSSssssssssSSk.", ".kSsBBBBBBBBsSk.",
        "kSsBBccccccBBsSk", "kSsBcwwwwwwcBsSk", "kSsBcwccccwcBsSk", "kSsBcwBwwBwcBsSk",
        "kSsBcwBwwBwcBsSk", "kSsBcwccccwcBsSk", "kSsBcwwwwwwcBsSk", "kSsBBccccccBBsSk",
        "kSsBBBBBBBBBBsSk", "kSSssssssssssSSk", "kSSSSSSSSSSSSSSk", "kkkkkkkkkkkkkkkk",
      ],
      { k: "#2a303e", S: "#7c8698", s: "#525c6e", B: "#2060d4", c: "#4cb6fc", w: "#ccf4ff" },
      this.tam
    );
  }

  _crearSalida(fase) {
    return crearSpritePixelArt(
      [
        "....kkkkkkkk....", "..kkYYYYYYYYkk..", ".kYYggggggggYYk.", ".kYgGGGGGGGGgYk.",
        "kYgGGccccccGGgYk", "kYgGcwwwwwwcGgYk", "kYgGcwYYYYwcGgYk", "kYgGcwYwwYwcGgYk",
        "kYgGcwYwwYwcGgYk", "kYgGcwwYYwwcGgYk", "kYgGcwYYYYwcGgYk", "kYgGGccccccGGgYk",
        "kYgGGGGGGGGGGgYk", "kYYggggggggggYYk", "kYYYYYYYYYYYYYYk", "kkkkkkkkkkkkkkkk",
      ],
      {
        k: "#482e0e", G: "#d4981c", g: "#986212", Y: "#fcce30",
        c: fase === 0 ? "#ffd634" : "#fff6b2",
        w: fase === 0 ? "#fffcd6" : "#ffe884",
      },
      this.tam
    );
  }

  _crearDragon(alasArriba, c) {
    const mapa = alasArriba
      ? [
          ".kk..........kk.", "kWWk..H..H..kWWk", "kWwwk.kRRk.kwwWk", "kWwwwkRRRRkwwwWk",
          ".kWwwkREERkwwWk.", "..kWkkRRRRkkWk..", "...kk.kFFk.kk...", ".....kRHHk......",
          "....kRRHHrk.....", "....kRRHHrk.....", "...krrRHHrrk....", "...k.krrrrk.k...",
          ".....k.kk.k..k..", "....kk....kk.kk.", "...ssssssssss...", "................",
        ]
      : [
          "......H..H......", "......kRRk......", ".....kRRRRk.....", ".....kREERk.....",
          "..kk.kRRRRk.kk..", ".kWWkkRFFRkkWWk.", "kWwwwkRHHrkwwwWk", "kWwwwkRHHrkwwwWk",
          "kWWwwkRHHrkwwWWk", ".kkWkkrrrrkkWkk.", "...k.krrrrk.k...", ".....krrrrk..k..",
          ".....k.kk.k..kk.", "....kk....kk....", "...ssssssssss...", "................",
        ];
    return crearSpritePixelArt(
      mapa,
      { k: "#240c1c", s: "rgba(18,40,20,0.48)", ...c },
      this.tam
    );
  }

  _crearHeroe(t) {
    return crearSpritePixelArt(
      [
        "......kkkk......", "....kkLLLLkk....", "...kLLTTTTTTk...", "..kLTTTTTTTTTk..",
        "..kHHHHHHHHHHk..", "...kHPHPPPHPHk..", "...kPPEPPPEPPk..", "...kHPPPPPPHkS..",
        "..kkTTTTTTTTkSk.", ".kUGkTBBBBTkGSk.", ".kUUkTGBGGTkGk..", ".kUGkTTTTTTk....",
        "..kk.kttttk.....", ".....kBkkBk.....", "....kBBkkBBk....", "....ssssssss....",
      ],
      {
        k: "#1a1618", H: "#f4cc44", P: "#fcd4a8", E: "#1c2234", B: "#7a4822",
        G: "#f4c634", S: "#dee8f2", U: "#306cd6", s: "rgba(18,44,20,0.48)", ...t,
      },
      this.tam
    );
  }

  obtenerSuelo(x, y) {
    const h = (x * 37 + y * 91) % 19;
    if (h === 0) return this.suelos[2];
    if (h === 1) return this.suelos[3];
    return this.suelos[h % 2];
  }
}
