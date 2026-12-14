import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine

logging.basicConfig(level=settings.log_level.upper())

app = FastAPI(title=settings.app_name, version='0.1.0', description='News monitoring and editorial analysis.')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@app.get('/health/live', tags=['health'])
def live():
    return {'status': 'ok', 'service': 'daily-obstruction-api'}


@app.get('/health/ready', tags=['health'])
def ready():
    checks = {'database': False, 'redis': False}
    try:
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
        checks['database'] = True
    except Exception:
        logging.exception('Database readiness check failed')
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        checks['redis'] = bool(client.ping())
        client.close()
    except Exception:
        logging.exception('Redis readiness check failed')
    ok = all(checks.values())
    return {'status': 'ok' if ok else 'degraded', 'checks': checks}
