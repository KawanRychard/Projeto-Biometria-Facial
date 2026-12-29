"""Configurações gerais do sistema de autenticação biométrica facial."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DADOS_DIR = BASE_DIR / "dados"
BANCO_PATH = DADOS_DIR / "biometria.db"
RELATORIOS_DIR = DADOS_DIR / "relatorios"
MODELOS_DIR = BASE_DIR / "modelos"

# --- Detecção e pré-processamento ---
CASCATA = "haarcascade_frontalface_default.xml"
CASCATA_RESERVA = "lbpcascade_frontalface_opencv.xml"  # em modelos/
TAMANHO_MIN_FACE = (80, 80)
TAMANHO_FACE = (120, 120)

# --- Descritor LBP (Local Binary Patterns) ---
GRADE = (6, 6)          # a face é dividida em 6x6 células
N_BINS = 59             # LBP uniforme: 58 padrões uniformes + 1 "outros"

# --- Captura ---
CAMERA_INDICE = 0
AMOSTRAS_CADASTRO = 20
MIN_AMOSTRAS_CADASTRO = 5
AMOSTRAS_AUTENTICACAO = 10
INTERVALO_AMOSTRAS = 0.35      # segundos entre amostras (webcam)
TEMPO_MAX_CAPTURA = 30         # segundos

# --- Decisão ---
# Distância qui-quadrado média entre histogramas LBP. Quanto MENOR, mais parecido.
# Valor inicial CONSERVADOR (prefere negar a aceitar um impostor). Calibre com rostos
# reais pelo menu Administração > Calibrar limiar (ideal: 2 ou mais usuários cadastrados).
LIMIAR_PADRAO = 0.12
PROPORCAO_VOTOS = 0.6          # fração mínima de quadros que devem concordar

# --- Segurança ---
MAX_TENTATIVAS = 3
BLOQUEIO_SEGUNDOS = 30

NIVEIS = {
    1: "Nível 1 - Público",
    2: "Nível 2 - Diretor de divisão",
    3: "Nível 3 - Ministro do Meio Ambiente",
}
