# Run `just` to list available commands.

set shell := ["powershell.exe", "-NoLogo", "-Command"]

# List available commands.
default:
    @just --list

# Build the image if needed and start all services in the background.
up:
    docker compose up -d --build

# Stop and remove containers. Persistent volumes are preserved.
down:
    docker compose down

# Follow logs. Usage: just logs [service]
logs service="bot":
    docker compose logs -f {{service}}
