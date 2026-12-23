import os
from dotenv import load_dotenv

# Load environment before initializing Flask (do not override real env vars)
load_dotenv(override=False)

from app import create_app


# Instantiate the application using environment or default configuration
env = os.environ.get('FLASK_ENV', 'development')
app = create_app(env)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    # Bind 0.0.0.0 so the app is reachable from containers/proxies.
    # Default DEBUG is False — debug must be explicitly enabled in development.
    app.run(
        host='0.0.0.0',
        port=port,
        debug=app.config.get('DEBUG', False)
    )