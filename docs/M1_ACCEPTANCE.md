# M1 acceptance criteria

## Application foundation

- [x] FastAPI application scaffold and typed configuration.
- [x] PostgreSQL engine/session setup.
- [x] Redis connection configuration.
- [x] Docker Compose services for PostgreSQL, Redis, backend, frontend and Nginx.
- [x] React/TypeScript/Vite admin dashboard shell with primary and contextual secondary navigation.
- [x] Nginx reverse proxy for public frontend and API routes.
- [x] Initial Alembic revision and migration template.
- [x] CI workflow for backend migrations/tests and frontend typecheck/build.

## Verification still required

- [ ] GitHub Actions completes successfully on the pull request.
- [ ] `docker compose up --build` starts the full stack on a developer machine.
- [ ] Frontend loads through the reverse proxy.
- [ ] Backend liveness and readiness probes behave correctly in the running stack.
- [ ] Alembic applies the baseline migration to a fresh local database.

M1 is not considered complete until the verification items above pass.
