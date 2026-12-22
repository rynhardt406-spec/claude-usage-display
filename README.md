# Claude Usage

A small panel applet for the [Cinnamon](https://github.com/linuxmint/cinnamon) desktop (Linux Mint) that shows how much of your Claude plan limits you have left.

- **In the panel:** the percentage left of your 5-hour and weekly limits, such as `5h 64%  Week 72%`. It turns red when either has 10% or less left.
- **When you click it:** reset times, and every open Claude Code session with how full its context is.

This is an unofficial personal project, not made or endorsed by Anthropic.

## Requirements

- Cinnamon with libsoup 3 (built and tested on Cinnamon 6.4)
- Python 3 (standard library only)
- [Claude Code](https://code.claude.com), on a plan that reports usage limits

## Install

1. Clone the repo somewhere it can stay, because the applet runs `server.py` from there:

   ```sh
   git clone https://github.com/rynhardt406-spec/claude-usage-indecator-linux-mint.git
   cd claude-usage-indecator-linux-mint
   ./install.sh
   ```

2. Add the `statusLine` setting that `install.sh` prints to `~/.claude/settings.json`. Claude Code allows only one status line, so this replaces any you already have.
3. Right-click your panel, choose **Applets**, and add **Claude Usage**.

The limits appear after the next reply in Claude Code.

If you move the folder, run `./install.sh` again and update the path in `settings.json`. After an update, run `./install.sh` again and restart Cinnamon.

## How it works

| File | What it does |
| --- | --- |
| `statusline.py` | Claude Code runs this as its status line. It saves your limits to `rate_limits.json` and each session's context use to `contexts/`, and prints a short status line. |
| `server.py` | Serves that data, plus the list of open sessions, at `http://localhost:8787/status`. The applet starts it when needed. |
| `applet/` | The Cinnamon applet. |
| `install.sh` | Copies the applet to `~/.local/share/cinnamon/applets/`. |
| `index.html` | The same details as a web page, at `http://localhost:8787`. |
| `widget.py`, `start.sh` | Optional: shows that page as a small floating pill instead of an applet. Run `./start.sh`. Needs GTK 3 and WebKitGTK 4.1 for Python. |

## Good to know

- Limits only update when Claude Code replies, so use elsewhere (such as claude.ai) shows up after the next reply. The details say how old the numbers are once they pass 10 minutes.
- A `~` before a session's percentage means its context limit is estimated from other sessions.
- The list of open sessions comes from Claude Code's own files in `~/.claude`. Their format isn't documented, so an update to Claude Code could break it.

## Privacy

Everything stays on your computer. The server only listens on `127.0.0.1`, and nothing here contacts Anthropic or any other service. It reads Claude Code's session files and logs to get session names, models and token counts. The saved data is in `.gitignore`, so it isn't committed.

## Uninstall

Remove the applet from your panel, then delete `~/.local/share/cinnamon/applets/claude-usage@local`, the `statusLine` setting and this folder.

## License

[MIT](LICENSE)
