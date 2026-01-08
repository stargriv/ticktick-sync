# TickTick ↔ Jira Sync

Automatically sync Jira issues assigned to you into a TickTick list with tags. Keep your personal task manager in sync with your work tracking system.

## Features

- **Bidirectional sync**: Fetch Jira issues via JQL and create/update tasks in TickTick
- **Smart mapping**: Idempotent sync with state tracking (`.data/state.json`) to avoid duplicates
- **Flexible filtering**: Customize which Jira issues to sync using JQL queries
- **Custom organization**: Apply tags and organize into specific TickTick lists
- **Dry-run mode**: Preview changes before applying them
- **Multiple auth options**: Supports both OAuth tokens and basic authentication
- **Jira compatibility**: Works with Jira Cloud, Data Center, and Server

## Prerequisites

- Python 3.8 or higher
- A Jira account with access to your instance
- A TickTick account
- A TickTick OAuth application (free to create)

## Quick Start

### 1. Install Dependencies

Using `make` (recommended):
```bash
make install
```

Or manually:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create TickTick OAuth Application

1. Go to [TickTick Developer Portal](https://developer.ticktick.com/manage)
2. Click "Create App"
3. Fill in the app details:
   - **App Name**: Jira Sync (or any name you prefer)
   - **Redirect URI**: `http://localhost:8080/callback`
4. Save and note your `Client ID` and `Client Secret`

### 3. Configure Environment

Copy the example configuration:
```bash
cp .env.example .env
```

Edit `.env` and fill in the required values:

#### Required - Jira Configuration
```bash
JIRA_URL=https://your-jira-instance.com
JIRA_TOKEN=your_jira_personal_access_token
```

#### Required - TickTick Configuration
```bash
TICKTICK_CLIENT_ID=your_ticktick_client_id
TICKTICK_CLIENT_SECRET=your_ticktick_client_secret
TICKTICK_REDIRECT_URI=http://localhost:8080/callback
TICKTICK_ACCESS_TOKEN=your_ticktick_access_token
```

> **Note**: Don't have a `TICKTICK_ACCESS_TOKEN` yet? See the [Authentication](#4-authenticate-with-ticktick) section below.

### 4. Authenticate with TickTick

Run the OAuth authentication helper to obtain your access token:

```bash
make auth
# Or: python -m ticktick_sync.auth
```

This will:
1. Open your browser for TickTick OAuth consent
2. Start a local server to receive the callback
3. Exchange the authorization code for access tokens
4. Automatically save the tokens to your `.env` file

### 5. Run Your First Sync

Preview what will be synced (dry-run):
```bash
make dry-run
# Or: python -m ticktick_sync.cli --dry-run
```

Run the actual sync:
```bash
make sync
# Or: python -m ticktick_sync.cli
```

## Configuration Options

### Jira Settings

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `JIRA_URL` | **Yes** | - | Your Jira base URL |
| `JIRA_TOKEN` | **Yes*** | - | Personal Access Token (recommended) |
| `JIRA_USER` | **Yes*** | - | Username for basic auth |
| `JIRA_PASSWORD` | **Yes*** | - | Password for basic auth |
| `JIRA_JQL` | No | `assignee = currentUser() AND statusCategory != Done` | JQL query to filter issues |
| `JIRA_VERIFY_SSL` | No | `true` | Verify SSL certificates |
| `JIRA_CA_BUNDLE` | No | - | Path to custom CA bundle |

*Either `JIRA_TOKEN` or both `JIRA_USER` and `JIRA_PASSWORD` required

### TickTick Settings

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TICKTICK_CLIENT_ID` | **Yes** | - | OAuth app client ID |
| `TICKTICK_CLIENT_SECRET` | **Yes** | - | OAuth app client secret |
| `TICKTICK_ACCESS_TOKEN` | **Yes*** | - | OAuth access token |
| `TICKTICK_REFRESH_TOKEN` | No | - | OAuth refresh token |
| `TICKTICK_USERNAME` | **Yes*** | - | TickTick email (alternative auth) |
| `TICKTICK_PASSWORD` | **Yes*** | - | TickTick password (alternative auth) |
| `TICKTICK_REDIRECT_URI` | No | `http://localhost:8080/callback` | OAuth redirect URI |
| `TICKTICK_LIST_NAME` | No | `Jira` | Name of TickTick list to sync into |
| `TICKTICK_TAGS` | No | `jira-sync` | Comma-separated tags for synced tasks |

*Either `TICKTICK_ACCESS_TOKEN` or both `TICKTICK_USERNAME` and `TICKTICK_PASSWORD` required

### Other Settings

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `STATE_FILE` | No | `.data/state.json` | Path to state file for tracking mappings |

## Usage

### Available Commands

Using `make`:
```bash
make auth      # Authenticate with TickTick OAuth
make sync      # Run full sync
make dry-run   # Preview sync without making changes
make clean     # Remove all synced tasks from TickTick
make help      # Show all available commands
```

Using Python directly:
```bash
# Authenticate
python -m ticktick_sync.auth

# Sync with preview
python -m ticktick_sync.cli --dry-run

# Actual sync
python -m ticktick_sync.cli

# Clean up (remove synced tasks)
python -m ticktick_sync.cli --clean
```

### Customizing the Sync

#### Filter specific Jira projects
```bash
JIRA_JQL=project = MYPROJECT AND assignee = currentUser() AND statusCategory != Done
```

#### Sync only high-priority issues
```bash
JIRA_JQL=assignee = currentUser() AND priority = High AND statusCategory != Done
```

#### Use a different TickTick list
```bash
TICKTICK_LIST_NAME=Work Tasks
```

#### Apply multiple tags
```bash
TICKTICK_TAGS=jira,work,urgent
```

## How It Works

1. **Fetch**: Queries Jira using your JQL filter to get assigned issues
2. **Map**: Checks `.data/state.json` to see which issues are already synced
3. **Sync**: Creates new TickTick tasks or updates existing ones with:
   - Title: `JIRA-KEY - Issue Summary`
   - Description: Jira URL, status, priority
   - Tags: Your configured tags
   - Due date: Copied from Jira if set
4. **Track**: Saves Jira issue → TickTick task mappings for future syncs

### State Management

The `.data/state.json` file maintains the relationship between Jira issues and TickTick tasks:

```json
{
  "PROJ-123": "ticktick_task_id_1",
  "PROJ-124": "ticktick_task_id_2"
}
```

This ensures:
- No duplicate tasks are created
- Updates are applied to the correct tasks
- You can safely run sync multiple times

## Cleaning Up

To remove all synced Jira tasks from TickTick:

```bash
make clean
# Or: python -m ticktick_sync.cli --clean
```

This will:
1. Identify tasks synced from Jira (by title pattern and tags)
2. Show you which tasks will be deleted
3. Ask for confirmation before deletion
4. Preserve tasks with incomplete subtasks
5. Clear the state file

## Troubleshooting

### "Missing client id/secret" error
Make sure you've created a TickTick OAuth app and added the credentials to `.env`:
```bash
TICKTICK_CLIENT_ID=your_client_id
TICKTICK_CLIENT_SECRET=your_client_secret
```

### "JIRA_URL must be set" error
Ensure your `.env` file has the Jira URL:
```bash
JIRA_URL=https://your-jira-instance.com
```

### SSL certificate errors
If using a self-signed certificate:
```bash
JIRA_VERIFY_SSL=false
```

Or provide a CA bundle:
```bash
JIRA_CA_BUNDLE=/path/to/ca-bundle.crt
```

### Tasks not syncing
1. Check your JQL query returns results in Jira
2. Verify your TickTick access token is valid
3. Run with `--dry-run` to see what would be synced

### OAuth callback timeout
If the auth flow times out:
1. Ensure port 8080 (or your configured port) is not in use
2. Check your firewall allows localhost connections
3. Try a different port:
   ```bash
   TICKTICK_CALLBACK_PORT=9000
   TICKTICK_REDIRECT_URI=http://localhost:9000/callback
   ```

## Development

### Project Structure
```
ticktick-sync/
├── ticktick_sync/
│   ├── __init__.py
│   ├── auth.py           # OAuth authentication helper
│   ├── cli.py            # Command-line interface
│   ├── config.py         # Configuration loader
│   ├── jira_client.py    # Jira API wrapper
│   ├── ticktick_client.py # TickTick API wrapper
│   └── sync.py           # Main sync logic
├── .env.example          # Environment template
├── .gitignore
├── Makefile             # Task automation
├── README.md
└── requirements.txt
```

### Running Tests
```bash
# Install dev dependencies
pip install -r requirements.txt

# Run tests (if available)
pytest
```

## License

This project is open source and available under the MIT License.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- Uses the [jira](https://pypi.org/project/jira/) Python library
- Uses the TickTick Open API v1
- Inspired by the need to keep personal task management in sync with work tracking
