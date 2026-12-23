# mcp-portfolio

A local MCP server for managing the projects shown in the `deos.work` portfolio.
Transport: stdio.

The point of this one is the auth design: **the server knows how to
authenticate, the agent never does.** The token lives in a single layer and is
structurally unreachable from the tools the model can call.

## Separating authentication from the tools

```
auth.py knows the token   <- the only place with credentials
   |
api.py knows it indirectly <- builds the header, sanitizes errors
   |
tools.py does not know a token exists <- pure domain logic
   |
the agent sees only tool names and arguments
```

Concretely:

- `auth.Credentials` holds the token in `__slots__` with no public accessor.
  `__repr__` and `__str__` return `<Credentials token=***>`, so the token
  cannot leak into a log or a traceback.
- `tools.py` **does not import `auth`** and contains no identifier with the
  word `token`/`auth` in it.
- No tool has an argument for credentials, a header, or a URL, so the agent has
  nothing to swap or read.
- `api.py` exposes only domain methods, never a generic "send a request".
  Paths are built internally from a validated `id`, so a call cannot be aimed
  at another address.
- Error messages pass through `Credentials.redact()` - even if the token
  reached an exception body, it comes out as `<token>`.

## Tools

| tool | required | notes |
|---|---|---|
| `list_projects` | — | filters `project_type`, `industry`, `category`, `tag`, paginated |
| `get_project` | `project_id` | |
| `create_project` | `title`, `short_description`, `media_url` | `created_at` optional |
| `update_project` | `project_id` | changes only the fields passed; `industry=''` clears the industry |
| `delete_project` | `project_id` | irreversible, `destructive_hint` |

## Install

```bash
python3 -m venv .venv-mcp
./.venv-mcp/bin/pip install -r requirements.txt
```

## Where the token lives

In one place: the `PORTFOLIO_API_TOKEN` key in a **`.env` file at the repo
root** (one directory above the `mcp_server/` package). There are deliberately
no other sources - one place means there is never any doubt which token is in
use. The path is derived from the package location, not the working directory,
so it works no matter where the MCP client launches the server from. You can
point it elsewhere for tests with `PORTFOLIO_MCP_ENV_FILE`.

`.env` is in `.gitignore`, so it never reaches the repository.

### Saving the token

```bash
python -m mcp_server.set_token
```

The token is read from standard input, not a command argument, so it does not
land in the shell history or the process list. Any other keys already in the
file are preserved; only `PORTFOLIO_API_TOKEN` is replaced. The file is written
with permissions `600`.

### Permissions are enforced

A `.env` readable by the group or other users **stops the server from
starting**, with a message on how to fix it. A default `umask` produces `664`
files, i.e. any user on the machine could read the token. A silent fallback
would be worse than stopping.

```bash
chmod 600 .env
```

### Adding it to Claude Code

**`claude_desktop_config.json` belongs to Claude Desktop - Claude Code does not
read it.** Claude Code keeps servers in `~/.claude.json` (scopes `user` and
`local`) or in `.mcp.json` in the project directory (scope `project`).

```bash
claude mcp add portfolio --scope user \
  -e PYTHONPATH=~/mcp-portfolio \
  -- ~/mcp-portfolio/.venv-mcp/bin/python -m mcp_server.server
```

| scope | stored in | visibility |
|---|---|---|
| `user` | `~/.claude.json` | in every project |
| `local` | `~/.claude.json` under the project path | only in that project |
| `project` | `.mcp.json` in the repo | in that project, needs approval |

`PYTHONPATH` points at the repo root, because `-m mcp_server.server` needs that
directory on `sys.path`, and the client does not have to launch the server from
there.

**You do not need to copy `.env` anywhere.** The path is derived from the
package location, so the token is always read from the repo root's `.env`, even
if the server was started from a completely different directory.

On start the server prints to stderr which file it took the token from - the
path only, never the value.

### Helper variables

Not about the token, so they do not break the "one source" rule:

- `PORTFOLIO_API_URL` - the API address, default `https://api.deos.work`. Keep
  it in `.env` or override it with a process variable (handy for tests against
  a local `runserver`). Not a secret.
- `PORTFOLIO_MCP_ENV_FILE` - **tests only**: point at another file in the same
  format so tests do not touch the real `.env`.

## A note on Cloudflare

`api.deos.work` sits behind Cloudflare, which rejects some User-Agents - the
default `httpx` and `python-requests` UA get a **403 before the request reaches
the app**. So the client sets its own `User-Agent: portfolio-mcp/1.0`
(`config.py`). Do not remove it: the symptom is misleading, because a 403 looks
like a permissions problem even though the request never reaches the app.

---

By Dawid Osiecki - business process automation, SEO/GEO and e-commerce. More at https://deos.work
