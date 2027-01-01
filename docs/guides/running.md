# Running Parallax

## Start and stop

```bash
docker compose up -d --build --wait
```

Open [http://127.0.0.1:3300](http://127.0.0.1:3300).

```bash
docker compose down
```

Recordings and systems are kept in the Docker volume `parallax_data`. `docker compose down` leaves it alone. Adding `-v` deletes it.

Investigations from version 1 are split on the first start: each recording becomes a recording, and the checks become one system per address.

## Settings

Copy `.env.example` to `.env` and change what you need, then start again.

| Setting | What it does |
| --- | --- |
| `PARALLAX_PORT` | The port on this computer. Default 3300. |
| `PARALLAX_ALLOW_PUBLIC_TARGETS` | `1` lets Parallax check public addresses. Leave it at `0` unless you are responsible for them. |
| `GEMINI_API_KEY` | Adds a switch in the assistant to let Gemini write the answers. It is off until you turn it on. Your questions, the conversation and short evidence summaries, including addresses, are then sent to Google. Recordings and files never are. |
| `PARALLAX_HOSTS` | Extra host names it may be opened from, for example behind a proxy you run. |

Parallax has no user accounts, so it listens on this computer only. If you put a proxy in front of it, add a sign-in there.

## Watch this computer

1. On Windows or macOS, install [Wireshark](https://www.wireshark.org/download.html) with its capture driver. Linux needs nothing extra.
2. List the adapters: `python sensor/sensor.py --list`
3. Open **Live**, choose **This computer**, and run the command shown there with your adapter's number. It includes the key.

The sensor sends addresses, ports, flags, sizes and times to Parallax on the same machine. It never sends contents.

## Deeper website checks with ZAP

```bash
docker compose --profile zap up -d
```

"Deeper website check" then becomes available in the vulnerability scanner. It visits pages and applies ZAP's passive rules. It does not send attacks or fill in forms.

## When something is wrong

| What you see | What to do |
| --- | --- |
| "Parallax cannot be reached" | `docker compose ps`, then `docker compose logs api` |
| Port 3300 is taken | Set `PARALLAX_PORT` in `.env` |
| "Pool overlaps with other one on this address space" | Another Docker network uses 10.77.0.0/24. Remove it, or change the lab subnet in `compose.yaml`, `lab/runner.py` and the addresses that depend on it. |
| The practice lab is not running | `docker compose up -d`, then `docker compose logs lab-sensor` |
