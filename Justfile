# Formatting
format-backend *flags:
    uv run ruff format {{flags}}

format-backend-check *flags:
    uv run ruff format --check {{flags}}

format:
    just format-backend

format-check:
    just format-backend-check

# Linting
lint *flags:
    uv run ruff check {{flags}}

# Type checking
check-backend:
    uvx ty check

check:
    just check-backend

# Tests
test *flags:
    uv run pytest {{flags}}

# Development server, no Tailscale required (easy to hit from a browser)
dev *flags:
    DATASETTE_SECRET=abc123 uv run datasette \
        -s plugins.datasette-auth-tailscale.require_tailscale false \
        --memory \
        {{flags}}

# Development server that requires Tailscale identity headers
# (probe with: curl -H "Tailscale-User-Login: alice@example.com" http://localhost:8001/-/actor.json)
dev-strict *flags:
    DATASETTE_SECRET=abc123 uv run datasette \
        --memory \
        {{flags}}

PORT := "7010"

# Run behind Tailscale Serve. Datasette listens only on 127.0.0.1, Serve
# proxies your tailnet URL to it. (Local processes on this host CAN still
# spoof headers — that's Tailscale's documented threat model.)
tailnet-dev *flags:
    tailscale serve --bg http://127.0.0.1:{{PORT}}
    tailscale serve status
    trap "tailscale serve reset" EXIT INT TERM && \
        DATASETTE_SECRET=abc123 uv run datasette \
            --host 127.0.0.1 --port {{PORT}} \
            --memory \
            {{flags}}

# Tear down any Tailscale Serve config on this machine
tailnet-stop:
    tailscale serve reset
