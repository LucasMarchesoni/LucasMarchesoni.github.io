"""Testes da página num navegador de verdade.

Rode antes `playwright install chromium`, ou aponte CHROMIUM para um já instalado.
Os dados são amostras fixas, para que os testes não dependam do conteúdo atual do site.
"""

import functools
import json
import os
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
RAIZ = Path(__file__).resolve().parent.parent
AMOSTRAS = RAIZ / "tests/amostras"
PROJETOS = json.loads((AMOSTRAS / "projetos.json").read_text("utf-8"))
POSTS = json.loads((AMOSTRAS / "posts_iniciais.json").read_text("utf-8"))
PADRAO = {"projetos": PROJETOS, "posts": POSTS, "linkedin": [],
          "meta": {"atualizado": "2026-12-30T12:00:00+00:00"}}


class Silencioso(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def site():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=RAIZ))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}/"
    servidor.shutdown()


@pytest.fixture(scope="module")
def navegador():
    with sync_api.sync_playwright() as p:
        chromium = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        yield chromium
        chromium.close()


def responder(conteudo):
    return lambda rota: rota.fulfill(status=404 if conteudo is None else 200,
                                     body=json.dumps(conteudo), content_type="application/json")


@pytest.fixture
def abrir(site, navegador):
    contextos = []

    def _abrir(largura=1280, dados=None, **opcoes):
        """`dados` troca o conteúdo de um JSON: {"posts": [...]}; None derruba o arquivo."""
        contexto = navegador.new_context(viewport={"width": largura, "height": 800},
                                         reduced_motion="reduce", **opcoes)
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.externos = []

        def externo(rota):
            pagina.externos.append(rota.request.url)
            rota.abort()
        pagina.route(lambda url: not url.startswith(site), externo)
        for nome, conteudo in {**PADRAO, **(dados or {})}.items():
            pagina.route(f"**/data/{nome}.json", responder(conteudo))
        pagina.route("**/assets/dashboards/*",
                     lambda rota: rota.fulfill(path=RAIZ / "assets/icone-180.png"))
        pagina.goto(site, wait_until="load")
        return pagina
    yield _abrir
    for contexto in contextos:
        contexto.close()


def analise(i):
    return {**PROJETOS[-1], "nome": f"Análise {i}", "destaque": False}


def test_projetos_e_posts_vem_dos_json(abrir):
    pagina = abrir()
    expect(pagina.locator(".cart h3")).to_have_text([p["nome"] for p in PROJETOS if p["destaque"]])
    expect(pagina.locator("#outros b")).to_have_text([p["nome"] for p in PROJETOS if not p["destaque"]])
    expect(pagina.locator("#lista h3")).to_have_text([p["titulo"] for p in POSTS])


@pytest.mark.parametrize("largura", [360, 768, 1280])
def test_sem_rolagem_lateral(abrir, largura):
    pagina = abrir(largura, {"linkedin": [
        {"titulo": "Um título", "texto": "Texto", "url": "https://l.com/1", "data": "2026-12-01"}]})
    expect(pagina.locator(".cart")).not_to_have_count(0)
    sobra = "document.documentElement.scrollWidth - innerWidth"
    assert pagina.evaluate(sobra) <= 0
    pagina.locator(".capa").first.click()
    expect(pagina.locator("#janela")).to_be_visible()
    assert pagina.evaluate(sobra) <= 0
    assert pagina.evaluate("janela.scrollWidth - janela.clientWidth") <= 0


def test_navegador_nao_chama_github_nem_medium(abrir):
    pagina = abrir()
    expect(pagina.locator(".post")).not_to_have_count(0)
    assert not [u for u in pagina.externos if not u.startswith("https://fonts.googleapis.com/")]


def test_janela_do_dashboard(abrir):
    pagina = abrir()
    projeto = next(p for p in PROJETOS if p["destaque"] and p["imagem"])
    capa = pagina.get_by_role("button", name=f"Ver print do dashboard: {projeto['nome']}")
    janela = pagina.get_by_role("dialog", name=projeto["nome"])

    capa.focus()
    pagina.keyboard.press("Enter")
    expect(janela).to_be_visible()
    expect(janela).to_contain_text(projeto["texto"])
    expect(janela.get_by_role("link", name="Código")).to_have_attribute("href", projeto["codigo"])
    expect(janela.get_by_role("link", name="Dashboard")).to_have_attribute("href", projeto["dashboard"])
    expect(janela.locator("img")).to_have_js_property("complete", True)
    assert janela.locator("img").evaluate("i => i.naturalWidth") > 0

    pagina.keyboard.press("Escape")
    expect(janela).to_be_hidden()
    expect(capa).to_be_focused()
    capa.click()
    janela.get_by_role("button", name="Fechar").click()
    expect(janela).to_be_hidden()
    capa.click()
    pagina.mouse.click(5, 5)
    expect(janela).to_be_hidden()


def test_capa_sem_imagem_nao_e_clicavel(abrir):
    pagina = abrir()
    com_print = [p for p in PROJETOS if p["destaque"] and p["imagem"]]
    expect(pagina.locator(".cart")).to_have_count(6)
    expect(pagina.locator(".capa")).to_have_count(len(com_print))


def test_ver_todas_so_acima_de_doze(abrir):
    base = [p for p in PROJETOS if p["destaque"]]
    pagina = abrir(dados={"projetos": base + [analise(i) for i in range(12)]})
    expect(pagina.locator("#outros a")).to_have_count(12)
    expect(pagina.get_by_role("button", name=re.compile("Ver todas"))).to_have_count(0)

    pagina = abrir(dados={"projetos": base + [analise(i) for i in range(15)]})
    expect(pagina.locator("#outros a")).to_have_count(12)
    pagina.get_by_role("button", name="Ver todas as 15 análises").click()
    expect(pagina.locator("#outros a")).to_have_count(15)
    expect(pagina.locator("#outros a").nth(12)).to_be_focused()
    expect(pagina.get_by_role("button", name=re.compile("Ver todas"))).to_have_count(0)


def test_linkedin_vazio_nao_aparece(abrir):
    pagina = abrir(dados={"linkedin": []})
    expect(pagina.locator(".post")).not_to_have_count(0)
    expect(pagina.locator("#linkedin")).to_be_hidden()


def test_linkedin_mostra_os_tres_mais_recentes(abrir):
    pagina = abrir(dados={"linkedin": [
        {"titulo": f"P{m}", "texto": "t", "url": f"https://l.com/{m}", "data": f"2026-0{m}-01"}
        for m in (2, 5, 1, 4)]})
    expect(pagina.locator("#linkedin h3")).to_have_text(["P5", "P4", "P2"])
    expect(pagina.locator("#linkedin time").first).to_have_text("mai 2026")


def test_data_no_rodape(abrir):
    pagina = abrir(dados={"meta": {"atualizado": "2027-01-10T01:00:00+00:00"}})
    expect(pagina.locator("footer")).to_contain_text("Dados atualizados em 09/01/2027.")


@pytest.mark.parametrize("conteudo", [None, []])
def test_falha_mostra_link_para_o_perfil(abrir, conteudo):
    pagina = abrir(dados={"projetos": conteudo, "posts": conteudo, "meta": None, "linkedin": None})
    expect(pagina.locator("#projetos .falha a")).to_have_attribute(
        "href", "https://github.com/LucasMarchesoni")
    expect(pagina.locator("#posts .falha a")).to_have_attribute(
        "href", "https://medium.com/@lucasmarchesoni620")
    expect(pagina.locator("#mais")).to_have_count(0)
    expect(pagina.locator("#linkedin")).to_be_hidden()


def test_conteudo_externo_e_texto(abrir):
    ruim = "<script>window.invadido=1</script><img src=x onerror='window.invadido=1'>"
    projeto = {**PROJETOS[0], "nome": ruim, "texto": ruim, "tec": ruim,
               "codigo": "javascript:window.invadido=1", "dashboard": "http://x.y", "imagem": "https://x.y/a.png"}
    pagina = abrir(dados={"projetos": [projeto], "posts": [
        {**POSTS[0], "titulo": ruim, "url": "javascript:window.invadido=1"}]})
    expect(pagina.locator(".cart h3")).to_have_text(ruim)
    expect(pagina.locator("#lista h3")).to_have_text(ruim)
    assert pagina.evaluate("window.invadido") is None
    assert pagina.locator(".cart a[href], #lista a[href], .capa").count() == 0


@pytest.mark.parametrize("modo", ["toque", "mouse", "teclado"])
def test_minijogo(abrir, modo):
    pagina = abrir(390, has_touch=True)
    if modo == "toque":
        pagina.locator("#jogo").tap()
    elif modo == "mouse":
        pagina.locator("#esq").click()
    else:
        pagina.locator("#dir").focus()
        pagina.keyboard.press("Enter")
    expect(pagina.locator("#placar")).to_contain_text(re.compile(r"[01] de 1$"))
