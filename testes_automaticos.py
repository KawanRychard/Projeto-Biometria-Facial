"""Testes automáticos (sem câmera) do núcleo de reconhecimento e da persistência.

Execute:  python testes_automaticos.py
Usa "rostos" sintéticos (texturas) para validar LBP, distância, decisão e banco de dados.
"""
import tempfile
from pathlib import Path

import cv2
import numpy as np

import banco
import config
from autenticacao import decidir
from reconhecimento import Reconhecedor, calcular_lbp, distancia_chi2, extrair_caracteristicas


def identidade(semente):
    """Textura suave pseudo-aleatória que faz o papel de 'rosto' de uma pessoa."""
    rng = np.random.default_rng(semente)
    base = rng.random((30, 30)).astype(np.float32)
    base = cv2.resize(base, config.TAMANHO_FACE, interpolation=cv2.INTER_CUBIC)
    base += 0.15 * rng.random(config.TAMANHO_FACE).astype(np.float32)
    return cv2.normalize(base, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)


def variacao(face, semente):
    """Mesma 'pessoa' com ruído, mudança de brilho e pequeno deslocamento."""
    rng = np.random.default_rng(semente)
    img = face.astype(np.float32) * rng.uniform(0.85, 1.15) + rng.uniform(-15, 15)
    img += rng.normal(0, 4, img.shape)
    dx, dy = rng.integers(-2, 3, 2)
    img = np.roll(img, (int(dy), int(dx)), axis=(0, 1))
    return np.clip(img, 0, 255).astype(np.uint8)


def teste_lbp():
    face = identidade(1)
    lbp = calcular_lbp(face)
    assert lbp.shape == (config.TAMANHO_FACE[0] - 2, config.TAMANHO_FACE[1] - 2)
    assert lbp.max() < config.N_BINS
    c = extrair_caracteristicas(face)
    assert c.shape == (config.GRADE[0] * config.GRADE[1], config.N_BINS)
    assert np.allclose(c.sum(axis=1), 1.0, atol=1e-4)
    assert distancia_chi2(c, c) < 1e-6
    print("OK  LBP e histogramas")


def teste_genuino_vs_impostor():
    ids = {n: identidade(n) for n in range(1, 5)}
    rec = Reconhecedor()
    rec.treinar({n: [variacao(f, 100 * n + k) for k in range(8)] for n, f in ids.items()})
    gen, imp = [], []
    for n, f in ids.items():
        for k in range(5):
            probe = variacao(f, 9000 + 10 * n + k)
            uid, d = rec.identificar(probe)
            assert uid == n, f"identidade {n} reconhecida como {uid}"
            gen.append(d)
    estranho = identidade(99)
    for k in range(5):
        imp.append(rec.identificar(variacao(estranho, 7000 + k))[1])
    print(f"OK  identificação correta | distância genuína máx={max(gen):.3f} | impostor mín={min(imp):.3f}")
    assert max(gen) < min(imp), "genuínos devem ser mais próximos que impostores"
    return rec, max(gen), min(imp), ids


def teste_decisao(rec, gen_max, imp_min, ids):
    limiar = (gen_max + imp_min) / 2
    faces = [variacao(ids[2], 5000 + k) for k in range(10)]
    r = decidir(rec, faces, limiar)
    assert r.concedido and r.usuario_id == 2, r
    estranho = identidade(123)
    r = decidir(rec, [variacao(estranho, 6000 + k) for k in range(10)], limiar)
    assert not r.concedido, r
    misto = [variacao(ids[1], 1)] * 3 + [variacao(estranho, k) for k in range(7)]
    assert not decidir(rec, misto, limiar).concedido
    assert not decidir(Reconhecedor(), faces, limiar).concedido
    print(f"OK  regra de decisão (limiar de teste = {limiar:.3f})")


def teste_calibracao(rec):
    r = rec.calibrar()
    assert "limiar_sugerido" in r and r["genuina_p95"] < r["impostora_p05"] and not r["sobreposicao"]
    print(f"OK  calibração (sugerido = {r['limiar_sugerido']:.3f})")


def teste_banco():
    with tempfile.TemporaryDirectory() as tmp:
        config.DADOS_DIR = Path(tmp)
        config.BANCO_PATH = Path(tmp) / "t.db"
        banco.inicializar()
        faces = [identidade(1), identidade(2)]
        uid = banco.criar_usuario("Ana Souza", "Ministra", 3, faces)
        assert banco.existe_nivel(3) and not banco.existe_nivel(2)
        try:
            banco.criar_usuario("ana souza", "Outro", 1, faces)
            raise AssertionError("nome duplicado deveria falhar")
        except ValueError:
            pass
        carregadas = banco.carregar_amostras()[uid]
        assert len(carregadas) == 2 and np.array_equal(carregadas[0], faces[0])
        banco.registrar_log("LOGIN", "CONCEDIDO", banco.obter_usuario(uid), 0.12, "teste")
        assert banco.listar_logs()[0]["resultado"] == "CONCEDIDO"
        assert banco.obter_limiar() == config.LIMIAR_PADRAO and not banco.limiar_calibrado()
        banco.salvar_limiar(0.25)
        assert banco.obter_limiar() == 0.25 and banco.limiar_calibrado()
        banco.remover_usuario(uid)
        assert banco.carregar_amostras() == {} and banco.listar_usuarios() == []
    print("OK  banco de dados (cadastro, duplicidade, log, limiar, remoção em cascata)")


if __name__ == "__main__":
    teste_lbp()
    rec, g, i, ids = teste_genuino_vs_impostor()
    teste_decisao(rec, g, i, ids)
    teste_calibracao(rec)
    teste_banco()
    print("\nTodos os testes passaram.")
