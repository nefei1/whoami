# Who am I?

**Who am I?** is a multiplayer party game for Telegram group chats. Players receive hidden roles, ask questions, and try to guess their own role while the bot manages registration, role selection, timed rounds, and statistics.

The bot supports **English and Russian** and uses inline keyboards for the main game interactions.

## Gameplay

A game session moves through the following stages:

1. **Chat setup** — administrators configure the interface language, registration timer, player limit, optional discussion and voting stages, stage durations, and the number of positive answers required to pass a turn.
2. **Registration** — players join the lobby in the group chat.
3. **Role suggestions** — players suggest possible roles for the selected participant.
4. **Voting** — the group votes for one of the suggested roles using Telegram buttons.
5. **Role assignment** — the bot privately informs each player about the other participants' roles while keeping that player's own role hidden.
6. **Question round** — players take turns asking questions in the group. Other participants answer with **Yes**, **No**, or **Doesn't matter**.
7. **Guessing** — the active player tries to identify their role with `/iam <role>`. An incorrect guess passes the turn to the next player.
8. **Results** — when the game ends, the bot publishes the revealed roles and question counts. Personal and chat statistics are available as well.

The suggestion, discussion, and voting stages use configurable timers. Players can also vote to skip a stage.

## Features

### For players
- Join a game from a Telegram group lobby.
- Suggest roles and vote for suggestions.
- Receive role information privately.
- Ask questions and answer with interactive buttons.
- Guess a role using `/iam <role>`.
- View personal statistics and chat leaderboards.

### For chat administrators
- Configure the chat language (English or Russian).
- Set the registration timer and maximum number of players.
- Enable or disable discussion and voting stages.
- Configure stage durations and the number of **Yes** answers required to pass a turn.
- Start, stop, and manage game sessions.

## Screenshots

### Welcome, language selection, and chat settings

| Welcome and language selection | Game settings |
| --- | --- |
| ![Welcome message and language selection](images/Screenshot_655.png) | ![Chat game settings](images/Screenshot_654.png) |

### Registration and role selection

| Registration lobby | Role suggestions |
| --- | --- |
| ![Players joining the game](images/Screenshot_649.png) | ![Players suggesting roles](images/Screenshot_656.png) |

| Voting | Role assignment |
| --- | --- |
| ![Voting for a suggested role](images/Screenshot_657.png) | ![Players receive the assigned roles](images/Screenshot_658.png) |

### Player discussion

| Player sends a message | Bot forwards the message |
| --- | --- |
| ![A player sends "Hi" in the group chat](images/Screenshot_651.png) | ![The bot forwards the player's "Hi" message to the discussion](images/Screenshot_650.png) |

### Questions and guessing

| Asking and answering questions | Question progress |
| --- | --- |
| ![Question with Yes, No, and Does not matter buttons](images/Screenshot_659.png) | ![Question and answer exchange](images/Screenshot_660.png) |

| Incorrect guess | Correct guess |
| --- | --- |
| ![An incorrect role guess advances the turn](images/Screenshot_661.png) | ![A correct role guess](images/Screenshot_662.png) |

### Results and statistics

| Game results | Most wins |
| --- | --- |
| ![Final game results and revealed roles](images/Screenshot_668.png) | ![Chat leaderboard by wins](images/Screenshot_664.png) |

| Most games played | Most questions asked |
| --- | --- |
| ![Leaderboard by games played](images/Screenshot_665.png) | ![Leaderboard by questions asked](images/Screenshot_666.png) |

| Fewest questions asked | |
| --- | --- |
| ![Leaderboard by fewest questions](images/Screenshot_667.png) | |

## Tech stack

- **Python 3.12**
- **aiogram 3** — asynchronous Telegram Bot API framework
- **PostgreSQL** — persistent application and game data
- **SQLAlchemy 2** — asynchronous ORM
- **Redis** — FSM storage and APScheduler job storage
- **APScheduler** — timed game stages and scheduled transitions
- **Fluent Runtime / aiogram-i18n** — English and Russian localization
- **Docker Compose** — containerized application, database, and Redis
- **Just** — optional shortcuts for common Docker Compose commands

## Architecture

- Telegram updates are processed by aiogram routers and middleware.
- Database operations use SQLAlchemy's asynchronous engine and sessions.
- PostgreSQL stores users, chats, game sessions, and statistics.
- Redis stores FSM data and persistent scheduler jobs.
- APScheduler handles timed game stages. On startup, active games are reconciled with PostgreSQL state before scheduled jobs resume.
- Fluent translation files are stored in `locales/en` and `locales/ru`.
- Alembic migrations are applied automatically when the bot container starts.

## Run with Docker Compose

### Requirements

- Docker Engine
- Docker Compose v2
- [Just](https://just.systems/) (optional)

### 1. Configure environment variables

Create a `.env` file in the project root:

```dotenv
BOT_TOKEN=your_telegram_bot_token
DEVELOPER_ID=your_telegram_user_id

# Long polling for a local setup
WEBHOOKS=false
WEBHOOK_URL=
WEBHOOK_SECRET_TOKEN=

PSQL_USER=whoami
PSQL_PASSWORD=change_me
PSQL_HOST=postgres
PSQL_PORT=5432
PSQL_DB=whoami

REDIS_USER=default
REDIS_PASSWORD=change_me
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
```

Use your own Telegram bot token and Telegram user ID. Do not commit the `.env` file.

For webhook deployment, set `WEBHOOKS=true` and provide `WEBHOOK_URL` and `WEBHOOK_SECRET_TOKEN`.

### 2. Start the application

With Just:

```bash
just up
```

Or directly with Docker Compose:

```bash
docker compose up -d --build
```

The Compose stack starts the bot, PostgreSQL, and Redis. Database migrations run automatically before the bot starts.

### 3. View logs

Follow the bot logs:

```bash
just logs
```

Choose another service:

```bash
just logs postgres
just logs redis
```

The equivalent Docker Compose command is:

```bash
docker compose logs -f bot
```

### 4. Stop the application

```bash
just down
```

Or:

```bash
docker compose down
```

These commands stop and remove containers while preserving persistent volumes. To also delete the PostgreSQL and Redis data, run:

```bash
docker compose down -v
```

**Warning:** `docker compose down -v` permanently removes the database and Redis volumes.

## Project status

Who am I? is a personal software project. The screenshots demonstrate the implemented Telegram interface and the main gameplay flow.
