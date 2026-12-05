# Israel phone bridge

Wrappers that let a Grok agent place **outbound** voice calls, with a Hebrew-language brief and a hard safety guard: **nothing is dialed without `--confirm`**.

Two upstream projects are vendored here (each keeps its own MIT license):

| Path | Upstream | Role |
| --- | --- | --- |
| `src/anomaly/` | [anomalyco/phonecall](https://github.com/anomalyco/phonecall) | **Preferred.** A Cloudflare Worker talks to Twilio and xAI over SIP. No inbound tunnel to your machine. |
| `src/jeff/` | [jeffhuber/twilio-grok-voice-bridge](https://github.com/jeffhuber/twilio-grok-voice-bridge) | Fallback Node bridge over Twilio Media Streams. Needs a public HTTPS/WSS hostname (for example a Cloudflare tunnel). |

Upstream tests, `node_modules`, and the `cloudflared` binary are not included. Install dependencies in each upstream folder if you want to deploy or run them, and install `cloudflared` yourself if you use the fallback.

## Safety

```sh
./call.sh +15555550100 instructions.txt --dry-run
./call.sh +15555550100 instructions.txt --confirm
```

Without `--confirm` or `--dry-run`, `call.sh` exits and does not place a call. Use `--dry-run` to check configuration. Put the goal in a text file; do not pass secrets on the command line.

Set `CALLER_NAME` and `AGENT_NAME` in the environment if you want the spoken disclosure to use specific names. The defaults are generic (`the account holder`, `an AI assistant`). The agent is instructed to speak Hebrew, disclose that it is an AI, and refuse payments or ID details that are not already in the goal.

## Setup (preferred: Worker)

1. Create a Twilio account with a voice-capable number, and an xAI API key with Grok Voice access.
2. Copy `.env.example` to `.env`, fill it, and `chmod 600 .env`.
3. In `src/anomaly/`: `npm install`, `npx wrangler deploy`, then `npm run setup` (see the [upstream README](src/anomaly/README.md)).
4. Set `PHONECALL_URL` to the Worker URL, or let the official CLI config live in `~/.config/phonecall/`.
5. Run a **simulated** call first (`phonecall call --simulate …`) before paying for a real number or minutes.

Hebrew is not officially listed as a Grok Voice language. Quality should be tested with a simulated call before a real one. Twilio bills for the phone number and per-minute usage; Grok Voice is billed separately — check current Twilio and xAI prices.

## Setup (fallback: local bridge)

The jeffhuber bridge needs `PUBLIC_HOST` reachable by Twilio. `call.sh` can start that server and a Cloudflare quick tunnel if a `cloudflared` binary is present next to the script (not shipped here). A fixed tunnel or a hosted deployment is more reliable than a quick tunnel.

## Attribution

- [anomalyco/phonecall](https://github.com/anomalyco/phonecall) — MIT, see [src/anomaly/LICENSE](src/anomaly/LICENSE)
- [jeffhuber/twilio-grok-voice-bridge](https://github.com/jeffhuber/twilio-grok-voice-bridge) — MIT, see [src/jeff/LICENSE](src/jeff/LICENSE)

The wrappers `call.sh` and `call.mjs` are original to this repository and are covered by the top-level MIT license.
