"""Sistema de identificação e autenticação biométrica facial - APS PIVC.

Execute:  python main.py
"""
import csv
import sys
import time
from datetime import datetime

import banco
import config
from autenticacao import decidir
from captura import ErroCaptura, coletar_faces
from dados_mma import DADOS
from reconhecimento import DetectorFacial, ErroRosto, Reconhecedor


# --------------------------------------------------------------------------
# Utilidades de entrada/saída
# --------------------------------------------------------------------------
def linha(texto="", char="="):
    print(char * 60 if not texto else f"{char * 3} {texto} {char * (55 - len(texto))}")


def ler_texto(msg, obrigatorio=True):
    while True:
        valor = input(msg).strip()
        if valor or not obrigatorio:
            return valor
        print("  Campo obrigatório.")


def ler_inteiro(msg, minimo, maximo):
    while True:
        try:
            valor = int(input(msg).strip())
            if minimo <= valor <= maximo:
                return valor
        except ValueError:
            pass
        print(f"  Digite um número entre {minimo} e {maximo}.")


def confirmar(msg):
    return input(f"{msg} [s/N]: ").strip().lower() in ("s", "sim")


def tabela(colunas, linhas):
    textos = [[str(c) for c in l] for l in linhas]
    larguras = [max(len(str(c)), *(len(l[i]) for l in textos)) if textos else len(str(c))
                for i, c in enumerate(colunas)]
    fmt = "  " + " | ".join(f"{{:<{w}}}" for w in larguras)
    print(fmt.format(*colunas))
    print("  " + "-+-".join("-" * w for w in larguras))
    for l in textos:
        print(fmt.format(*l))


def escolher_fonte(permitir_unica_imagem=True):
    print("\nFonte da imagem:")
    print("  1) Webcam")
    if permitir_unica_imagem:
        print("  2) Arquivo de imagem")
    print("  3) Arquivo de vídeo")
    print("  4) Pasta com imagens")
    while True:
        op = ler_inteiro("Escolha: ", 1, 4)
        if op == 2 and not permitir_unica_imagem:
            print("  Para cadastro use webcam, vídeo ou pasta (são necessárias várias amostras).")
            continue
        break
    if op == 1:
        return ("webcam", config.CAMERA_INDICE)
    caminho = ler_texto("Caminho: ").strip("\"'")
    return ({2: "imagem", 3: "video", 4: "pasta"}[op], caminho)


# --------------------------------------------------------------------------
# Sistema
# --------------------------------------------------------------------------
class Sistema:
    def __init__(self):
        banco.inicializar()
        self.detector = DetectorFacial()
        self.reconhecedor = Reconhecedor()
        self.falhas = 0
        self.bloqueado_ate = 0.0
        self.recarregar()

    def recarregar(self):
        self.reconhecedor.treinar(banco.carregar_amostras())

    # ---- autenticação -------------------------------------------------------
    def autenticar(self, titulo="Autenticação facial"):
        """Executa a autenticação e devolve o usuário (dict) ou None."""
        restante = self.bloqueado_ate - time.time()
        if restante > 0:
            print(f"\n  Acesso temporariamente bloqueado. Aguarde {restante:.0f}s.")
            return None
        if not self.reconhecedor.treinado:
            print("\n  Nenhum usuário cadastrado. Cadastre o Ministro pelo menu Administração.")
            return None

        if not banco.limiar_calibrado():
            print("\n  Aviso: limiar de reconhecimento ainda não calibrado (Administração > Calibrar).")
        fonte = escolher_fonte()
        print("\n  Capturando imagem... olhe para a câmera." if fonte[0] == "webcam" else "\n  Processando...")
        try:
            faces = coletar_faces(self.detector, fonte, config.AMOSTRAS_AUTENTICACAO, titulo)
        except (ErroCaptura, ErroRosto) as e:
            print(f"\n  ✗ {e}")
            banco.registrar_log("LOGIN", "FALHA_CAPTURA", detalhe=str(e))
            return None

        res = decidir(self.reconhecedor, faces, banco.obter_limiar())
        if res.concedido:
            usuario = banco.obter_usuario(res.usuario_id)
            self.falhas = 0
            banco.registrar_log("LOGIN", "CONCEDIDO", usuario, res.distancia, res.motivo)
            print(f"\n  ✓ Acesso concedido: {usuario['nome']} ({config.NIVEIS[usuario['nivel']]})")
            return usuario

        self.falhas += 1
        banco.registrar_log("LOGIN", "NEGADO", None, res.distancia, res.motivo)
        print(f"\n  ✗ Acesso negado. {res.motivo}")
        if self.falhas >= config.MAX_TENTATIVAS:
            self.bloqueado_ate = time.time() + config.BLOQUEIO_SEGUNDOS
            self.falhas = 0
            banco.registrar_log("LOGIN", "BLOQUEIO", detalhe=f"{config.MAX_TENTATIVAS} falhas seguidas")
            print(f"  Muitas tentativas falhas: bloqueado por {config.BLOQUEIO_SEGUNDOS}s.")
        else:
            print(f"  Tentativas restantes antes do bloqueio: {config.MAX_TENTATIVAS - self.falhas}")
        return None

    # ---- área do usuário ----------------------------------------------------
    def area_usuario(self, usuario):
        while True:
            linha(f"Olá, {usuario['nome']}")
            print(f"  {config.NIVEIS[usuario['nivel']]}")
            print("  1) Consultar informações de Nível 1 (público)")
            print("  2) Consultar informações de Nível 2 (diretores)")
            print("  3) Consultar informações de Nível 3 (ministro)")
            print("  0) Encerrar sessão")
            op = ler_inteiro("Escolha: ", 0, 3)
            if op == 0:
                banco.registrar_log("LOGOUT", "OK", usuario)
                return
            if usuario["nivel"] < op:
                print(f"\n  ✗ Acesso negado: o Nível {op} exige permissão superior.")
                banco.registrar_log(f"CONSULTA_N{op}", "NEGADO", usuario,
                                    detalhe=f"nível do usuário: {usuario['nivel']}")
                continue
            banco.registrar_log(f"CONSULTA_N{op}", "CONCEDIDO", usuario)
            dados = DADOS[op]
            print(f"\n  {dados['titulo']}")
            print("  (dados fictícios, apenas para fins acadêmicos)\n")
            tabela(dados["colunas"], dados["linhas"])
            input("\n  Enter para continuar...")

    # ---- administração ------------------------------------------------------
    def administracao(self):
        if not banco.existe_nivel(3):
            linha("Primeiro acesso")
            print("  Nenhum Ministro cadastrado. O primeiro cadastro será o do Ministro (Nível 3).")
            self.cadastrar(primeiro=True)
            return
        print("\n  A administração exige autenticação do Ministro (Nível 3).")
        usuario = self.autenticar("Autenticação - Administração")
        if usuario is None:
            return
        if usuario["nivel"] != 3:
            print("\n  ✗ Apenas o Ministro (Nível 3) pode acessar a administração.")
            banco.registrar_log("ADMIN", "NEGADO", usuario, detalhe="nível insuficiente")
            return
        banco.registrar_log("ADMIN", "CONCEDIDO", usuario)
        while True:
            linha("Administração")
            print("  1) Cadastrar usuário")
            print("  2) Listar usuários")
            print("  3) Remover usuário")
            print("  4) Relatório de acessos")
            print("  5) Exportar log (CSV)")
            print("  6) Calibrar limiar de reconhecimento")
            print("  0) Voltar")
            op = ler_inteiro("Escolha: ", 0, 6)
            if op == 0:
                return
            {1: self.cadastrar, 2: self.listar, 3: lambda: self.remover(usuario),
             4: self.relatorio, 5: self.exportar_csv, 6: self.calibrar}[op]()

    def cadastrar(self, primeiro=False):
        nome = ler_texto("Nome completo: ")
        cargo = ler_texto("Cargo/função: ")
        if primeiro:
            nivel = 3
        else:
            nivel = ler_inteiro("Nível de acesso (1=público, 2=diretor): ", 1, 2)
        fonte = escolher_fonte(permitir_unica_imagem=False)
        print("\n  Capturando amostras... mova levemente a cabeça." if fonte[0] == "webcam" else "\n  Processando...")
        try:
            faces = coletar_faces(self.detector, fonte, config.AMOSTRAS_CADASTRO, "Cadastro facial")
            if len(faces) < config.MIN_AMOSTRAS_CADASTRO:
                raise ErroRosto(f"Amostras insuficientes ({len(faces)}); mínimo {config.MIN_AMOSTRAS_CADASTRO}.")
            if self.reconhecedor.treinado:       # impede o mesmo rosto cadastrado duas vezes
                res = decidir(self.reconhecedor, faces, banco.obter_limiar())
                if res.concedido:
                    existente = banco.obter_usuario(res.usuario_id)
                    raise ErroRosto(f"Este rosto já está cadastrado como '{existente['nome']}'.")
            uid = banco.criar_usuario(nome, cargo, nivel, faces)
        except (ErroCaptura, ErroRosto, ValueError) as e:
            print(f"\n  ✗ Cadastro não realizado: {e}")
            return
        self.recarregar()
        banco.registrar_log("CADASTRO", "OK", banco.obter_usuario(uid), detalhe=f"{len(faces)} amostras")
        print(f"\n  ✓ '{nome}' cadastrado ({config.NIVEIS[nivel]}) com {len(faces)} amostras.")

    def listar(self):
        usuarios = banco.listar_usuarios()
        print()
        if not usuarios:
            print("  Nenhum usuário cadastrado.")
            return
        tabela(["ID", "Nome", "Cargo", "Nível", "Amostras", "Cadastro"],
               [[u["id"], u["nome"], u["cargo"], u["nivel"], u["amostras"], u["criado_em"]] for u in usuarios])

    def remover(self, admin):
        self.listar()
        uid = ler_inteiro("\nID do usuário a remover (0 cancela): ", 0, 10 ** 9)
        if uid == 0:
            return
        alvo = banco.obter_usuario(uid)
        if alvo is None:
            print("  ✗ Usuário não encontrado.")
        elif alvo["nivel"] == 3:
            print("  ✗ O Ministro não pode ser removido.")
        elif confirmar(f"  Remover '{alvo['nome']}'?"):
            banco.remover_usuario(uid)
            banco.registrar_log("REMOCAO", "OK", alvo, detalhe=f"removido por {admin['nome']}")
            self.recarregar()
            print("  ✓ Usuário removido.")

    def relatorio(self):
        logs = banco.listar_logs()
        print(f"\n  Total de eventos registrados: {len(logs)}\n")
        resumo = banco.resumo_logs()
        if resumo:
            tabela(["Usuário", "Evento", "Resultado", "Total"],
                   [[r["usuario"], r["evento"], r["resultado"], r["total"]] for r in resumo])
        print("\n  Últimos 15 eventos:")
        tabela(["Data/hora", "Evento", "Usuário", "Resultado", "Dist."],
               [[l["data_hora"], l["evento"], l["usuario_nome"] or "-", l["resultado"],
                 f"{l['distancia']:.3f}" if l["distancia"] is not None else "-"] for l in logs[:15]])

    def exportar_csv(self):
        logs = banco.listar_logs()
        if not logs:
            print("\n  Nenhum evento para exportar.")
            return
        config.RELATORIOS_DIR.mkdir(parents=True, exist_ok=True)
        caminho = config.RELATORIOS_DIR / f"log_{datetime.now():%Y%m%d_%H%M%S}.csv"
        with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(logs[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(logs)
        print(f"\n  ✓ Log exportado em: {caminho}")

    def calibrar(self):
        r = self.reconhecedor.calibrar()
        print(f"\n  Comparações genuínas: {r['genuinas']} | impostoras: {r['impostoras']}")
        if "limiar_sugerido" not in r:
            print("  Amostras insuficientes para calibrar (use mais amostras por usuário).")
            return
        print(f"  Distância genuína (percentil 95): {r['genuina_p95']:.3f}")
        if "impostora_p05" in r:
            print(f"  Distância impostora (percentil 5): {r['impostora_p05']:.3f}")
            if r["sobreposicao"]:
                print("  ⚠ As distâncias se sobrepõem: melhore a iluminação/amostras antes de confiar.")
        else:
            print("  (Só há um usuário: o limiar foi estimado sem comparações impostoras.)")
        print(f"  Limiar atual: {banco.obter_limiar():.3f} | sugerido: {r['limiar_sugerido']:.3f}")
        if confirmar("  Aplicar o limiar sugerido?"):
            banco.salvar_limiar(round(r["limiar_sugerido"], 4))
            banco.registrar_log("CALIBRACAO", "OK", detalhe=f"limiar={r['limiar_sugerido']:.4f}")
            print("  ✓ Limiar atualizado.")


# --------------------------------------------------------------------------
def main():
    try:
        sistema = Sistema()
    except RuntimeError as e:
        sys.exit(f"Erro de inicialização: {e}")
    while True:
        try:
            linha("SISTEMA DE AUTENTICAÇÃO BIOMÉTRICA - MMA")
            print("  1) Acessar o sistema (autenticação facial)")
            print("  2) Administração")
            print("  0) Sair")
            op = ler_inteiro("Escolha: ", 0, 2)
            if op == 0:
                print("Até logo!")
                return
            if op == 1:
                usuario = sistema.autenticar()
                if usuario:
                    sistema.area_usuario(usuario)
            else:
                sistema.administracao()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrado pelo usuário.")
            return
        except Exception as e:  # rede de segurança: nunca derrubar o programa na demonstração
            print(f"\n  Erro inesperado: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
