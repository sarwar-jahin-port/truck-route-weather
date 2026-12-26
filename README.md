# Truck Route Weather

Helps a truck driver choose the safest route, using the weather expected at each point when the truck gets there, the load weight and the travel time.

**Status:** in development. See the [implementation plan](docs/implementation-plan.md) for progress and the [documentation](docs/README.md) for the design.

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Node.js 24. uv installs Python 3.14 if it is missing.

API, on port 8000:

```bash
cd backend
cp .env.example .env
export UV_ENV_FILE=.env
uv run python manage.py runserver
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

## Checks

In `backend`, with `UV_ENV_FILE=.env` set as above:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run pytest
```

In `frontend`:

```bash
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build && npm run test:browser
```

In `relay`, the small Cloudflare Worker for [weather requests](docs/operations.md#set-up-the-weather-relay):

```bash
npm ci && npm run format:check && npm run typecheck && npm test
```

GitHub Actions runs the same checks on every push, and also builds and starts the API's Docker image.
