
import feedparser
from bs4 import BeautifulSoup
from sqlalchemy.exc import IntegrityError

from app import app, db
from app.noticias.models import Fonte, Noticia

RSS_FEEDS = {
    'uol': 'https://www.uol.com.br/vueland/api/?loadComponent=XmlFeedRss',
    'metropoles': 'https://metropoleonline.com.br/rss/latest-posts',
    'g1': 'https://g1.globo.com/rss/g1/',
    'cnn': 'https://admin.cnnbrasil.com.br/feed/'
}

GRADIENTES = {
    Fonte.UOL: 'linear-gradient(120deg, #5A168B 0%, #7626A8 55%, #9B59C5 100%)',
    Fonte.G1: 'linear-gradient(120deg, #B90000 0%, #E00000 55%, #F44343 100%)',
    Fonte.CNN: 'linear-gradient(120deg, #650000 0%, #B00018 50%, #F02B35 100%)',
    Fonte.METROPOLES: (
        'linear-gradient(120deg, #063B70 0%, #0879B9 55%, #21C5D8 100%)'
    ),
}


def get_html_content(entry) -> str | None:
    contents = entry.get('content', [])

    if contents:
        return contents[0].get('value')

    summary = entry.get('summary_detail')

    if summary:
        return summary.get('value')

    return entry.get('summary')


def get_imagem(entry, feed: str) -> str | None:
    for media in entry.get('media_content', []):
        if media.get('medium') == 'image':
            return media.get('url')

    for link in entry.get('links', []):
        if (
            link.get('rel') == 'enclosure'
            and link.get('type', '').startswith('image/')
        ):
            return link.get('href')

    if feed == 'cnn':
        html = get_html_content(entry)

        if not html:
            return None

        soup = BeautifulSoup(html, 'html.parser')
        img = soup.select_one('img.fullscreen-img')

        if img:
            src = img.get('src')

            if src:
                return src.split('?')[0]

    return None


def collect():
    with app.app_context():
        for feed, url in RSS_FEEDS.items():
            parsed_feed = feedparser.parse(url)

            if parsed_feed.bozo:
                print(f'Erro ao interpretar feed {feed}: {parsed_feed.bozo_exception}')

            for entry in parsed_feed.entries:
                fonte = Fonte(feed)

                noticia = Noticia(
                    titulo=(
                        entry.get('summary')
                        if feed == 'uol'
                        else entry.get('title')
                    ),
                    corpo=(
                        None if feed == 'uol'
                        else entry.get('subtitle')
                        or entry.get('summary')
                    ),
                    imagem=get_imagem(entry, feed),
                    url=entry.get('link'),
                    fonte=fonte,
                    gradiente=GRADIENTES[fonte],
                )

                db.session.add(noticia)

                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()


if __name__ == '__main__':
    collect()

