# Security

- Secrets live in a local `.env` (git-ignored). Only `.env.example` files are committed.
- If you find a committed secret or personal detail, open an issue **without repeating it** and I will rotate and remove it.
- The outbound-call bridge refuses to dial without `--confirm` and instructs the agent to disclose that it is an AI.
