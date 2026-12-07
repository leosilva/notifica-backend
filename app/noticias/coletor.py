"""
   nao sei quem vai ler isso no futuro, mas esse script é uma amalgama
   entre meu codigo e o de um agente. ta muito zoado mas ta eficaz.
"""

from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlparse

import feedparser
import requests
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import app, db
from app.noticias.models import Fonte, Noticia

RSS_FEEDS = {
    'uol': 'https://www.uol.com.br/vueland/api/?loadComponent=XmlFeedRss',
    'metropoles': 'https://metropoleonline.com.br/rss/latest-posts',
    'g1': 'https://g1.globo.com/rss/g1/',
    'cnn': 'https://admin.cnnbrasil.com.br/feed/',
}

GRADIENTES = {
    Fonte.UOL: 'linear-gradient(120deg, #5A168B 0%, #7626A8 55%, #9B59C5 100%)',
    Fonte.G1: 'linear-gradient(120deg, #B90000 0%, #E00000 55%, #F44343 100%)',
    Fonte.CNN: 'linear-gradient(120deg, #650000 0%, #B00018 50%, #F02B35 100%)',
    Fonte.METROPOLES: (
        'linear-gradient(120deg, #063B70 0%, #0879B9 55%, #21C5D8 100%)'
    ),
}

UA_NAVEGADOR = (
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
)

# Fontes onde vale buscar og:image na página da notícia quando o RSS
# não traz imagem (UOL bloqueia requisição direta e usa o leitor).
FONTES_COM_ENRIQUECIMENTO = {'uol', 'cnn'}

# Fontes onde nenhuma notícia pode ficar sem imagem.
# As demais mantêm o comportamento antigo (podem ficar sem imagem).
FONTES_COM_IMAGEM_GARANTIDA = {'uol'}

# Fontes corrigidas pelo backfill.
FONTES_BACKFILL = (Fonte.UOL, Fonte.CNN)

# Busca og:image na página da notícia quando o RSS não traz imagem.
ENRIQUECER_IMAGENS = True
TIMEOUT_ENRIQUECIMENTO = 6
ORCAMENTO_ENRIQUECIMENTO = 10.0  # segundos por feed
MAX_WORKERS_ENRIQUECIMENTO = 4

# Último recurso, usado quando o feed não tem imagem de canal.
# Preencha com a secure_url de um placeholder (ex.: Cloudinary).
IMAGEM_FALLBACK: str | None = None

TERMOS_INVALIDOS = ('qrcode', 'logo', 'icone', 'icon_', 'placeholder')

_sessao = requests.Session()
_sessao.headers.update({
    'User-Agent': UA_NAVEGADOR,
    'Accept-Language': 'pt-BR,pt;q=0.9,en;q=0.8',
})

_hosts_bloqueados: set[str] = set()


def _limpar_imagem(valor) -> str | None:
    if not valor:
        return None

    valor = str(valor).strip()

    return valor or None


def get_htmls(entry) -> list[str]:
    htmls = [c.get('value') or '' for c in entry.get('content', [])]

    if not htmls:
        resumo = entry.get('summary_detail') or {}
        htmls = [resumo.get('value') or entry.get('summary') or '']

    return [html for html in htmls if html]


def get_imagem(entry, feed: str) -> str | None:
    # 1. media:content — o UOL informa type="image/jpg" sem medium.
    for media in entry.get('media_content', []):
        tipo = (media.get('type') or '').lower()
        medium = (media.get('medium') or '').lower()

        if medium == 'image' or tipo.startswith('image/'):
            imagem = _limpar_imagem(media.get('url'))

            if imagem:
                return imagem

    # 2. media:thumbnail.
    for thumb in entry.get('media_thumbnail', []):
        imagem = _limpar_imagem(thumb.get('url'))

        if imagem:
            return imagem

    # 3. enclosure.
    for link in entry.get('links', []):
        tipo = (link.get('type') or '').lower()

        if link.get('rel') == 'enclosure' and tipo.startswith('image/'):
            imagem = _limpar_imagem(link.get('href'))

            if imagem:
                return imagem

    # 4. HTML de content:encoded / summary.
    if feed in ('uol', 'cnn'):
        seletor = 'img.fullscreen-img' if feed == 'cnn' else 'img'

        for html in get_htmls(entry):
            soup = BeautifulSoup(html, 'html.parser')
            img = soup.select_one(seletor)

            if not img:
                continue

            src = (
                img.get('src')
                or img.get('data-src')
                or img.get('data-original')
            )
            imagem = _limpar_imagem(src)

            if not imagem:
                continue

            # A CNN já usava a URL sem query string; o UOL não usa.
            return imagem.split('?')[0] if feed == 'cnn' else imagem

    return None


def _imagem_de_metadados(html: str) -> str | None:
    soup = BeautifulSoup(html, 'html.parser')

    for atributo in (
        {'property': 'og:image'},
        {'property': 'og:image:secure_url'},
        {'name': 'twitter:image'},
    ):
        meta = soup.find('meta', attrs=atributo)

        if not meta:
            continue

        imagem = _limpar_imagem(meta.get('content'))

        if imagem:
            # O UOL publica várias URLs separadas por vírgula no mesmo meta.
            return imagem.split(',')[0].strip()

    return None


def get_og_image(url: str | None) -> str | None:
    if not url:
        return None

    host = urlparse(url).netloc
    alvos = []

    # O UOL responde 403 a requisições diretas. Depois do primeiro 403
    # do host, vai direto ao leitor, para não perder tempo.
    if host not in _hosts_bloqueados:
        alvos.append((url, None))

    # O leitor devolve markdown por padrão; precisamos do HTML para ler
    # as meta tags og:image / twitter:image.
    alvos.append((f'https://r.jina.ai/{url}', {'x-respond-with': 'html'}))

    for alvo, cabecalhos in alvos:
        try:
            resposta = _sessao.get(
                alvo,
                timeout=TIMEOUT_ENRIQUECIMENTO,
                headers=cabecalhos,
            )
        except requests.RequestException:
            continue

        if resposta.status_code == 403 and alvo == url:
            _hosts_bloqueados.add(host)
            continue

        if resposta.status_code != 200:
            continue

        imagem = _imagem_de_metadados(resposta.text)

        if imagem and not any(t in imagem.lower() for t in TERMOS_INVALIDOS):
            return imagem

    return None


def get_imagem_canal(parsed_feed) -> str | None:
    return _limpar_imagem((parsed_feed.feed.get('image') or {}).get('href'))


def _titulo_da_entrada(entry, feed: str) -> str | None:
    titulo = entry.get('summary') if feed == 'uol' else entry.get('title')

    return _limpar_imagem(titulo)


def _montar_noticias(
    parsed_feed,
    nome_fonte: str,
    urls_existentes: set[str],
) -> list[dict]:
    fonte = Fonte(nome_fonte)
    pendentes = []

    for entry in parsed_feed.entries:
        link = _limpar_imagem(entry.get('link'))

        if link and link in urls_existentes:
            continue

        titulo = _titulo_da_entrada(entry, nome_fonte)

        if not titulo:
            print(f'Item ignorado por não ter título: {link}')
            continue

        if link:
            urls_existentes.add(link)

        pendentes.append({
            'titulo': titulo[:255],
            'corpo': (
                None if nome_fonte == 'uol'
                else entry.get('subtitle') or entry.get('summary')
            ),
            'imagem': get_imagem(entry, nome_fonte),
            'url': link,
            'fonte': fonte,
            'gradiente': GRADIENTES[fonte],
        })

    return pendentes


def _enriquecer(sem_imagem: list[dict]) -> None:
    alvos = [n for n in sem_imagem if n['url']]

    if not alvos:
        return

    executor = ThreadPoolExecutor(max_workers=MAX_WORKERS_ENRIQUECIMENTO)

    try:
        futuros = {
            executor.submit(get_og_image, noticia['url']): noticia
            for noticia in alvos
        }
        concluidos, pendentes = wait(
            futuros, timeout=ORCAMENTO_ENRIQUECIMENTO
        )

        for futuro in concluidos:
            try:
                futuros[futuro]['imagem'] = futuro.result()
            except Exception:
                continue

        for futuro in pendentes:
            futuro.cancel()
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _preencher_imagens(
    pendentes: list[dict],
    parsed_feed,
    nome_fonte: str,
) -> None:
    if not pendentes:
        return

    sem_imagem = [n for n in pendentes if not n['imagem']]

    if (
        sem_imagem
        and ENRIQUECER_IMAGENS
        and nome_fonte in FONTES_COM_ENRIQUECIMENTO
    ):
        _enriquecer(sem_imagem)

    if nome_fonte not in FONTES_COM_IMAGEM_GARANTIDA:
        return

    padrao = get_imagem_canal(parsed_feed) or IMAGEM_FALLBACK

    if not padrao:
        print(
            f'Sem imagem de fallback para {nome_fonte}: '
            f'{len([n for n in pendentes if not n["imagem"]])} item(ns) '
            f'ficaram sem imagem'
        )
        return

    for noticia in pendentes:
        if not noticia['imagem']:
            noticia['imagem'] = padrao


def _persistir(pendentes: list[dict]) -> int:
    inseridas = 0

    for dados in pendentes:
        db.session.add(Noticia(**dados))

        try:
            db.session.commit()
            inseridas += 1
        except IntegrityError:
            db.session.rollback()

    return inseridas


def collect():
    with app.app_context():
        urls_existentes = set(
            filter(None, db.session.scalars(select(Noticia.url)))
        )

        for nome_fonte, url_feed in RSS_FEEDS.items():
            parsed_feed = feedparser.parse(url_feed)

            if parsed_feed.bozo:
                print(
                    f'Erro ao interpretar feed {nome_fonte}: '
                    f'{parsed_feed.bozo_exception}'
                )

            pendentes = _montar_noticias(
                parsed_feed, nome_fonte, urls_existentes
            )
            _preencher_imagens(pendentes, parsed_feed, nome_fonte)
            _persistir(pendentes)


if __name__ == '__main__':
    collect()
