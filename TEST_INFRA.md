# Test infrastructure

The backend and migration suites exercise the application and its database schema. Frontend checks cover client logic, lint, and the production build. GitHub Actions also runs the Render build and start commands against PostgreSQL and checks `/healthz`.

[Local verification commands](README.md#verification) · [CI workflow](.github/workflows/ci.yml)
