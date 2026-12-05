from datetime import datetime, timedelta
from typing import Any
from random import shuffle

from sqlalchemy import and_, or_, select, func
from sqlalchemy.orm import joinedload

from app import db
from app.carrossel.schemas import Tipo
from app.noticias.models import Noticia
from app.postagens.models import Estado, Postagem, Visibilidade


def get_conteudo() -> list[dict[str, Any]]:
    agora = datetime.now()
    limite = agora - timedelta(hours=24)

    postagens = []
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

    for postagem_aluno in db.session.scalars(
        select(Postagem)
        .options(joinedload(Postagem.autor))
        .where(
            Postagem.criado_em >= limite,
            Postagem.estado == Estado.APROVADA,
            Postagem.visibilidade == Visibilidade.PUBLICADA,
        )
        .order_by(func.random())
        .limit(5)
    ).all():
        postagens.append(postagem_aluno)

    carrossel: list[dict[str, Any]] = []

    while postagens or noticias:
        for noticia in noticias:
            carrossel.append({
                'id': noticia.id,
                'titulo': noticia.titulo,
                'corpo': noticia.corpo,
                'url': noticia.url,
                'imagem': noticia.imagem,
                'gradiente': noticia.gradiente,
                'vencimento': noticia.vencimento,
                'fonte': noticia.fonte,
                'visibilidade': noticia.visibilidade,
                'autor': noticia.autor,
                'tipo': Tipo.NOTICIA,
            })

        for postagem in postagens:
            carrossel.append({
                'id': postagem.id,
                'titulo': postagem.titulo,
                'corpo': postagem.corpo,
                'url': None,
                'imagem': None,
                'gradiente': postagem.gradiente,
                'vencimento': None,
                'fonte': None,
                'visibilidade': postagem.visibilidade,
                'autor': postagem.autor,
                'tipo': Tipo.POSTAGEM,
            })

    shuffle(carrossel)

    return carrossel 

