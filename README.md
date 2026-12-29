# Sistema de Identificação e Autenticação Biométrica Facial (APS - PIVC)

Python + OpenCV. Controla o acesso a uma base (fictícia) do Ministério do Meio Ambiente
com 3 níveis de acesso, usando reconhecimento facial (detecção Haar + descritor LBP uniforme).

## Instalação no Windows 11

Instale o Python 3 e, no PowerShell, execute:

```powershell
cd "C:\Files\VSCodium Projects\aps_biometria"
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Se o PowerShell bloquear a ativação do ambiente virtual, execute os comandos sem ativá-lo:

```powershell
cd "C:\Files\VSCodium Projects\aps_biometria"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Ao usar a webcam, permita o acesso à câmera em **Configurações do Windows > Privacidade e segurança > Câmera**. Para usar uma imagem, vídeo ou pasta, informe o caminho completo quando solicitado, por exemplo `C:\Users\SeuNome\Pictures\foto.jpg`.

O programa cria o banco de dados e os relatórios dentro da pasta `dados`.

## Instalação (Linux Mint)
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt      # instala opencv-python 4.x (NÃO use o OpenCV 5)
python main.py
```
Se o `import cv2` mostrar janelas de erro, garanta que só `opencv-python` está instalado
(`pip uninstall opencv-python-headless`).

O projeto requer Python 3 e OpenCV 4.x; o `requirements.txt` limita a instalação para não usar OpenCV 5.

## Como demonstrar
1. `2) Administração` -> primeiro cadastro = **Ministro (Nível 3)**.
2. `2) Administração` -> autentica como Ministro -> cadastre um **Diretor (Nível 2)** e um **usuário público (Nível 1)**
   (use pessoas diferentes; em fotos/vídeos use a opção "Pasta" ou "Vídeo").
3. `6) Calibrar limiar` (com 2+ usuários) e aplique o valor sugerido.
4. `1) Acessar o sistema` com cada pessoa e tente abrir os níveis 1, 2 e 3.
5. Mostre: acesso negado (nível insuficiente), rosto desconhecido, bloqueio após 3 falhas,
   relatório de acessos e exportação de log em CSV.

## Estrutura
| Arquivo | Função |
|---|---|
| `main.py` | menus, login, área do usuário, administração |
| `reconhecimento.py` | detector facial, pré-processamento, LBP, classificador, calibração |
| `captura.py` | aquisição: webcam, imagem, pasta de imagens, vídeo |
| `autenticacao.py` | regra de decisão (votação entre quadros) |
| `banco.py` | SQLite: usuários, amostras, log, configuração |
| `dados_mma.py` | dados fictícios por nível |
| `testes_automaticos.py` | testes sem câmera (`python testes_automaticos.py`) |
| `modelos/` | classificador de reserva do detector de rosto |

## Limitações conhecidas
- Não há detecção de "vivacidade": uma foto impressa/na tela pode enganar o sistema.
- Sensível a iluminação e pose; cadastre e autentique em condições parecidas.
- Dados exibidos são fictícios.
