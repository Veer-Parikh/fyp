# Live packet analysis

Start root Compose and open **Live traffic**. Use an interface on a host or network you are authorized to observe. The collector runs on the host, outside the unprivileged Docker services.

1. Select **Create capture key** and copy the key. Production enrollment may require the workspace key first.
2. For a preview, run `python infra/scripts/live_capture.py --demo --seconds 20` from the project root on the host. Paste the key when prompted. The dashboard labels the synthetic feed.
3. For real traffic, install Wireshark with its capture components on the host. On Windows, this includes Npcap. Run `python infra/scripts/live_capture.py --list-interfaces`, then `python infra/scripts/live_capture.py --interface ADAPTER_NUMBER --seconds 120` with the intended interface.
4. **Pause view** freezes the browser display while collection continues. **Stop and clear** clears the session and revokes the key. Ctrl+C stops the collector.

Use `--url` for a different local origin. The default is `http://127.0.0.1:3000`. Dumpcap pipes packet bytes directly into TShark. The collector sends selected IP, port, length, protocol and diagnostic fields. Payloads and application strings stay out of the app.

The chart and counters use a 60-second receipt window. Times can reflect batching. The packet table shows up to 120 recent packets. Top senders use up to 400 packets. TCP resets, retransmissions and DNS errors are investigation signals and can occur during routine activity. At high rates the dashboard reports observed collector queue drops. Sessions expire after 15 minutes and live data stays in memory until it rolls out of the window, expires or is cleared.

[Dumpcap manual](https://www.wireshark.org/docs/man-pages/dumpcap.html), [TShark manual](https://www.wireshark.org/docs/man-pages/tshark.html).
