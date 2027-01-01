# Current state

**Updated 2027-01-01 IST**

The project is now **Parallax**, version 1. It replaces the December 2026 IDS XAI Suite rework, which the owner did not want. One investigation joins what is exposed on a system with what is attacking it.

- It runs with `docker compose up -d --build --wait` at 127.0.0.1:3300. Port 3000 on this machine belongs to another project.
- All 13 tasks in the [build plan](../docs/plans/2027-01-01-parallax.md) are done. The [verification](../docs/audits/2027-01-01-parallax.md) lists what was checked and what was not.
- The detector's last blind round was 5 of 5. Slow attacks are still missed. See [evaluation](../docs/guides/evaluation.md).
- The original prototype is in `archive/original/` and the December rework in `archive/codex-2026-12/`, as they were in this folder. The exact published originals are in the git history.
- The code is on the `parallax` branch of [Veer-Parikh/fyp](https://github.com/Veer-Parikh/fyp). `main` still holds the earlier version and its history since November 2025.

## Good next steps

1. Install Wireshark and try **This computer** in Live on a real adapter.
2. Run a fourth blind round with new tools if the simulator or features change.
3. Look for a signal that separates slow attacks from people, such as regular timing over several minutes.
