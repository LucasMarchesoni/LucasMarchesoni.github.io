"""Sincroniza os projetos do GitHub com os arquivos JSON que o site lê.

Uso:  python scripts/sync.py

O que é escrito à mão em data/curadoria.json sempre vence o que vem do GitHub.
Se o GitHub falhar, os dados atuais ficam como estão e o script termina bem.
"""

import base64
import io
import json
import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import requests
from PIL import Image
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USUARIO = "LucasMarchesoni"
REPOS_DO_SITE = {"lucasmarchesoni.github.io", "site-lucas-marchesoni"}
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"

ESPERA = 30  # segundos por requisição
LIMITE_TEXTO = 160
LARGURA_MAXIMA = 1280
CAPA_PADRAO = "barras"
RENOVAR_META = timedelta(days=30)
EXTENSOES = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp", "GIF": "gif"}

LINK_DASHBOARD = re.compile(r"https://app\.powerbi\.com/view\?r=[\w\-=%]+")
IMAGEM_MD = re.compile(r"!\[[^\]]*\]\(\s*<?([^)>]+?)>?(?:\s+[\"'][^)]*)?\s*\)")
IMAGEM_HTML = re.compile(r"<img[^>]*?\ssrc=[\"']([^\"']+)[\"']", re.I)
NOME_DE_DASHBOARD = re.compile(r"dash|overview|partidas|indicadores", re.I)

log = logging.getLogger("sync")


class FalhaNaFonte(Exception):
    """A fonte não respondeu como esperado: os dados atuais devem ser mantidos."""


# ---------- arquivos ----------

def ler_json(caminho, padrao):
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def gravar_se_mudou(caminho, conteudo):
    """Grava os bytes só se forem diferentes. Devolve True se gravou."""
    if caminho.exists() and caminho.read_bytes() == conteudo:
        return False
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_bytes(conteudo)
    temporario.replace(caminho)
    return True


def gravar_json(caminho, dados):
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    return gravar_se_mudou(caminho, texto.encode("utf-8"))


# ---------- texto do README ----------

def sem_markdown(texto):
    texto = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", texto)
    texto = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", texto)
    texto = re.sub(r"<[^>]+>", "", texto)
    texto = re.sub(r"\*+|`+|~~|(?<!\w)_+|_+(?!\w)", "", texto)
    return " ".join(texto.split())


def encurtar(texto, limite=LIMITE_TEXTO):
    """Corta em até `limite` caracteres, contando as reticências, sem partir palavra."""
    if len(texto) <= limite:
        return texto
    corte = texto[:limite]
    corte = corte.rsplit(" ", 1)[0] if " " in corte else corte[:-1]
    return corte.rstrip(" ,.;:-") + "…"


def primeiro_paragrafo(readme):
    readme = re.sub(r"```.*?(```|\Z)", "", readme, flags=re.S)
    readme = re.sub(r"<!--.*?-->", "", readme, flags=re.S)
    for bloco in re.split(r"\n\s*\n", readme.replace("\r\n", "\n")):
        linhas = [linha.strip() for linha in bloco.splitlines()]
        # Título sublinhado com === ou ---
        if len(linhas) > 1 and re.fullmatch(r"=+|-+", linhas[1]):
            linhas = linhas[2:]
        uteis = [x for x in linhas if not re.match(r"#|[-*+] |\d+\. |\||>|[-=*_]{3,}$", x)]
        texto = sem_markdown(" ".join(uteis))
        if texto:
            return encurtar(texto)
    return ""


def achar_dashboard(readme):
    achado = LINK_DASHBOARD.search(readme)
    return achado.group(0) if achado else None


def achar_imagem(readme):
    """Primeira imagem do README com nome de dashboard, na ordem em que aparece."""
    achados = [*IMAGEM_MD.finditer(readme), *IMAGEM_HTML.finditer(readme)]
    for achado in sorted(achados, key=lambda m: m.start()):
        caminho = achado.group(1).strip()
        if NOME_DE_DASHBOARD.search(unquote(urlsplit(caminho).path).rsplit("/", 1)[-1]):
            return caminho
    return None


def url_da_imagem(caminho, repo, branch):
    """Caminhos relativos valem a partir da raiz do repositório, na branch padrão."""
    if "://" in caminho or caminho.startswith("//"):
        return caminho if caminho.startswith("https://") else None
    caminho = unquote(caminho.split("?")[0].split("#")[0])
    partes = [p for p in caminho.split("/") if p not in ("", ".")]
    if ".." in partes:
        return None
    return f"{RAW}/{USUARIO}/{quote(repo)}/{quote(branch)}/{quote('/'.join(partes))}"


# ---------- GitHub ----------

def criar_sessao():
    sessao = requests.Session()
    tentativas = Retry(total=3, backoff_factor=1, status_forcelist=(500, 502, 503, 504),
                       raise_on_status=False)
    sessao.mount("https://", HTTPAdapter(max_retries=tentativas))
    return sessao


class GitHub:
    def __init__(self, sessao, token=None):
        self.sessao = sessao
        self.cabecalhos = {"Accept": "application/vnd.github+json",
                           "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            self.cabecalhos["Authorization"] = f"Bearer {token}"

    def _api(self, caminho, params=None):
        try:
            resposta = self.sessao.get(API + caminho, params=params,
                                       headers=self.cabecalhos, timeout=ESPERA)
        except requests.RequestException as erro:
            raise FalhaNaFonte(f"GitHub não respondeu em {caminho}: {erro}") from erro
        if resposta.status_code == 404:
            return None
        if resposta.status_code != 200:
            raise FalhaNaFonte(f"GitHub respondeu {resposta.status_code} em {caminho}")
        try:
            return resposta.json()
        except ValueError as erro:
            raise FalhaNaFonte(f"GitHub devolveu JSON inválido em {caminho}") from erro

    def repositorios(self):
        todos, pagina = [], 1
        while True:
            lote = self._api(f"/users/{USUARIO}/repos",
                             {"per_page": 100, "type": "owner", "page": pagina})
            if not isinstance(lote, list):
                raise FalhaNaFonte("GitHub não devolveu a lista de repositórios")
            todos += lote
            if len(lote) < 100:
                break
            pagina += 1
        if not todos:
            raise FalhaNaFonte("GitHub devolveu zero repositórios")
        return todos

    def readme(self, repo):
        dados = self._api(f"/repos/{USUARIO}/{quote(repo)}/readme")
        if not dados:
            return ""
        return base64.b64decode(dados.get("content") or "").decode("utf-8", "replace").strip()

    def baixar(self, url):
        """Baixa uma imagem. O token nunca vai junto: só a API precisa dele."""
        resposta = self.sessao.get(url, timeout=ESPERA)
        resposta.raise_for_status()
        return resposta.content


def preparar_imagem(conteudo):
    """Devolve (extensão, bytes), com a largura limitada a LARGURA_MAXIMA."""
    with Image.open(io.BytesIO(conteudo)) as imagem:
        formato = imagem.format
        if formato not in EXTENSOES:
            raise ValueError(f"formato {formato} não aceito")
        if imagem.width <= LARGURA_MAXIMA:
            imagem.verify()
            return EXTENSOES[formato], conteudo
        altura = max(1, round(imagem.height * LARGURA_MAXIMA / imagem.width))
        if imagem.mode == "P":
            imagem = imagem.convert("RGBA")
        menor = imagem.resize((LARGURA_MAXIMA, altura), Image.Resampling.LANCZOS)
        saida = io.BytesIO()
        opcoes = {"quality": 85} if formato in ("JPEG", "WEBP") else {}
        menor.save(saida, formato, optimize=True, **opcoes)
        return EXTENSOES[formato], saida.getvalue()


def sincronizar_imagem(github, repo, branch, caminho, anterior, raiz):
    """Salva a imagem e devolve o caminho no site. Se falhar, mantém a anterior."""
    if not caminho:
        return None
    url = url_da_imagem(caminho, repo, branch)
    try:
        if not url:
            raise ValueError("endereço não aceito")
        extensao, conteudo = preparar_imagem(github.baixar(url))
    except (requests.RequestException, OSError, SyntaxError, ValueError,
            Image.DecompressionBombError) as erro:
        log.warning("%s: imagem %s não baixou (%s)", repo, caminho, erro)
        return anterior if anterior and (raiz / anterior).exists() else None
    destino = f"assets/dashboards/{repo}.{extensao}"
    gravar_se_mudou(raiz / destino, conteudo)
    return destino


def entra_no_site(repo, ocultar):
    nome = repo["name"]
    return not (repo.get("private") or repo.get("fork") or repo.get("archived")
                or nome in ocultar or nome.lower() in REPOS_DO_SITE)


def montar_projeto(repo, readme, escolhas, destaque):
    nome = repo["name"]
    return {
        "repo": nome,
        "nome": escolhas.get("nome") or re.sub(r"[_-]+", " ", nome).strip(),
        "texto": (escolhas.get("texto") or encurtar(repo.get("description") or "")
                  or primeiro_paragrafo(readme)),
        "tec": (escolhas.get("tec") or ", ".join(repo.get("topics") or [])
                or repo.get("language") or ""),
        "arte": escolhas.get("arte") or CAPA_PADRAO,
        "dashboard": achar_dashboard(readme),
        "imagem": None,
        "codigo": repo["html_url"],
        "atualizado": repo["pushed_at"],
        "destaque": destaque,
    }


def sincronizar_github(github, curadoria, raiz):
    """Atualiza projetos.json e as imagens dos dashboards."""
    arquivo = raiz / "data/projetos.json"
    anteriores = {p["repo"]: p for p in ler_json(arquivo, [])}
    destaques = curadoria.get("destaques", [])
    escolhidos = curadoria.get("projetos", {})
    ocultar = set(curadoria.get("ocultar", []))

    projetos = []
    for repo in github.repositorios():
        nome = repo["name"]
        if not entra_no_site(repo, ocultar):
            continue
        readme = github.readme(nome)
        if not readme:
            if nome not in destaques and nome not in escolhidos:
                log.warning("%s: sem README, não aparece no site", nome)
                continue
            log.warning("%s: sem README, usando só a curadoria", nome)
        escolhas = escolhidos.get(nome, {})
        projeto = montar_projeto(repo, readme, escolhas, nome in destaques)
        projeto["imagem"] = sincronizar_imagem(
            github, nome, repo["default_branch"], achar_imagem(readme),
            anteriores.get(nome, {}).get("imagem"), raiz)
        projetos.append(projeto)

    if not projetos:
        raise FalhaNaFonte("nenhum repositório passou nos filtros")
    presentes = {p["repo"] for p in projetos}
    for nome in destaques:
        if nome not in presentes:
            log.warning("%s: está em destaques, mas não entrou no site", nome)

    projetos.sort(key=lambda p: p["repo"])
    projetos.sort(key=lambda p: p["atualizado"], reverse=True)
    projetos.sort(key=lambda p: destaques.index(p["repo"]) if p["destaque"] else len(destaques))

    gravar_json(arquivo, projetos)
    em_uso = {p["imagem"] for p in projetos}
    pasta = raiz / "assets/dashboards"
    for imagem in pasta.glob("*") if pasta.exists() else []:
        if imagem.relative_to(raiz).as_posix() not in em_uso:
            imagem.unlink()
            log.info("%s: imagem sem uso, removida", imagem.name)
    log.info("GitHub: %d projetos", len(projetos))


# ---------- resultado ----------

def fotografia(raiz):
    """Conteúdo de tudo que a sincronização gera, menos o meta.json."""
    arquivos = [raiz / "data/projetos.json", *(raiz / "assets/dashboards").glob("*")]
    return {a: a.read_bytes() for a in arquivos if a.exists()}


def atualizar_meta(raiz, estados, mudou, agora):
    """Só grava se os dados mudaram, uma fonte mudou de estado ou passaram 30 dias.

    `atualizado` é a data mostrada no rodapé e só avança quando uma fonte responde.
    """
    arquivo = raiz / "data/meta.json"
    meta = ler_json(arquivo, {})
    fontes = {**meta.get("fontes", {}), **estados}
    vencido = ("verificado" not in meta
               or agora - datetime.fromisoformat(meta["verificado"]) >= RENOVAR_META)
    if not (mudou or vencido or fontes != meta.get("fontes")):
        return False
    instante = agora.isoformat(timespec="seconds")
    respondeu = "ok" in estados.values()
    return gravar_json(arquivo, {
        "atualizado": instante if respondeu else meta.get("atualizado"),
        "verificado": instante,
        "fontes": fontes,
    })


def executar(raiz, github, agora=None):
    # Um erro de digitação na curadoria deve parar o script, e não passar em silêncio.
    curadoria = ler_json(raiz / "data/curadoria.json", {})
    antes = fotografia(raiz)
    estados = {}
    try:
        sincronizar_github(github, curadoria, raiz)
        estados["github"] = "ok"
    except FalhaNaFonte as erro:
        log.warning("%s. Os projetos atuais foram mantidos.", erro)
        estados["github"] = "falhou"
    atualizar_meta(raiz, estados, fotografia(raiz) != antes, agora or datetime.now(timezone.utc))
    return estados


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raiz = Path(__file__).resolve().parent.parent
    executar(raiz, GitHub(criar_sessao(), os.environ.get("GITHUB_TOKEN")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
