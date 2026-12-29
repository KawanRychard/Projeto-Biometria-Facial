"""Aquisição de imagens: webcam, imagem, pasta de imagens ou vídeo."""
import time
from pathlib import Path

import cv2
import numpy as np

import config
from reconhecimento import ErroRosto

EXT_IMAGEM = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


class ErroCaptura(Exception):
    """Falha ao adquirir imagens (câmera, arquivo inexistente, cancelamento...)."""


def _ler_imagem(caminho):
    # np.fromfile evita problemas de cv2.imread com acentos no caminho
    try:
        dados = np.fromfile(str(caminho), dtype=np.uint8)
    except OSError as e:
        raise ErroCaptura(f"Não foi possível abrir '{caminho}': {e.strerror}")
    quadro = cv2.imdecode(dados, cv2.IMREAD_COLOR)
    if quadro is None:
        raise ErroCaptura(f"O arquivo '{Path(caminho).name}' não é uma imagem válida.")
    return quadro


def _webcam(detector, indice, quantidade, intervalo, titulo):
    cam = cv2.VideoCapture(indice)
    if not cam.isOpened():
        raise ErroCaptura(f"Não foi possível abrir a câmera {indice}. "
                          "Verifique a conexão e as permissões de acesso.")
    faces, inicio, ultimo = [], time.time(), 0.0
    try:
        while len(faces) < quantidade:
            ok, quadro = cam.read()
            if not ok:
                raise ErroCaptura("Falha ao ler imagem da câmera.")
            if time.time() - inicio > config.TEMPO_MAX_CAPTURA:
                break
            caixas = detector.detectar(quadro)
            unico = len(caixas) == 1
            visual = quadro.copy()
            for (x, y, w, h) in caixas:
                cv2.rectangle(visual, (x, y), (x + w, y + h), (0, 200, 0) if unico else (0, 0, 255), 2)
            aviso = f"Amostras: {len(faces)}/{quantidade}  (ESC cancela)"
            if not caixas:
                aviso = "Nenhum rosto detectado"
            elif not unico:
                aviso = "Mais de um rosto na imagem"
            cv2.putText(visual, aviso, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.imshow(titulo, visual)
            if cv2.waitKey(1) & 0xFF == 27:
                raise ErroCaptura("Captura cancelada pelo usuário.")
            if unico and time.time() - ultimo >= intervalo:
                faces.append(detector.preparar(quadro, caixas[0]))
                ultimo = time.time()
    finally:
        cam.release()
        cv2.destroyAllWindows()
        cv2.waitKey(1)
    return faces


def _video(detector, caminho, quantidade):
    cap = cv2.VideoCapture(str(caminho))
    if not cap.isOpened():
        raise ErroCaptura(f"Não foi possível abrir o vídeo '{caminho}'.")
    faces, n = [], 0
    try:
        while len(faces) < quantidade:
            ok, quadro = cap.read()
            if not ok:
                break
            n += 1
            if n % 5:           # analisa 1 a cada 5 quadros
                continue
            caixas = detector.detectar(quadro)
            if len(caixas) == 1:
                faces.append(detector.preparar(quadro, caixas[0]))
    finally:
        cap.release()
    return faces


def _pasta(detector, caminho):
    arquivos = sorted(p for p in Path(caminho).iterdir() if p.suffix.lower() in EXT_IMAGEM)
    if not arquivos:
        raise ErroCaptura("A pasta não contém imagens (.jpg, .png, .bmp, .webp).")
    faces = []
    for arq in arquivos:
        try:
            face, _ = detector.extrair_unica(_ler_imagem(arq))
            faces.append(face)
        except (ErroRosto, ErroCaptura):
            print(f"  ! '{arq.name}' ignorada (sem rosto único válido).")
    return faces


def coletar_faces(detector, fonte, quantidade, titulo="Biometria facial"):
    """fonte = ('webcam', indice) | ('imagem', caminho) | ('video', caminho) | ('pasta', caminho)."""
    tipo, valor = fonte
    if tipo == "webcam":
        faces = _webcam(detector, valor, quantidade, config.INTERVALO_AMOSTRAS, titulo)
    elif tipo == "imagem":
        if not Path(valor).is_file():
            raise ErroCaptura(f"Arquivo não encontrado: {valor}")
        face, _ = detector.extrair_unica(_ler_imagem(valor))
        faces = [face]
    elif tipo == "video":
        if not Path(valor).is_file():
            raise ErroCaptura(f"Arquivo não encontrado: {valor}")
        faces = _video(detector, valor, quantidade)
    elif tipo == "pasta":
        if not Path(valor).is_dir():
            raise ErroCaptura(f"Pasta não encontrada: {valor}")
        faces = _pasta(detector, valor)
    else:
        raise ErroCaptura(f"Fonte desconhecida: {tipo}")
    if not faces:
        raise ErroRosto("Nenhum rosto válido foi capturado.")
    return faces
