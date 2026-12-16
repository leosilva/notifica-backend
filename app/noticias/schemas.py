import marshmallow as ma
from marshmallow import pre_load, validate
from webargs.multidictproxy import MultiDictProxy

from app.auth.schema import UsuarioSchema
from app.noticias.models import Fonte, Visibilidade


class NoticiaPostSchema(ma.Schema):
    titulo = ma.fields.String(required=True, validate=validate.Length(max=255))
    corpo = ma.fields.String(required=True)
    url = ma.fields.URL(allow_none=True, load_default=None)
    visibilidade = ma.fields.Enum(Visibilidade, by_value=True)
    vencimento = ma.fields.DateTime(required=False, allow_none=True)
    gradiente = ma.fields.String(required=False)
    imagem = ma.fields.Raw(metadata={"type": "string", "format": "binary"})
    opacidade = ma.fields.Integer(
        required=False, validate=validate.Range(min=0, max=100)
    )
    card = ma.fields.Boolean(required=False)

    @pre_load()
    def vazio_pra_none(self, data, **kwargs):
        if isinstance(data, MultiDictProxy) and data.get('url') == '':
            data = {**data, 'url': None}
        return data


class NoticiaSchema(ma.Schema):
    id = ma.fields.Integer()
    titulo = ma.fields.String(required=True, validate=validate.Length(max=255))
    corpo = ma.fields.String(required=True)
    url = ma.fields.URL()
    imagem = ma.fields.URL()
    gradiente = ma.fields.String(allow_none=True)
    vencimento = ma.fields.DateTime(allow_none=True)
    fonte = ma.fields.Enum(Fonte, by_value=True)
    autor = ma.fields.Nested(UsuarioSchema)
    visibilidade = ma.fields.Enum(Visibilidade, by_value=True)
    criado_em = ma.fields.DateTime()
    atualizado_em = ma.fields.DateTime()
    opacidade = ma.fields.Integer(allow_none=True)
    card = ma.fields.Boolean()


class NoticiaQuerySchema(ma.Schema):
    visibilidade = ma.fields.Enum(Visibilidade, by_value=True)
