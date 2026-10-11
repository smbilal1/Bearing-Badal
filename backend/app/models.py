"""Model registry: imports every module's models so Base.metadata is complete.

Alembic autogenerate (migrations/env.py) relies on this. Add one import per module as models
are created.
"""

from app.modules.app_config import models as app_config_models
from app.modules.auth import models as auth_models
from app.modules.availability import models as availability_models
from app.modules.catalog import models as catalog_models
from app.modules.catalog import stock_models as catalog_stock_models
from app.modules.customers import models as customers_models
from app.modules.notifications import models as notifications_models
from app.modules.quotes import models as quotes_models
from app.modules.rate_limit import models as rate_limit_models
from app.modules.suppliers import models as suppliers_models

__all__ = [
    "app_config_models",
    "auth_models",
    "availability_models",
    "catalog_models",
    "catalog_stock_models",
    "customers_models",
    "notifications_models",
    "quotes_models",
    "rate_limit_models",
    "suppliers_models",
]
