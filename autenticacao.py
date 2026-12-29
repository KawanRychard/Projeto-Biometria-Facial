"""Regra de decisão da autenticação (votação entre vários quadros)."""
from collections import Counter
from dataclasses import dataclass
from typing import Optional

import config


@dataclass
class Resultado:
    concedido: bool
    usuario_id: Optional[int]
    distancia: Optional[float]
    motivo: str


def decidir(reconhecedor, faces, limiar):
    """Aceita se uma fração mínima dos quadros aponta para o mesmo usuário abaixo do limiar."""
    if not reconhecedor.treinado:
        return Resultado(False, None, None, "Nenhum usuário cadastrado no sistema.")
    previsoes = [reconhecedor.identificar(f) for f in faces]
    menor = min(d for _, d in previsoes)
    aceitos = [(uid, d) for uid, d in previsoes if d <= limiar]
    if not aceitos:
        return Resultado(False, None, menor,
                         f"Rosto não reconhecido (menor distância {menor:.3f} > limiar {limiar:.3f}).")
    uid, votos = Counter(u for u, _ in aceitos).most_common(1)[0]
    if votos / len(faces) < config.PROPORCAO_VOTOS:
        return Resultado(False, None, menor,
                         f"Reconhecimento inconsistente ({votos}/{len(faces)} quadros concordam).")
    media = sum(d for u, d in aceitos if u == uid) / votos
    return Resultado(True, uid, media, f"Reconhecido em {votos}/{len(faces)} quadros.")
