# Site de Lucas Marchesoni

Portfólio de dados em estilo jogo de futebol 16-bit. Os projetos vêm do GitHub e os posts vêm do Medium: publicar um repositório ou um artigo basta para ele aparecer no site em até 24 horas.

```
API do GitHub ─┐
               ├─> scripts/sync.py ─> data/*.json ─> index.html ─> GitHub Pages
Feed do Medium ┘         ▲
              data/curadoria.json (editado à mão)
```

- **Página:** HTML, CSS e JavaScript puros, sem framework nem build.
- **ETL:** Python, executado todo dia pelo GitHub Actions.
- **Dados:** JSON versionado. Se uma fonte falhar, o site continua com os dados anteriores.

## Como mudar o conteúdo

Edite os arquivos pelo próprio GitHub. O site é publicado de novo a cada mudança na `main`, mas o que vem de `curadoria.json` só entra na próxima sincronização. Para não esperar, abra **Actions > Site > Run workflow**.

| Quero | Onde |
|---|---|
| Incluir um projeto | Crie um repositório público com README |
| Esconder um projeto | `ocultar`, em `data/curadoria.json` |
| Escolher os destaques e a ordem | `destaques`, em `data/curadoria.json` |
| Mudar nome, texto, tecnologias ou capa | `projetos` ou `posts`, em `data/curadoria.json` |
| Incluir um post do LinkedIn | `data/linkedin.json` |

O link do dashboard é o primeiro `https://app.powerbi.com/view?r=...` do README do projeto. O print é a primeira imagem do README com `dash`, `overview`, `partidas` ou `indicadores` no nome do arquivo.

Capas disponíveis: `carrinho`, `moeda`, `bola`, `taca`, `codigo`, `disco`, `luva`, `xg`, `barras` e `nfl`.

Cada item de `data/linkedin.json` tem este formato, e o site mostra os três mais recentes:

```json
[
  { "titulo": "Título", "texto": "Resumo", "url": "https://www.linkedin.com/...", "data": "2027-01-15" }
]
```

## Rodar no computador

Requer Python 3.12 ou mais recente.

```bash
pip install -r requirements-dev.txt
playwright install chromium
python -m pytest
python scripts/sync.py
python -m http.server
```

O site abre em `http://localhost:8000`. Se o Medium recusar os acessos do GitHub Actions, rode `python scripts/sync.py --so-medium` e envie a mudança em `data/`.
