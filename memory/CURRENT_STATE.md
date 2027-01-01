# Current state

**Updated 2027-01-01 IST**

The project is **Parallax**, version 2: a vulnerability scanner and an intrusion detection tool that are separate from each other, and an assistant beside both. Version 1 joined the two; the owner asked for them to be kept apart and for the chatbot to come back.

- It runs with `docker compose up -d --build --wait` at 127.0.0.1:3300. Port 3000 on this machine belongs to another project.
- Why it is built this way: [two separate tools](../docs/decisions/0005-two-separate-tools.md) and [the assistant](../docs/decisions/0006-assistant.md). What was checked: [verification of version 2](../docs/audits/2027-01-01-two-tools.md).
- The assistant takes its best ideas from the owner's WebSec-Advisor project. It searches on this computer and needs no account. Gemini is optional and off until switched on.
- The detector is unchanged. Its last blind round was 5 of 5, and slow attacks are still missed. See [evaluation](../docs/guides/evaluation.md).
- The original prototype is in `archive/original/` and the December rework in `archive/codex-2026-12/`. The joined version 1 is commit `d407e12`.
- The code is on the `parallax` branch of [Veer-Parikh/fyp](https://github.com/Veer-Parikh/fyp). `main` still holds the earlier version and its history since November 2025.

## Good next steps

1. Add to `backend/data/guide.json` where library answers are weak, such as access control between customers.
2. Install Wireshark and try **This computer** in Live on a real adapter.
3. Run a fourth blind round with new tools if the simulator or features change.
4. Look for a signal that separates slow attacks from people, such as regular timing over several minutes.
