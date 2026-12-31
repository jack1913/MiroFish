# Deploying to Railway

MiroFish runs on Railway as **one service with one volume**. GitHub Actions builds
the image, Railway runs it, and Cloudflare Zero Trust decides who gets in.

```text
push to main ──> GitHub Actions ──> ghcr.io/<owner>/mirofish
                                              │
browser ──> Cloudflare Access ──> your domain ──> [mirofish] ──> volume
                                              │
                                              └──> api.anthropic.com
```

The knowledge graph (Graphiti on an embedded FalkorDB), projects, simulations and
reports all live on the volume. There is no separate database, and the only key
is the one for the language model.

> **MiroFish has no login.** Anyone who can open it can read every project and
> spend your Anthropic credit. Set up Cloudflare Access (step 4) before you add
> the API key.

## 1. Publish the image

`.github/workflows/docker-image.yml` publishes on every push to `main`:

| Tag | Use |
|---|---|
| `latest` | Follows `main` |
| `sha-<short>` | One exact build; use it to pin or roll back |

On a fork, enable Actions first: GitHub → **Actions** → enable workflows.

The package starts out private. Either make it public (GitHub → your profile →
**Packages** → `mirofish` → **Package settings**), or give the Railway service
registry credentials: a **classic** GitHub token with `read:packages`. Railway deploys private images on the Pro plan only.

## 2. Create the service

1. Railway → **New project** → **Docker image** →
   `ghcr.io/<owner>/mirofish:latest`.
2. Right-click the service → **Attach volume** → mount path
   **`/app/backend/uploads`**. Everything outside that path is lost on redeploy.
3. Service → **Settings**:

| Setting | Value | Why |
|---|---|---|
| Healthcheck path | `/health` | Answers once the app is up |
| Replicas | `1` | Running simulations live in one process, and Railway does not allow replicas with a volume |
| Serverless | Off | A sleeping service stops its simulation |
| Restart policy | On failure | |
| Draining time | `30` seconds | Time to stop a simulation and close the database |

## 3. Domain

1. Service → **Settings** → **Networking** → **Custom domain**, for example
   `mirofish.example.com`, port `3000`.
2. Add the `CNAME` **and** the `TXT` record Railway shows you in Cloudflare DNS.
   Without the `TXT` record the domain answers 404.
3. Turn the proxy (orange cloud) **on** for the `CNAME`: Access only works on
   proxied records. Set SSL/TLS mode to **Full**.
4. Do **not** generate a `*.up.railway.app` domain. It would bypass Cloudflare.

## 4. Cloudflare Access

Zero Trust → **Access controls** → **Applications** → **Create new application** →
**Self-hosted and private** → **Add public hostname**:

- Hostname: the domain from step 3, with no path, so it covers everything.
- Policy: **Allow**, with the emails or group that may use MiroFish.

Railway's own healthcheck does not go through Cloudflare, so it needs no
exception.

Check it from a private browser window: you must see the Cloudflare login, not
MiroFish.

**To close the last gap:** Access guards your hostname, not Railway's edge. Someone
who learned the service's Railway `CNAME` target could try to reach it directly.
If that matters, use a Cloudflare Tunnel: run `cloudflare/cloudflared` as a second
Railway service, point the tunnel at `http://mirofish.railway.internal:3000`, and
remove the custom domain from the MiroFish service so it has no public address.

## 5. Variables

| Variable | Value |
|---|---|
| `LLM_API_KEY` | Your Anthropic API key |
| `LLM_BASE_URL` | `https://api.anthropic.com/v1/` |
| `LLM_MODEL_NAME` | `claude-haiku-5-5` |
| `PORT` | `3000` |
| `SECRET_KEY` | A long random string |

Optional: `GRAPH_LLM_MODEL_NAME`, the model that extracts the graph. It defaults to
`claude-haiku-5-5`. Graphiti forces a tool call, which Claude Opus 5.6 and
Sonnet 5.6 reject, so do not set it to those.

Optional: `REPORT_LLM_MODEL_NAME`, a model used only for writing the report and
answering as its author, for example `claude-sonnet-5-6`. A report reads about
350,000 tokens, so a stronger model costs noticeably more. Without it, the report
uses `LLM_MODEL_NAME`.

Do not set `FLASK_DEBUG`. It enables a debugger that can run code on the server.

Set a monthly spend limit for the key in the
[Claude Console](https://platform.claude.com/) as well.

## 6. Verify

1. Deploy logs show `MiroFish Backend 启动完成`, and the healthcheck passes.
2. Your domain opens MiroFish after the Cloudflare login.
3. Upload a one-page text and build its graph.
4. Redeploy, then open the project again. If the graph is gone, the volume mount
   path is wrong.

## What to expect

Measured with this image on a laptop (Apple silicon), Claude Haiku 5.5, a one-page
document, 13 entities and 3 rounds on both platforms:

| Step | Time |
|---|---|
| Ontology | 11 s |
| Graph (2 chunks) | 16 s |
| Agent profiles and configuration | 72 s |
| Simulation, including graph updates | 38 s |
| Report | 4 min |

| State | Memory |
|---|---|
| Idle after start | 0.2 GB |
| With a simulation open | 2.4 GB |

A finished simulation stays loaded so its agents can be interviewed. Going back
from the simulation page closes it; so does a redeploy.

## Operations

**Updating.** Push to `main`, wait for the workflow, then redeploy the service.
Railway's image auto-updates can do the last step, but a redeploy **stops a running
simulation**, so doing it yourself is safer. A service with a volume also has a
short downtime on every deploy.

**Rolling back.** Set the image tag to an earlier `sha-<short>`.

**Backups.** Service → volume → **Backups** → turn on a daily schedule. It is off by
default for this kind of service.

**Interrupted work.** A discussion cut off by a redeploy can go on: open it and choose
**Continue from the last complete round**. An unfinished report has the button
**Finish the report**, which keeps the chapters already written. A graph build or a
survey has to be started again. Finished graphs, discussions and reports are not affected.

**Error 524.** Cloudflare gives up on a request after 125 seconds. Graph builds,
simulations, reports, surveys and comparisons run in the background and are not
affected. Reading the uploaded documents and the chat with the author of the report
are single requests: use smaller documents. Stopping a simulation answers within
about two minutes and then finishes in the background.

## Running the same container locally

```bash
docker compose up -d --build
```

This reads `.env` and stores its data in `backend/uploads`. For development, use
`npm run dev` as before.
