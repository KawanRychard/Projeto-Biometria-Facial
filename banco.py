"""Persistência em SQLite: usuários, amostras faciais, log de acessos e configuração."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import cv2
import numpy as np

import config


@contextmanager
def _sessao():
    config.DADOS_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.BANCO_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def inicializar():
    with _sessao() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE COLLATE NOCASE,
                cargo TEXT NOT NULL,
                nivel INTEGER NOT NULL CHECK (nivel BETWEEN 1 AND 3),
                criado_em TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS amostras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                imagem BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_hora TEXT NOT NULL,
                evento TEXT NOT NULL,
                usuario_id INTEGER,
                usuario_nome TEXT,
                resultado TEXT NOT NULL,
                distancia REAL,
                detalhe TEXT
            );
            CREATE TABLE IF NOT EXISTS configuracao (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            );
        """)


# --- usuários ---------------------------------------------------------------
def criar_usuario(nome, cargo, nivel, faces):
    """Grava usuário e suas amostras. Levanta ValueError se o nome já existir."""
    agora = datetime.now().isoformat(timespec="seconds")
    try:
        with _sessao() as con:
            cur = con.execute(
                "INSERT INTO usuarios (nome, cargo, nivel, criado_em) VALUES (?, ?, ?, ?)",
                (nome, cargo, nivel, agora))
            uid = cur.lastrowid
            con.executemany(
                "INSERT INTO amostras (usuario_id, imagem) VALUES (?, ?)",
                [(uid, cv2.imencode(".png", f)[1].tobytes()) for f in faces])
            return uid
    except sqlite3.IntegrityError:
        raise ValueError(f"Já existe um usuário chamado '{nome}'.")


def listar_usuarios():
    with _sessao() as con:
        return [dict(r) for r in con.execute(
            "SELECT u.id, u.nome, u.cargo, u.nivel, u.criado_em, "
            "(SELECT COUNT(*) FROM amostras a WHERE a.usuario_id = u.id) AS amostras "
            "FROM usuarios u ORDER BY u.nivel DESC, u.nome")]


def obter_usuario(uid):
    with _sessao() as con:
        r = con.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
        return dict(r) if r else None


def remover_usuario(uid):
    with _sessao() as con:
        con.execute("DELETE FROM usuarios WHERE id = ?", (uid,))


def existe_nivel(nivel):
    with _sessao() as con:
        return con.execute("SELECT COUNT(*) FROM usuarios WHERE nivel = ?", (nivel,)).fetchone()[0] > 0


def carregar_amostras():
    """Devolve {id_usuario: [faces em escala de cinza]} na ordem de gravação."""
    dados = {}
    with _sessao() as con:
        for r in con.execute("SELECT usuario_id, imagem FROM amostras ORDER BY id"):
            img = cv2.imdecode(np.frombuffer(r["imagem"], np.uint8), cv2.IMREAD_GRAYSCALE)
            dados.setdefault(r["usuario_id"], []).append(img)
    return dados


# --- log de acessos ---------------------------------------------------------
def registrar_log(evento, resultado, usuario=None, distancia=None, detalhe=""):
    with _sessao() as con:
        con.execute(
            "INSERT INTO logs (data_hora, evento, usuario_id, usuario_nome, resultado, distancia, detalhe) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), evento,
             usuario["id"] if usuario else None, usuario["nome"] if usuario else None,
             resultado, distancia, detalhe))


def listar_logs(limite=None):
    sql = "SELECT * FROM logs ORDER BY id DESC"
    if limite:
        sql += f" LIMIT {int(limite)}"
    with _sessao() as con:
        return [dict(r) for r in con.execute(sql)]


def resumo_logs():
    with _sessao() as con:
        return [dict(r) for r in con.execute(
            "SELECT COALESCE(usuario_nome, '(não identificado)') AS usuario, evento, resultado, "
            "COUNT(*) AS total FROM logs GROUP BY usuario, evento, resultado ORDER BY usuario, evento")]


# --- configuração -----------------------------------------------------------
def obter_limiar():
    with _sessao() as con:
        r = con.execute("SELECT valor FROM configuracao WHERE chave = 'limiar'").fetchone()
    return float(r["valor"]) if r else config.LIMIAR_PADRAO


def limiar_calibrado():
    with _sessao() as con:
        return con.execute("SELECT 1 FROM configuracao WHERE chave = 'limiar'").fetchone() is not None


def salvar_limiar(valor):
    with _sessao() as con:
        con.execute("INSERT INTO configuracao (chave, valor) VALUES ('limiar', ?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", (str(valor),))
