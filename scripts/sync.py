"""Sincroniza os projetos do GitHub e os posts do Medium com os JSON que o site lê.

Uso:  python scripts/sync.py               as duas fontes
      python scripts/sync.py --so-github
      python scripts/sync.py --so-medium   útil quando o Medium recusa o GitHub Actions

O que é escrito à mão em data/curadoria.json sempre vence o que vem de fora.
Se uma fonte falhar, os dados dela ficam como estão e o script termina bem.
"""

import argparse
import base64
import io
import json
import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit

import feedparser
import requests
from PIL import Image
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USUARIO = "LucasMarchesoni"
REPOS_DO_SITE = {"lucasmarchesoni.github.io", "site-lucas-marchesoni"}
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
FEED = "https://medium.com/feed/@lucasmarchesoni620"
HORARIO_DE_BRASILIA = timezone(timedelta(hours=-3))
CAPA_POR_TAG = {"futebol": "xg", "nfl": "nfl"}  # a primeira que combinar vence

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


# ---------- Medium ----------

class TextoDoArtigo(HTMLParser):
    """Junta o texto dos parágrafos, sem títulos, legendas nem o link "Continue reading"."""

    def __init__(self):
        super().__init__()
        self.partes, self.dentro = [], False

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.dentro = "medium-feed-link" not in (dict(attrs).get("class") or "")
        elif tag == "br" and self.dentro:
            self.partes.append(" ")

    def handle_endtag(self, tag):
        if tag == "p":
            self.dentro = False
            self.partes.append(" ")

    def handle_data(self, data):
        if self.dentro:
            self.partes.append(data)


def comeco_do_artigo(html):
    leitor = TextoDoArtigo()
    leitor.feed(html)
    leitor.close()
    return encurtar(" ".join("".join(leitor.partes).split()))


def id_do_post(url):
    """O ID é o trecho hexadecimal no fim do endereço."""
    achado = re.search(r"(?:^|[-/])([0-9a-f]{8,16})/?$", urlsplit(url).path)
    return achado.group(1) if achado else None


def sem_source(url):
    partes = urlsplit(url)
    resto = [(c, v) for c, v in parse_qsl(partes.query, keep_blank_values=True) if c != "source"]
    return partes._replace(query=urlencode(resto), fragment="").geturl()


def capa_das_tags(tags):
    minusculas = {tag.lower() for tag in tags}
    return next((capa for tag, capa in CAPA_POR_TAG.items() if tag in minusculas), CAPA_PADRAO)


def ler_feed(sessao):
    try:
        resposta = sessao.get(FEED, timeout=ESPERA,
                              headers={"User-Agent": "portfolio-sync/1.0 (feed reader)"})
    except requests.RequestException as erro:
        raise FalhaNaFonte(f"Medium não respondeu: {erro}") from erro
    if resposta.status_code != 200:
        raise FalhaNaFonte(f"Medium respondeu {resposta.status_code}")
    itens = feedparser.parse(resposta.content).entries
    if not itens:
        raise FalhaNaFonte("Medium devolveu um feed sem artigos")
    return itens


def montar_post(item):
    """Devolve o post, ou None se faltar o essencial."""
    url = sem_source(item.get("link", ""))
    chave = id_do_post(url)
    publicado = item.get("published_parsed")
    titulo = " ".join(item.get("title", "").split())
    if not (url.startswith("https://") and chave and publicado and titulo):
        log.warning("Medium: artigo ignorado, sem link, data ou título válido (%s)", titulo or url)
        return None
    data = datetime(*publicado[:6], tzinfo=timezone.utc).astimezone(HORARIO_DE_BRASILIA)
    # Em ordem alfabética, para que uma troca de ordem no feed não vire mudança nos dados.
    tags = sorted(tag["term"] for tag in item.get("tags", []) if tag.get("term"))
    corpo = item["content"][0]["value"] if item.get("content") else item.get("summary", "")
    return {"id": chave, "titulo": titulo, "url": url, "data": data.date().isoformat(),
            "tags": tags, "texto": comeco_do_artigo(corpo), "arte": capa_das_tags(tags)}


def sincronizar_medium(sessao, curadoria, raiz):
    """Junta o feed ao posts.json. O feed só traz os recentes, então nada é apagado."""
    arquivo = raiz / "data/posts.json"
    posts = {p["id"]: p for p in ler_json(arquivo, [])}
    novos = [post for item in ler_feed(sessao) if (post := montar_post(item))]
    if not novos:
        raise FalhaNaFonte("Medium não devolveu nenhum artigo válido")
    posts.update({p["id"]: p for p in novos})
    for chave, escolhas in curadoria.get("posts", {}).items():
        if chave in posts:
            campos = {c: v for c, v in escolhas.items() if c in ("titulo", "texto", "arte") and v}
            posts[chave] = {**posts[chave], **campos}
    gravar_json(arquivo, sorted(posts.values(), key=lambda p: p["data"], reverse=True))
    log.info("Medium: %d no feed, %d no site", len(novos), len(posts))


# ---------- resultado ----------

def fotografia(raiz):
    """Conteúdo de tudo que a sincronização gera, menos o meta.json."""
    arquivos = [raiz / "data/projetos.json", raiz / "data/posts.json",
                *(raiz / "assets/dashboards").glob("*")]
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


def executar(raiz, fontes, agora=None):
    """`fontes` liga o nome de cada fonte à função que a sincroniza."""
    # Um erro de digitação na curadoria deve parar o script, e não passar em silêncio.
    curadoria = ler_json(raiz / "data/curadoria.json", {})
    antes = fotografia(raiz)
    estados = {}
    for nome, sincronizar in fontes.items():
        try:
            sincronizar(curadoria, raiz)
            estados[nome] = "ok"
        except FalhaNaFonte as erro:
            log.warning("%s. Os dados atuais foram mantidos.", erro)
            estados[nome] = "falhou"
    atualizar_meta(raiz, estados, fotografia(raiz) != antes, agora or datetime.now(timezone.utc))
    return estados


def fontes_padrao(sessao, token=None):
    github = GitHub(sessao, token)
    return {
        "github": lambda curadoria, raiz: sincronizar_github(github, curadoria, raiz),
        "medium": lambda curadoria, raiz: sincronizar_medium(sessao, curadoria, raiz),
    }


def main():
    opcoes = argparse.ArgumentParser(description="Atualiza os dados do site.")
    grupo = opcoes.add_mutually_exclusive_group()
    grupo.add_argument("--so-github", dest="so", action="store_const", const="github")
    grupo.add_argument("--so-medium", dest="so", action="store_const", const="medium")
    so = opcoes.parse_args().so
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    fontes = fontes_padrao(criar_sessao(), os.environ.get("GITHUB_TOKEN"))
    executar(Path(__file__).resolve().parent.parent, {so: fontes[so]} if so else fontes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
