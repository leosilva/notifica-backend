"""adiciona opacidade e card a noticia

Revision ID: 9324e6c07b99
Revises: 392295a4aa45
Create Date: 2026-12-08 09:59:13.939133

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9324e6c07b99'
down_revision = '392295a4aa45'
branch_labels = None
depends_on = None


def upgrade():
    # As colunas entram com server_default para preencher as linhas já
    # existentes; em seguida o default é removido, deixando o preenchimento
    # a cargo do modelo (default=80 / default=True).
    with op.batch_alter_table('noticia', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'opacidade', sa.Integer(), nullable=True, server_default='80'
            )
        )
        batch_op.add_column(
            sa.Column(
                'card', sa.Boolean(), nullable=False, server_default=sa.true()
            )
        )

    with op.batch_alter_table('noticia', schema=None) as batch_op:
        batch_op.alter_column('opacidade', server_default=None)
        batch_op.alter_column('card', server_default=None)


def downgrade():
    with op.batch_alter_table('noticia', schema=None) as batch_op:
        batch_op.drop_column('card')
        batch_op.drop_column('opacidade')
