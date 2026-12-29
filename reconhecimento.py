"""Detecção de rosto, extração de características (LBP) e classificação."""
from pathlib import Path

import cv2
import numpy as np

import config


class ErroRosto(Exception):
    """Problema com o(s) rosto(s) encontrado(s) na imagem."""


# --------------------------------------------------------------------------
# Detecção e pré-processamento
# --------------------------------------------------------------------------
class DetectorFacial:
    def __init__(self):
        if not hasattr(cv2, "CascadeClassifier"):
            raise RuntimeError(
                "Esta versão do OpenCV não possui CascadeClassifier. "
                "Instale a versão 4.x:  pip install \"opencv-python<5\""
            )
        self._cascata = self._carregar_cascata()
        self._clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))

    @staticmethod
    def _carregar_cascata():
        candidatos = []
        if hasattr(cv2, "data"):
            candidatos.append(Path(cv2.data.haarcascades) / config.CASCATA)
        candidatos.append(config.MODELOS_DIR / config.CASCATA)
        candidatos.append(config.MODELOS_DIR / config.CASCATA_RESERVA)
        for caminho in candidatos:
            if caminho.is_file():
                cascata = cv2.CascadeClassifier(str(caminho))
                if not cascata.empty():
                    return cascata
        raise RuntimeError(
            "Nenhum classificador de rosto encontrado. Coloque "
            f"'{config.CASCATA}' na pasta 'modelos/'."
        )

    @staticmethod
    def _cinza(quadro):
        return cv2.cvtColor(quadro, cv2.COLOR_BGR2GRAY) if quadro.ndim == 3 else quadro

    def detectar(self, quadro):
        """Retorna lista de caixas (x, y, w, h)."""
        cinza = self._cinza(quadro)
        faces = self._cascata.detectMultiScale(
            cv2.equalizeHist(cinza), scaleFactor=1.1, minNeighbors=5,
            minSize=config.TAMANHO_MIN_FACE)
        return [tuple(int(v) for v in f) for f in faces]

    def preparar(self, quadro, caixa):
        """Recorta o rosto, converte para cinza, redimensiona e aplica CLAHE."""
        x, y, w, h = caixa
        recorte = self._cinza(quadro)[y:y + h, x:x + w]
        recorte = cv2.resize(recorte, config.TAMANHO_FACE, interpolation=cv2.INTER_AREA)
        return self._clahe.apply(recorte)

    def extrair_unica(self, quadro):
        """Exige exatamente um rosto; devolve (face_normalizada, caixa)."""
        caixas = self.detectar(quadro)
        if not caixas:
            raise ErroRosto("Nenhum rosto detectado na imagem.")
        if len(caixas) > 1:
            raise ErroRosto("Mais de um rosto detectado; apenas uma pessoa por vez.")
        return self.preparar(quadro, caixas[0]), caixas[0]


# --------------------------------------------------------------------------
# LBP uniforme (implementação própria, com NumPy)
# --------------------------------------------------------------------------
def _tabela_uniforme():
    tabela = np.zeros(256, dtype=np.uint8)
    proximo = 0
    for valor in range(256):
        bits = [(valor >> i) & 1 for i in range(8)]
        transicoes = sum(bits[i] != bits[(i + 1) % 8] for i in range(8))
        if transicoes <= 2:
            tabela[valor] = proximo
            proximo += 1
        else:
            tabela[valor] = config.N_BINS - 1
    return tabela


_TABELA = _tabela_uniforme()


def calcular_lbp(face):
    """Imagem LBP (raio 1, 8 vizinhos) mapeada para 59 padrões uniformes."""
    img = face.astype(np.int16)
    centro = img[1:-1, 1:-1]
    vizinhos = [img[0:-2, 0:-2], img[0:-2, 1:-1], img[0:-2, 2:], img[1:-1, 2:],
                img[2:, 2:], img[2:, 1:-1], img[2:, 0:-2], img[1:-1, 0:-2]]
    codigo = np.zeros(centro.shape, dtype=np.uint8)
    for i, viz in enumerate(vizinhos):
        codigo |= (viz >= centro).astype(np.uint8) << i
    return _TABELA[codigo]


def extrair_caracteristicas(face):
    """Histogramas LBP normalizados por célula -> matriz (células, bins)."""
    lbp = calcular_lbp(face)
    linhas, colunas = config.GRADE
    hist = np.empty((linhas * colunas, config.N_BINS), dtype=np.float32)
    k = 0
    for faixa in np.array_split(lbp, linhas, axis=0):
        for bloco in np.array_split(faixa, colunas, axis=1):
            h = np.bincount(bloco.ravel(), minlength=config.N_BINS).astype(np.float32)
            hist[k] = h / h.sum()
            k += 1
    return hist


def distancia_chi2(a, b):
    """Qui-quadrado médio entre histogramas (0 = idênticos, 1 = totalmente distintos)."""
    num = (a - b) ** 2
    den = a + b + 1e-10
    return 0.5 * (num / den).sum(axis=-1).mean(axis=-1)


# --------------------------------------------------------------------------
# Classificador (vizinho mais próximo)
# --------------------------------------------------------------------------
class Reconhecedor:
    def __init__(self):
        self._modelos = {}   # id_usuario -> array (n_amostras, células, bins)

    @property
    def treinado(self):
        return bool(self._modelos)

    def treinar(self, amostras_por_usuario):
        self._modelos = {
            uid: np.stack([extrair_caracteristicas(f) for f in faces])
            for uid, faces in amostras_por_usuario.items() if faces
        }

    def identificar(self, face):
        """Devolve (id_usuario_mais_proximo, distancia)."""
        if not self._modelos:
            raise RuntimeError("Nenhum usuário cadastrado.")
        caract = extrair_caracteristicas(face)
        melhor_id, melhor_d = None, float("inf")
        for uid, matriz in self._modelos.items():
            d = float(distancia_chi2(caract, matriz).min())
            if d < melhor_d:
                melhor_id, melhor_d = uid, d
        return melhor_id, melhor_d

    def calibrar(self):
        """Estima distâncias genuínas/impostoras e sugere um limiar."""
        genuinas, impostoras = [], []
        ids = list(self._modelos)
        for uid in ids:
            m = self._modelos[uid]
            for i in range(len(m)):
                outros = [j for j in range(len(m)) if abs(i - j) > 2]  # ignora quadros vizinhos
                if outros:
                    genuinas.append(float(distancia_chi2(m[i], m[outros]).min()))
            for outro in ids:
                if outro != uid:
                    for i in range(len(m)):
                        impostoras.append(float(distancia_chi2(m[i], self._modelos[outro]).min()))
        resultado = {"genuinas": len(genuinas), "impostoras": len(impostoras)}
        if not genuinas:
            return resultado
        g95 = float(np.percentile(genuinas, 95))
        resultado["genuina_p95"] = g95
        if impostoras:
            i05 = float(np.percentile(impostoras, 5))
            resultado["impostora_p05"] = i05
            resultado["sobreposicao"] = g95 >= i05
            resultado["limiar_sugerido"] = (g95 + i05) / 2
        else:
            resultado["limiar_sugerido"] = g95 * 1.2
        return resultado
