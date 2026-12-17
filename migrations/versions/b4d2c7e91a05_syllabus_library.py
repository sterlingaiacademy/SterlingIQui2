"""Syllabus library: syllabi table

Revision ID: b4d2c7e91a05
Revises: 73e79d1cb405
Create Date: 2026-12-10 16:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b4d2c7e91a05'
down_revision = '73e79d1cb405'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'syllabi',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('institution_id', sa.Integer(), nullable=True),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('subject', sa.String(length=200), nullable=False),
        sa.Column('code', sa.String(length=40), nullable=False),
        sa.Column('programme', sa.String(length=160), nullable=False),
        sa.Column('semester', sa.String(length=20), nullable=False),
        sa.Column('data', sa.JSON(), nullable=False),
        sa.Column('raw_text', sa.Text(), nullable=False),
        sa.Column('shared', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], name=op.f('fk_syllabi_institution_id_institutions'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_syllabi_owner_id_users'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_syllabi')),
    )
    with op.batch_alter_table('syllabi', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_syllabi_institution_id'), ['institution_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_syllabi_owner_id'), ['owner_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_syllabi_updated_at'), ['updated_at'], unique=False)


def downgrade():
    with op.batch_alter_table('syllabi', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_syllabi_updated_at'))
        batch_op.drop_index(batch_op.f('ix_syllabi_owner_id'))
        batch_op.drop_index(batch_op.f('ix_syllabi_institution_id'))
    op.drop_table('syllabi')
