import enum

import marshmallow as ma

from app.auth.schema import UsuarioSchema
from app.noticias.models import Fonte
from app.postagens.models import Visibilidade


class Tipo(enum.Enum):
    POSTAGEM = 'postagem'
    NOTICIA = 'noticia'


class ConteudoSchema(ma.Schema):
    id = ma.fields.Integer(required=True)
    titulo = ma.fields.String(required=True)
    corpo = ma.fields.String(required=True)
    url = ma.fields.URL(allow_none=True)
    imagem = ma.fields.URL(allow_none=True)
    gradiente = ma.fields.String(allow_none=True)
    opacidade = ma.fields.Integer(allow_none=True)
    card = ma.fields.Boolean()
    vencimento = ma.fields.DateTime(allow_none=True)
    criado_em = ma.fields.DateTime(allow_none=True)
    atualizado_em = ma.fields.DateTime(allow_none=True)
    fonte = ma.fields.Enum(Fonte, by_value=True, allow_none=True)
    visibilidade = ma.fields.Enum(Visibilidade, by_value=True)
    autor = ma.fields.Nested(UsuarioSchema)
    tipo = ma.fields.Enum(Tipo, by_value=True)

