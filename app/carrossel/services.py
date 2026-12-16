from datetime import datetime, timedelta
from typing import Any
from random import shuffle

from sqlalchemy import and_, or_, select, func
from sqlalchemy.orm import joinedload

from app import db
from app.carrossel.schemas import Tipo
from app.noticias.models import Noticia
from app.postagens.models import Visibilidade


def get_conteudo() -> list[dict[str, Any]]:
    agora = datetime.now()
    limite = agora - timedelta(hours=24)

    noticias = []

    for noticia_servidor in db.session.scalars(
        select(Noticia)
        .options(joinedload(Noticia.autor))
        .where(
            Noticia.autor_id.is_not(None),
            Noticia.visibilidade == Visibilidade.PUBLICADA,
            or_(
                and_(
                    Noticia.vencimento.is_not(None),
                    Noticia.vencimento >= agora,
                ),
                and_(
                    Noticia.vencimento.is_(None),
                    Noticia.criado_em >= limite,
                ),
            ),
        )
        .order_by(func.random())
        .limit(15)
    ).all():
        noticias.append(noticia_servidor)

    for noticia_portal in db.session.scalars(
        select(Noticia)
        .where(
            Noticia.autor_id.is_(None),
            Noticia.visibilidade == Visibilidade.PUBLICADA,
            Noticia.vencimento.is_(None),
            Noticia.criado_em >= limite,
        )
        .order_by(func.random())
        .limit(10),
    ).all():
        noticias.append(noticia_portal)

    carrossel: list[dict[str, Any]] = []

    for noticia in noticias:
        carrossel.append({
            'id': noticia.id,
            'titulo': noticia.titulo,
            'corpo': noticia.corpo,
            'url': noticia.url,
            'imagem': noticia.imagem,
            'opacidade': noticia.opacidade,
            'card': noticia.card,
            'gradiente': noticia.gradiente,
            'vencimento': noticia.vencimento,
            'criado_em': noticia.criado_em,
            'atualizado_em': noticia.atualizado_em,
            'fonte': noticia.fonte,
            'visibilidade': noticia.visibilidade,
            'autor': noticia.autor,
            'tipo': Tipo.NOTICIA,
        })

    shuffle(carrossel)

    return carrossel 

