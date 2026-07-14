# Kali Linux Auto High-Load Process Killer

A simple Python automation script that detects high CPU or memory processes and kills background processes that are likely unwanted.

## What this does
- Scans user processes with `ps`
- Ignores terminal-attached and essential system processes
- Flags processes above CPU or memory thresholds
- Shows the user a clear overview of each candidate
- Only kills a process after the user confirms it

## Files
- `process_auto_killer.py` - main Python script
- `process_auto_killer.service` - example systemd service unit
- `process_auto_killer.timer` - example systemd timer unit

## Usage
1. Make the scripts executable:

```bash
chmod +x /home/nakama/Desktop/process_kill/process_auto_killer.py /home/nakama/Desktop/process_kill/process_view_only.py
```

2. Run the view-only wrapper to see candidates without killing anything:

```bash
python3 /home/nakama/Desktop/process_kill/process_view_only.py
```

3. Run the interactive version when you want to review and optionally kill a candidate:

```bash
python3 /home/nakama/Desktop/process_kill/process_auto_killer.py
```

## Recommended options
- `--cpu-threshold` - CPU percent threshold for killing
- `--mem-threshold` - memory percent threshold for killing
- `--min-age` - ignore very short-lived processes
- `--max-kills` - maximum number of processes to kill per run
- `--all-users` - scan processes for all users
- `--dry-run` - list candidates without killing them

## Example
```bash
python3 /home/nakama/Desktop/process_kill/process_auto_killer.py --dry-run --cpu-threshold 40 --mem-threshold 50 --min-age 120
```

## Scheduling
You can automate this with cron or a systemd timer.

### Cron example
Open your crontab:

```bash
crontab -e
```

Add a line like this:

```cron
*/5 * * * * /usr/bin/python3 /home/nakama/Desktop/process_kill/process_auto_killer.py >> /home/nakama/Desktop/process_kill/process_auto_killer.log 2>&1
```

This runs the script every 5 minutes.

### Systemd timer example
If you prefer systemd, create a user timer unit and enable it. This version uses dry-run mode so it only shows candidates and does not kill anything automatically.

```ini
# ~/.config/systemd/user/process_auto_killer.service
[Unit]
Description=Auto Kill High-Load Background Processes

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /home/nakama/Desktop/process_kill/process_auto_killer.py

# ~/.config/systemd/user/process_auto_killer.timer
[Unit]
Description=Run process_auto_killer every 5 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
Persistent=true

[Install]
WantedBy=timers.target
```

Then enable and start the timer:

```bash
systemctl --user daemon-reload
systemctl --user enable --now process_auto_killer.timer
```

## Notes
- Always start with `--dry-run` before allowing kills.
- The script avoids terminal-attached processes and common essential commands.
- Adjust thresholds to your usage pattern.
