# M1 acceptance criteria

- [ ] `docker compose up --build` starts the development stack.
- [ ] Backend liveness endpoint responds successfully.
- [ ] Backend readiness endpoint checks PostgreSQL and Redis.
- [ ] Alembic can apply migrations to an empty database.
- [ ] Frontend loads through the reverse proxy.
- [ ] Frontend dashboard shell has primary and contextual secondary navigation.
- [ ] Backend unit tests pass.
- [ ] Frontend typecheck/build passes.
- [ ] No secrets are committed; `.env.example` documents required configuration.
- [ ] README contains local setup and troubleshooting instructions.
