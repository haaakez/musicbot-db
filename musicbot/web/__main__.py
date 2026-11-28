"""Start the local dashboard with python -m musicbot.web."""
import os
from .app import app

app.run(host=os.environ.get('FLASK_HOST', '127.0.0.1'),
        port=int(os.environ.get('FLASK_PORT', 5000)), debug=False)
