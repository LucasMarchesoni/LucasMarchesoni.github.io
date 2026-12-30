import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import pytest
import requests

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import sync  # noqa: E402

AMOSTRA = RAIZ / "tests/amostras/posts_iniciais.json"
HOJE = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
XG = "a8a78a6ecc52"


def item(titulo="Novo", chave="0123456789ab", data="Sat, 02 Jan 2027 12:00:00 GMT",
         tags=(), corpo="<p>Texto do artigo.</p>", link=None):
    link = link or f"https://medium.com/@lucasmarchesoni620/novo-{chave}?source=rss-1------2"
    return (f"<item><title><![CDATA[{titulo}]]></title><link>{escape(link)}</link>"
            + "".join(f"<category><![CDATA[{t}]]></category>" for t in tags)
            + f"<pubDate>{data}</pubDate><content:encoded><![CDATA[{corpo}]]></content:encoded></item>")


def feed(*itens):
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" '
            'xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>x</title>'
            + "".join(itens) + "</channel></rss>").encode()


class Sessao:
    def __init__(self, conteudo=b"", status=200, erro=None):
        self.content, self.status_code, self.erro = conteudo, status, erro

    def get(self, url, **_):
        assert url == sync.FEED
        if self.erro:
            raise self.erro
        return self


@pytest.fixture
def raiz(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(RAIZ / "data/curadoria.json", tmp_path / "data")
    shutil.copy(AMOSTRA, tmp_path / "data/posts.json")
    return tmp_path


def rodar(raiz, sessao, agora=HOJE):
    return sync.executar(raiz, {"medium": sync.fontes_padrao(sessao)["medium"]}, agora)


def posts(raiz):
    return json.loads((raiz / "data/posts.json").read_text("utf-8"))


def test_post_novo_entra_e_os_antigos_ficam(raiz):
    assert rodar(raiz, Sessao(feed(item(tags=["dados"])))) == {"medium": "ok"}
    assert len(posts(raiz)) == 5
    assert posts(raiz)[0] == {
        "id": "0123456789ab", "titulo": "Novo",
        "url": "https://medium.com/@lucasmarchesoni620/novo-0123456789ab",
        "data": "2027-01-02", "tags": ["dados"], "texto": "Texto do artigo.", "arte": "barras"}


def test_curadoria_corrige_titulo_e_texto_cortados(raiz):
    rodar(raiz, Sessao(feed(item("Entendendo o Futebol através do xG: compreendendo…", XG,
                                 "Mon, 20 Nov 2023 12:00:00 GMT", ["futebol"]))))
    xg = [p for p in posts(raiz) if p["id"] == XG]
    assert len(posts(raiz)) == 4 and len(xg) == 1
    assert xg[0]["titulo"] == "Entendendo o Futebol através do xG"
    assert xg[0]["texto"].startswith("O que são gols esperados")
    assert xg[0]["data"] == "2023-11-20"


@pytest.mark.parametrize("tags, capa", [
    (["futebol"], "xg"), (["NFL"], "nfl"), (["nfl", "futebol"], "xg"), (["python"], "barras"), ([], "barras")])
def test_capa_sai_das_tags(raiz, tags, capa):
    rodar(raiz, Sessao(feed(item(tags=tags))))
    assert posts(raiz)[0]["arte"] == capa


def test_segunda_execucao_nao_muda_nada(raiz):
    sessao = Sessao(feed(item(), item("Outro", "abcdef012345")))
    rodar(raiz, sessao)
    antes = {a: a.read_bytes() for a in (raiz / "data").iterdir()}
    rodar(raiz, sessao, HOJE + timedelta(days=1))
    assert {a: a.read_bytes() for a in (raiz / "data").iterdir()} == antes


@pytest.mark.parametrize("sessao", [
    Sessao(status=403), Sessao(status=429), Sessao(erro=requests.ConnectionError("x")),
    Sessao(b"<html><body>Just a moment...</body></html>"), Sessao(feed()),
    Sessao(feed(item(link="http://medium.com/x-0123456789ab")))])
def test_falha_mantem_os_posts(raiz, sessao):
    antes = (raiz / "data/posts.json").read_bytes()
    assert rodar(raiz, sessao) == {"medium": "falhou"}
    assert (raiz / "data/posts.json").read_bytes() == antes


def test_falha_no_medium_nao_afeta_o_github(raiz):
    def github(curadoria, raiz):
        pass
    fontes = {"github": github, "medium": sync.fontes_padrao(Sessao(status=403))["medium"]}
    assert sync.executar(raiz, fontes, HOJE) == {"github": "ok", "medium": "falhou"}


def test_resumo_sem_html_titulo_nem_legenda():
    html = ('<h3>Título</h3><figure><img src="x"><figcaption>Legenda</figcaption></figure>'
            '<p>Gols &amp; <strong>xG</strong> <a href="x">aqui</a>.</p><p>' + "palavra " * 40 + "</p>")
    texto = sync.comeco_do_artigo(html)
    assert texto.startswith("Gols & xG aqui. palavra") and texto.endswith("palavra…")
    assert len(texto) <= 160


def test_resumo_de_artigo_fechado():
    html = ('<div><p class="medium-feed-snippet">Só o começo.</p>'
            '<p class="medium-feed-link"><a href="x">Continue reading on Medium »</a></p></div>')
    assert sync.comeco_do_artigo(html) == "Só o começo."


def test_data_no_horario_de_brasilia(raiz):
    rodar(raiz, Sessao(feed(item(data="Fri, 01 Jan 2027 01:30:00 GMT"))))
    assert posts(raiz)[0]["data"] == "2026-12-31"


@pytest.mark.parametrize("url, chave", [
    ("https://medium.com/@l/como-analisar-9a4f129c993", "9a4f129c993"),
    ("https://medium.com/p/a8a78a6ecc52", XG), ("https://medium.com/@l/sem-id", None)])
def test_id_do_post(url, chave):
    assert sync.id_do_post(url) == chave


def test_source_sai_e_o_resto_fica():
    assert sync.sem_source("https://medium.com/a-1?source=rss&x=1#f") == "https://medium.com/a-1?x=1"


def test_feed_real_com_e_sem_curadoria(raiz):
    sessao = Sessao((RAIZ / "tests/amostras/feed_medium.xml").read_bytes())
    iniciais = posts(raiz)
    rodar(raiz, sessao)
    campos = ("id", "titulo", "url", "texto", "arte")
    assert [[p[c] for c in campos] for p in posts(raiz)] == [[p[c] for c in campos] for p in iniciais]

    (raiz / "data/curadoria.json").write_text("{}", "utf-8")
    rodar(raiz, sessao)
    assert len(posts(raiz)) == 4
    assert all(40 < len(p["texto"]) <= 160 and "<" not in p["texto"] for p in posts(raiz))
    assert [p["arte"] for p in posts(raiz)] == ["xg", "xg", "barras", "nfl"]
