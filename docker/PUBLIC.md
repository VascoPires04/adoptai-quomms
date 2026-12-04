# Putting the site online from the team PC

Anyone with the link opens the site; Lab runs execute on this PC, inside a locked-down
container. Nothing on the router changes and no port is opened.

```
visitor ──https──▶ Cloudflare ──tunnel──▶ cloudflared ──▶ app (site + API + tools)
                                 ▲ opened outward by this PC      internal network, no internet
```

## What protects the PC

| Layer | What it does |
|---|---|
| Cloudflare tunnel | No inbound port on the router or on Windows. The home IP is hidden. Cloudflare absorbs floods (DDoS) before they reach the PC. HTTPS is handled by Cloudflare. |
| Internal network | The app container has no route to the internet or to the home network. Only cloudflared can talk to it. |
| Container | Unprivileged user (uid 10001), read-only filesystem, repository mounted read-only, no Linux capabilities, no privilege escalation, CPU / memory / process limits. Docker Desktop runs it inside the WSL2 virtual machine, not on Windows directly. |
| Input | No file uploads. A run accepts only a tool name and numbers within fixed limits; unknown fields are refused. Tools are started without a shell, so no visitor text reaches a command line. Bodies over 32 kB are refused. |
| Abuse limits | Per visitor: 240 requests/min, 12 run starts or cancels/min, 3 runs waiting or running. One run at a time on the PC, 10 waiting in total, every run has a time cap and can be killed. |
| Responses | Strict Content-Security-Policy, no framing, no MIME sniffing, no referrer, no server banner. API docs and schema are off in public mode. |
| Access code (optional) | With `QUOMMS_ACCESS_CODE` set, the site stays open to everyone but starting a run needs the code. |

## The short way

```bash
docker/public.sh            # git pull, rebuild, restart, print the public link
docker/public.sh url        # print the link
docker/public.sh status     # containers and link
docker/public.sh logs       # follow the app log
docker/public.sh restart    # restart without rebuilding (gives a new link)
docker/public.sh down       # stop the site
```

The first run creates `docker/.env` from the example if it is missing. The steps below are
what the script does.

## 1. Build (WSL, repository root, branch `dashboard`)

```bash
git pull
docker build -t adoptai-quomms .                                   # skip if built and unchanged
docker build -f docker/dashboard.Dockerfile -t quomms-dashboard .
cp docker/.env.example docker/.env                                 # then edit it
```

In `docker/.env`, choose an access code (or leave it empty for open runs) and the CPU and
memory the Lab may use. `docker/.env` is ignored by git.

## 2. Start (quick tunnel, no account)

```bash
docker compose -f docker/compose.public.yml --env-file docker/.env --profile quick up -d
docker compose -f docker/compose.public.yml logs cloudflared-quick | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com'
```

That address is the public link. It changes every time the tunnel restarts, and Cloudflare
gives quick tunnels no uptime guarantee: fine for the event, not for a product.

Stop: `docker compose -f docker/compose.public.yml --profile quick down`

## 3. Fixed address (named tunnel, needs a domain on Cloudflare)

1. Cloudflare dashboard → Zero Trust → Networks → Tunnels → create a tunnel (Cloudflared).
2. Copy the token into `TUNNEL_TOKEN=` in `docker/.env`.
3. Public hostname: e.g. `quomms.example.com` → service `http://app:8000`.
4. `docker compose -f docker/compose.public.yml --env-file docker/.env --profile named up -d`

With a domain you can also turn on Cloudflare's WAF, Bot Fight Mode and rate-limiting rules
in front of the tunnel, or Cloudflare Access to let in only listed emails.

## 4. Check

```bash
curl -sI https://<your-link>/ | grep -iE 'content-security|x-frame'     # headers present
curl -s -o /dev/null -w '%{http_code}\n' https://<your-link>/api/docs   # 404
docker compose -f docker/compose.public.yml exec app id                 # uid=10001
docker compose -f docker/compose.public.yml exec app touch /work/x      # Read-only file system
```

## Keep in mind

- The PC must stay on and awake, with Docker Desktop running.
- Keep Windows, Docker Desktop and the images up to date.
- Watch it: `docker compose -f docker/compose.public.yml logs -f app`.
- Run folders live in the `quomms-public-runs` volume; `docker volume rm quomms-public-runs`
  clears them (stop the stack first).
