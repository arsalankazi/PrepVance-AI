from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Shared Flask-Limiter instance — initialized in app.py via limiter.init_app(app)
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://",
)