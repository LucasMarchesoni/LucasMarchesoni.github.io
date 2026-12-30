import base64
import io
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import pytest
import requests
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import sync  # noqa: E402

AMOSTRAS = RAIZ / "tests/amostras"
HOJE = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
COM_DASHBOARD = {
    "mercado_livre_etl_ofertas", "premier_league", "brasileirao_analysis",
    "marketing_dashboard", "stack_overflow_developer_survey", "Alugueis_DVDs_Loja",
    "Acidentes_Rodovias_Inglesas",
}


def png(largura=1600, altura=900):
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), "#1c6b45").save(saida, "PNG")
    return saida.getvalue()


class Resposta:
    def __init__(self, status=200, dados=None, content=b""):
        self.status_code, self.dados, self.content = status, dados, content

    def json(self):
        return self.dados

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class SessaoFalsa:
    """Responde como o GitHub, a partir das respostas salvas em tests/amostras."""

    def __init__(self):
        self.repos = json.loads((AMOSTRAS / "repositorios.json").read_text(encoding="utf-8"))
        self.readmes = {a.stem: a.read_text(encoding="utf-8")
                        for a in (AMOSTRAS / "readmes").glob("*.md")}
        self.imagem = png()
        self.erro = {}  # trecho da URL -> status
        self.pedidos = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.pedidos.append((url, headers or {}))
        for trecho, status in self.erro.items():
            if trecho in url:
                return Resposta(status)
        if url.endswith("/repos"):
            inicio = (params["page"] - 1) * 100
            return Resposta(dados=self.repos[inicio:inicio + 100])
        if url.endswith("/readme"):
            texto = self.readmes.get(url.split("/")[-2])
            if texto is None:
                return Resposta(404)
            return Resposta(dados={"content": base64.encodebytes(texto.encode()).decode()})
        return Resposta(content=self.imagem)

    def novo(self, nome, readme=None, **campos):
        self.repos.append({"name": nome, "private": False, "fork": False, "archived": False,
                           "default_branch": "main", "language": "Python", "topics": [],
                           "description": None, "pushed_at": "2027-01-01T00:00:00Z",
                           "html_url": f"https://github.com/LucasMarchesoni/{nome}", **campos})
        if readme is not None:
            self.readmes[nome] = readme


@pytest.fixture
def raiz(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(RAIZ / "data/curadoria.json", tmp_path / "data")
    return tmp_path


@pytest.fixture
def sessao():
    return SessaoFalsa()


def rodar(raiz, sessao, agora=HOJE, token=None):
    fontes = sync.fontes_padrao(sessao, token)
    return sync.executar(raiz, {"github": fontes["github"]}, agora)


def projetos(raiz):
    return {p["repo"]: p for p in json.loads((raiz / "data/projetos.json").read_text("utf-8"))}


def meta(raiz):
    return json.loads((raiz / "data/meta.json").read_text("utf-8"))


def tudo(raiz):
    return {a: a.read_bytes() for a in raiz.rglob("*") if a.is_file()}


# ---------- critérios de aceite ----------

def test_destaques_na_ordem_e_doze_analises(raiz, sessao):
    rodar(raiz, sessao)
    lista = list(projetos(raiz).values())
    curadoria = json.loads((raiz / "data/curadoria.json").read_text("utf-8"))
    assert [p["repo"] for p in lista if p["destaque"]] == curadoria["destaques"]
    outros = [p["atualizado"] for p in lista if not p["destaque"]]
    assert len(outros) == 12
    assert outros == sorted(outros, reverse=True)


def test_ocultos_nao_aparecem(raiz, sessao):
    rodar(raiz, sessao)
    assert not {"gen_db", "sports_stats"} & projetos(raiz).keys()


def test_sete_projetos_com_dashboard(raiz, sessao):
    rodar(raiz, sessao)
    lista = projetos(raiz)
    assert {r for r, p in lista.items() if p["dashboard"]} == COM_DASHBOARD
    assert {r for r, p in lista.items() if p["imagem"]} == (
        COM_DASHBOARD - {"mercado_livre_etl_ofertas"})  # o README dele não tem print


def test_segunda_execucao_nao_muda_nada(raiz, sessao):
    rodar(raiz, sessao)
    antes = tudo(raiz)
    rodar(raiz, sessao, HOJE + timedelta(days=1))
    assert tudo(raiz) == antes


def test_repositorio_novo_aparece_e_some_ao_ocultar(raiz, sessao):
    sessao.novo("meu-projeto_novo", "# Oi\n\nUm **teste**.")
    rodar(raiz, sessao)
    novo = projetos(raiz)["meu-projeto_novo"]
    assert (novo["nome"], novo["texto"], novo["tec"], novo["arte"], novo["destaque"]) == (
        "meu projeto novo", "Um teste.", "Python", "barras", False)

    arquivo = raiz / "data/curadoria.json"
    curadoria = json.loads(arquivo.read_text("utf-8"))
    curadoria["ocultar"].append("meu-projeto_novo")
    arquivo.write_text(json.dumps(curadoria), "utf-8")
    rodar(raiz, sessao)
    assert "meu-projeto_novo" not in projetos(raiz)


# ---------- quem entra ----------

@pytest.mark.parametrize("campos", [{"fork": True}, {"archived": True}, {"private": True}])
def test_fork_arquivado_e_privado_ficam_fora(raiz, sessao, campos):
    sessao.novo("fora", "# x\n\ntexto", **campos)
    rodar(raiz, sessao)
    assert "fora" not in projetos(raiz)


@pytest.mark.parametrize("nome", ["LucasMarchesoni.github.io", "site-lucas-marchesoni"])
def test_repositorio_do_site_fica_fora(raiz, sessao, nome):
    sessao.novo(nome, "# x\n\ntexto")
    rodar(raiz, sessao)
    assert nome not in projetos(raiz)


@pytest.mark.parametrize("readme", [None, "  \n"])
def test_novo_sem_readme_fica_fora_com_aviso(raiz, sessao, caplog, readme):
    sessao.novo("vazio", readme)
    rodar(raiz, sessao)
    assert "vazio" not in projetos(raiz)
    assert "vazio: sem README" in caplog.text


def test_curado_sem_readme_aparece(raiz, sessao):
    rodar(raiz, sessao)
    assert "historico-meios-de-pagamento-brasil" in projetos(raiz)


def test_paginacao(raiz, sessao):
    for i in range(100):
        sessao.novo(f"extra{i}", "# x\n\ntexto")
    rodar(raiz, sessao)
    assert len(projetos(raiz)) == 118


# ---------- campos ----------

def test_descricao_e_topicos_vencem_o_readme(raiz, sessao):
    sessao.novo("a", "# x\n\ndo readme", description="da descrição", topics=["sql", "dbt"])
    rodar(raiz, sessao)
    assert (projetos(raiz)["a"]["texto"], projetos(raiz)["a"]["tec"]) == ("da descrição", "sql, dbt")


@pytest.mark.parametrize("readme, esperado", [
    ("# T\n\n![Logo](/a.png)\n\nVeja **[o site](https://x.y)** e `isto`.", "Veja o site e isto."),
    ("Título\n===\nTexto logo abaixo.", "Texto logo abaixo."),
    ("<h1>T</h1>\n\n- item\n\n```\ncodigo\n```\n\nUsa minha_tabela _aqui_.", "T"),
    ("# T\n\n- item\n\n```\ncodigo\n```\n\nUsa minha_tabela _aqui_.", "Usa minha_tabela aqui."),
    ("# Só título", ""),
])
def test_primeiro_paragrafo(readme, esperado):
    assert sync.primeiro_paragrafo(readme) == esperado


def test_encurtar_nao_corta_palavra():
    texto = "palavra " * 40
    curto = sync.encurtar(texto.strip())
    assert len(curto) <= 160 and curto.endswith("palavra…")


# ---------- imagens ----------

@pytest.mark.parametrize("caminho, final", [
    ("/assets/x.png", "assets/x.png"),
    ("figures/assets/x.png", "figures/assets/x.png"),
    ("./assets/Distribuição x.png", "assets/Distribui%C3%A7%C3%A3o%20x.png"),
    ("assets/Distribui%C3%A7%C3%A3o.png", "assets/Distribui%C3%A7%C3%A3o.png"),
])
def test_url_da_imagem(caminho, final):
    assert sync.url_da_imagem(caminho, "r", "main") == (
        f"https://raw.githubusercontent.com/LucasMarchesoni/r/main/{final}")


@pytest.mark.parametrize("caminho", ["http://x.y/dash.png", "javascript://dash", "../dash.png", "//x/dash.png"])
def test_url_da_imagem_recusada(caminho):
    assert sync.url_da_imagem(caminho, "r", "main") is None


def test_imagem_escolhida_pelo_nome_do_arquivo():
    readme = '![Dashboard](/a/logo.png) <img width="9" src="/a/dash1.png"> ![x](/a/overview.png "t")'
    assert sync.achar_imagem(readme) == "/a/dash1.png"
    assert sync.achar_imagem('![x](/a/overview.png "t")') == "/a/overview.png"
    assert sync.achar_imagem("![x](/dashboards/logo.png)") is None


def test_largura_limitada(raiz, sessao):
    rodar(raiz, sessao)
    with Image.open(raiz / "assets/dashboards/premier_league.png") as imagem:
        assert imagem.size == (1280, 720)


def test_imagem_com_erro_mantem_a_anterior(raiz, sessao):
    rodar(raiz, sessao)
    antes = tudo(raiz)
    sessao.erro["raw.githubusercontent.com"] = 500
    rodar(raiz, sessao)
    assert tudo(raiz) == antes


def test_arquivo_que_nao_e_imagem(raiz, sessao):
    sessao.imagem = b"<html>"
    rodar(raiz, sessao)
    assert all(p["imagem"] is None for p in projetos(raiz).values())


def test_imagem_sem_uso_e_removida(raiz, sessao):
    rodar(raiz, sessao)
    sessao.readmes["premier_league"] = "# x\n\nsem imagem"
    rodar(raiz, sessao)
    assert not (raiz / "assets/dashboards/premier_league.png").exists()


def test_token_vai_so_para_a_api(raiz, sessao):
    rodar(raiz, sessao, token="segredo")
    com = {unquote(u).split("/")[2] for u, h in sessao.pedidos if "Authorization" in h}
    assert com == {"api.github.com"}


# ---------- falhas e meta.json ----------

@pytest.mark.parametrize("trecho, status", [
    ("/repos", 500), ("/repos", 403), ("/repos", 404), ("premier_league/readme", 403)])
def test_falha_mantem_os_projetos(raiz, sessao, trecho, status):
    rodar(raiz, sessao)
    antes = (raiz / "data/projetos.json").read_bytes()
    sessao.erro[trecho] = status
    assert rodar(raiz, sessao, HOJE + timedelta(days=2)) == {"github": "falhou"}
    assert (raiz / "data/projetos.json").read_bytes() == antes
    assert meta(raiz)["atualizado"] == HOJE.isoformat()
    assert meta(raiz)["fontes"] == {"github": "falhou"}


def test_zero_repositorios_e_falha(raiz, sessao):
    rodar(raiz, sessao)
    antes = projetos(raiz)
    sessao.repos = []
    assert rodar(raiz, sessao) == {"github": "falhou"}
    assert projetos(raiz) == antes


def test_meta_renova_depois_de_trinta_dias(raiz, sessao):
    rodar(raiz, sessao)
    rodar(raiz, sessao, HOJE + timedelta(days=29))
    assert meta(raiz)["verificado"] == HOJE.isoformat()
    rodar(raiz, sessao, HOJE + timedelta(days=30))
    assert meta(raiz)["verificado"] == (HOJE + timedelta(days=30)).isoformat()


def test_curadoria_invalida_para_o_script(raiz, sessao):
    (raiz / "data/curadoria.json").write_text("{", "utf-8")
    with pytest.raises(json.JSONDecodeError):
        rodar(raiz, sessao)
