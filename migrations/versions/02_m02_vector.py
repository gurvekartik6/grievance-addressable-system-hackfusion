"""Enable vector extension for future retrieval migrations."""
from alembic import op
revision = '02_m02_vector'
down_revision = '60cd122bfe46'
branch_labels = None
depends_on = None

def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

def downgrade():
    # Extension may also be used by other applications; leave it installed.
    pass
