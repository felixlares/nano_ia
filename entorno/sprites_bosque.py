import pygame


def _dibujar_pixel_art(matriz, paleta, tamano_celda):
    """Convierte una matriz de caracteres 16x16 en una Surface escalada con estética pixel-art nítida."""
    filas = len(matriz)
    cols = len(matriz[0])
    base = pygame.Surface((cols, filas), pygame.SRCALPHA)
    for y, fila in enumerate(matriz):
        for x, ch in enumerate(fila):
            color = paleta.get(ch)
            if color is not None:
                base.set_at((x, y), color)
    return pygame.transform.scale(base, (tamano_celda, tamano_celda))


class BibliotecaSprites:
    """Genera y cachea todos los sprites 16-bit del bosque una sola vez al iniciar Pygame."""

    def __init__(self, tamano_celda=24):
        self.tam = tamano_celda
        self.suelos = [self._crear_suelo(i) for i in range(4)]
        self.sombra_zona = self._crear_overlay_sombra()
        self.arbol = self._crear_arbol()
        self.fruta = self._crear_fruta()
        self.entrada = self._crear_portal_entrada()
        self.salidas = [self._crear_portal_salida(fase=0), self._crear_portal_salida(fase=1)]
        # Dragón b0: Carmesí/Púrpura; Dragón b1: Obsidiana/Esmeralda
        self.paletas_dragones = [
            {
                "W": (118, 26, 98),
                "w": (164, 48, 126),
                "R": (176, 30, 56),
                "r": (124, 18, 42),
                "H": (244, 212, 118),
                "E": (255, 236, 48),
                "F": (255, 124, 24),
            },
            {
                "W": (24, 108, 116),
                "w": (48, 168, 162),
                "R": (46, 52, 92),
                "r": (28, 32, 62),
                "H": (232, 224, 178),
                "E": (255, 112, 36),
                "F": (112, 244, 210),
            },
        ]
        self.dragones_por_id = [
            [self._crear_dragon(False, p), self._crear_dragon(True, p)]
            for p in self.paletas_dragones
        ]
        self.dragones = self.dragones_por_id[0]
        # Agente 0: túnica verde clásica; Agente 1: túnica azul zafiro; extras: roja / morada
        self.paletas_heroes = [
            {"T": (36, 158, 56), "t": (22, 112, 38), "L": (78, 204, 86)},    # Verde bosque
            {"T": (42, 128, 214), "t": (24, 82, 156), "L": (92, 178, 250)},  # Azul zafiro
            {"T": (205, 52, 52), "t": (145, 28, 28), "L": (242, 102, 92)},   # Rojo rubí
            {"T": (152, 76, 198), "t": (104, 42, 146), "L": (196, 128, 236)}, # Amatista
        ]
        self.heroes = [self._crear_heroe(p) for p in self.paletas_heroes]
        self.corazon = self._crear_corazon()

    def _crear_suelo(self, variante):
        paleta = {
            ".": (46, 124, 48),
            "a": (54, 136, 54),
            "b": (38, 108, 42),
            "g": (68, 154, 62),
            "y": (246, 224, 96),
            "w": (242, 246, 238),
            "p": (118, 128, 112),
        }
        if variante == 0:
            mapa = [
                "................",
                "..a.............",
                ".......b........",
                "................",
                "...........a....",
                "....g...........",
                "....b...........",
                "................",
                "..........g.....",
                "..........b.....",
                "..b.............",
                "................",
                ".......a........",
                ".............g..",
                ".............b..",
                "................",
            ]
        elif variante == 1:
            mapa = [
                "................",
                ".....g..........",
                ".....b.....a....",
                "................",
                "..a.............",
                "........b.......",
                "............g...",
                "............b...",
                "................",
                "....a...........",
                ".........a......",
                "................",
                "..g.............",
                "..b.......b.....",
                "................",
                "................",
            ]
        elif variante == 2:
            # Florecita silvestre amarilla
            mapa = [
                "................",
                ".......a........",
                "................",
                "....g...........",
                "...gyg..........",
                "....b...........",
                "...........a....",
                "................",
                "................",
                ".........g......",
                ".........b......",
                "..a.............",
                "................",
                ".............a..",
                ".....b..........",
                "................",
            ]
        else:
            # Florecita blanca y piedrita
            mapa = [
                "................",
                "..a.............",
                "................",
                "..........w.....",
                ".........wgw....",
                "..........b.....",
                "................",
                "....b...........",
                "................",
                "................",
                "......pp........",
                "......b.........",
                "............g...",
                "............b...",
                "................",
                "................",
            ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_overlay_sombra(self):
        surf = pygame.Surface((self.tam, self.tam), pygame.SRCALPHA)
        surf.fill((12, 42, 22, 85))
        pygame.draw.rect(surf, (46, 168, 92, 95), surf.get_rect(), 1)
        return surf

    def _crear_arbol(self):
        paleta = {
            ".": None,
            "s": (16, 46, 20, 145),   # Sombra en el suelo
            "D": (20, 74, 30),        # Copa oscura
            "G": (34, 114, 44),       # Copa media
            "L": (64, 158, 62),       # Copa iluminada
            "H": (108, 194, 86),      # Brillo solar hojas
            "B": (112, 66, 34),       # Tronco medio
            "d": (74, 40, 18),        # Tronco sombra
            "r": (142, 88, 48),       # Tronco luz
        }
        mapa = [
            ".....DDDDDD.....",
            "...DDLLLLGGDD...",
            "..DLLHHLLLGGGD..",
            ".DLLHLLLLLGGGGD.",
            ".DLLLLLLGGGGGGD.",
            "DDLLGGGGGGGGGGDD",
            "DGGGGLLGGGGGGDGD",
            "DGGGGGGGGGGDDDDD",
            ".DGGGGGGGGDDDDD.",
            "..DDDDDDDDDDDD..",
            "...ssDddddDss...",
            "....ssdrBdss....",
            ".....sdrBds.....",
            ".....sdrBds.....",
            "....sddrBdds....",
            "...ssssssssss...",
        ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_fruta(self):
        paleta = {
            ".": None,
            "s": (18, 46, 20, 125),
            "b": (106, 62, 26),       # Tallito
            "g": (64, 192, 68),       # Hoja clara
            "G": (32, 134, 42),       # Hoja oscura
            "o": (122, 18, 22),       # Contorno rojo oscuro
            "r": (214, 34, 38),       # Rojo manzana
            "R": (244, 68, 56),       # Rojo brillante
            "h": (255, 228, 214),     # Brillo especular
        }
        mapa = [
            "................",
            "........bb......",
            ".......b.ggG....",
            "........bG......",
            "....oooo..oooo..",
            "...oRRRRooRRRRo.",
            "..oRRhhRRRRrrro.",
            "..oRhhRRRRRrrro.",
            "..oRRRRRRRRrrro.",
            "..oRRRRRRRrrrro.",
            "...oRRRRrrrrro..",
            "...oRRRrrrrrro..",
            "....oorrrrrro...",
            ".....ooooooo....",
            "....sssssssss...",
            "................",
        ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_portal_entrada(self):
        paleta = {
            ".": None,
            "k": (42, 48, 62),
            "S": (124, 134, 152),
            "s": (82, 92, 110),
            "B": (32, 96, 212),
            "c": (76, 182, 252),
            "w": (204, 244, 255),
        }
        mapa = [
            "....kkkkkkkk....",
            "..kkSSSSSSSSkk..",
            ".kSSssssssssSSk.",
            ".kSsBBBBBBBBsSk.",
            "kSsBBccccccBBsSk",
            "kSsBcwwwwwwcBsSk",
            "kSsBcwccccwcBsSk",
            "kSsBcwBwwBwcBsSk",
            "kSsBcwBwwBwcBsSk",
            "kSsBcwccccwcBsSk",
            "kSsBcwwwwwwcBsSk",
            "kSsBBccccccBBsSk",
            "kSsBBBBBBBBBBsSk",
            "kSSssssssssssSSk",
            "kSSSSSSSSSSSSSSk",
            "kkkkkkkkkkkkkkkk",
        ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_portal_salida(self, fase=0):
        brillo = (255, 252, 214) if fase == 0 else (255, 232, 132)
        centro = (255, 214, 52) if fase == 0 else (255, 246, 178)
        paleta = {
            ".": None,
            "k": (72, 46, 14),
            "G": (212, 152, 28),
            "g": (152, 98, 18),
            "Y": (252, 206, 48),
            "c": centro,
            "w": brillo,
        }
        mapa = [
            "....kkkkkkkk....",
            "..kkYYYYYYYYkk..",
            ".kYYggggggggYYk.",
            ".kYgGGGGGGGGgYk.",
            "kYgGGccccccGGgYk",
            "kYgGcwwwwwwcGgYk",
            "kYgGcwYYYYwcGgYk",
            "kYgGcwYwwYwcGgYk",
            "kYgGcwYwwYwcGgYk",
            "kYgGcwwYYwwcGgYk",
            "kYgGcwYYYYwcGgYk",
            "kYgGGccccccGGgYk",
            "kYgGGGGGGGGGGgYk",
            "kYYggggggggggYYk",
            "kYYYYYYYYYYYYYYk",
            "kkkkkkkkkkkkkkkk",
        ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_dragon(self, alas_arriba=False, colores=None):
        c = colores or {
            "W": (118, 26, 98),
            "w": (164, 48, 126),
            "R": (176, 30, 56),
            "r": (124, 18, 42),
            "H": (244, 212, 118),
            "E": (255, 236, 48),
            "F": (255, 124, 24),
        }
        paleta = {
            ".": None,
            "k": (36, 12, 28),        # Contorno oscuro
            "W": c["W"],              # Ala principal
            "w": c["w"],              # Membrana ala clara
            "R": c["R"],              # Cuerpo dragón
            "r": c["r"],              # Sombra escamas
            "H": c["H"],              # Cuernos / barriga
            "E": c["E"],              # Ojos brillantes
            "F": c["F"],              # Fuego / cresta
            "s": (18, 40, 20, 120),   # Sombra suelo
        }
        if alas_arriba:
            mapa = [
                ".kk..........kk.",
                "kWWk..H..H..kWWk",
                "kWwwk.kRRk.kwwWk",
                "kWwwwkRRRRkwwwWk",
                ".kWwwkREERkwwWk.",
                "..kWkkRRRRkkWk..",
                "...kk.kFFk.kk...",
                ".....kRHHk......",
                "....kRRHHrk.....",
                "....kRRHHrk.....",
                "...krrRHHrrk....",
                "...k.krrrrk.k...",
                ".....k.kk.k..k..",
                "....kk....kk.kk.",
                "...ssssssssss...",
                "................",
            ]
        else:
            mapa = [
                "......H..H......",
                "......kRRk......",
                ".....kRRRRk.....",
                ".....kREERk.....",
                "..kk.kRRRRk.kk..",
                ".kWWkkRFFRkkWWk.",
                "kWwwwkRHHrkwwwWk",
                "kWwwwkRHHrkwwwWk",
                "kWWwwkRHHrkwwWWk",
                ".kkWkkrrrrkkWkk.",
                "...k.krrrrk.k...",
                ".....krrrrk..k..",
                ".....k.kk.k..kk.",
                "....kk....kk....",
                "...ssssssssss...",
                "................",
            ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_heroe(self, colores_tunica):
        paleta = {
            ".": None,
            "k": (26, 22, 24),        # Contorno
            "T": colores_tunica["T"], # Túnica principal
            "t": colores_tunica["t"], # Túnica sombra
            "L": colores_tunica["L"], # Gorro/túnica luz
            "H": (244, 204, 68),      # Cabello dorado
            "P": (252, 212, 168),     # Piel
            "E": (28, 34, 52),        # Ojos
            "B": (122, 72, 34),       # Cinturón / botas
            "G": (244, 198, 52),      # Hebilla / guarda espada
            "S": (222, 232, 242),     # Hoja espada plateada
            "U": (48, 108, 214),      # Escudo azul
            "s": (18, 44, 20, 120),   # Sombra suelo
        }
        mapa = [
            "......kkkk......",
            "....kkLLLLkk....",
            "...kLLTTTTTTk...",
            "..kLTTTTTTTTTk..",
            "..kHHHHHHHHHHk..",
            "...kHPHPPPHPHk..",
            "...kPPEPPPEPPk..",
            "...kHPPPPPPHkS..",
            "..kkTTTTTTTTkSk.",
            ".kUGkTBBBBTkGSk.",
            ".kUUkTGBGGTkGk..",
            ".kUGkTTTTTTk....",
            "..kk.kttttk.....",
            ".....kBkkBk.....",
            "....kBBkkBBk....",
            "....ssssssss....",
        ]
        return _dibujar_pixel_art(mapa, paleta, self.tam)

    def _crear_corazon(self):
        paleta = {
            ".": None,
            "k": (96, 12, 24),
            "r": (232, 34, 56),
            "h": (255, 174, 184),
        }
        mapa = [
            "..kkk..kkk..",
            ".krrrkkrrok.".replace("o", "r"),
            "krhrrrkrrrrk",
            "krhrrrrrrrrk",
            "krrrrrrrrrrk",
            ".krrrrrrrrk.",
            "..krrrrrrk..",
            "...krrrrk...",
            "....krrk....",
            ".....kk.....",
        ]
        return _dibujar_pixel_art(mapa, paleta, 14)

    def obtener_heroe(self, id_agente):
        return self.heroes[id_agente % len(self.heroes)]

    def obtener_dragon(self, id_bestia, frame_ala=0):
        frames = self.dragones_por_id[id_bestia % len(self.dragones_por_id)]
        return frames[frame_ala % len(frames)]

    def obtener_suelo(self, x, y):
        h = (x * 37 + y * 91) % 19
        if h == 0:
            return self.suelos[2]
        if h == 1:
            return self.suelos[3]
        return self.suelos[h % 2]
