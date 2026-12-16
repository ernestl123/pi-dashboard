# Pi Home Dashboard

Lightweight smart home touchscreen dashboard for **Raspberry Pi 3B+** (`800x480` Official 7" Display) running **Raspberry Pi OS Trixie (64-bit / `aarch64`)** and **Python 3.14** managed with **`uv`**.

## Features

- **Indoor Climate (DHT11 via Kernel IIO sysfs):** Reads `/sys/bus/iio/devices/iio:device*` directly via Python stdlib (no `adafruit_dht` or `gpiod`), with retry/backoff, `°C`/`°F` touch toggle, comfort indicator, and stale-data alerts.
- **Read-Only Google Calendar:** OAuth 2.0 (`calendar.readonly` scope) with highlighted next-event countdown and scrollable 7-day agenda.
- **Low RAM Footprint:** Built with `customtkinter` (~50 MB RAM) for smooth performance on the Pi 3B+ (1 GB RAM).

## Raspberry Pi OS Trixie (64-bit) Setup

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git tk tcl unclutter
```

Enable the kernel DHT11 Device Tree overlay in `/boot/firmware/config.txt` (assuming the DHT11 data pin is wired to `GPIO4`):

```ini
dtoverlay=dht11,gpiopin=4
```

Reboot and verify the kernel IIO sysfs files exist:

```bash
cat /sys/bus/iio/devices/iio:device*/name
cat /sys/bus/iio/devices/iio:device*/in_temp_input
cat /sys/bus/iio/devices/iio:device*/in_humidityrelative_input
```

Install `uv` and Python 3.14:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.local/bin/env
uv python install 3.14
uv sync
```

## Google Calendar OAuth Setup (Read-Only)

1. In Google Cloud Console, enable the **Google Calendar API**.
2. Create **OAuth client ID** credentials of type **Desktop app**.
3. Save the downloaded JSON file as `secrets/credentials.json`.
4. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
5. Run once in a desktop session to complete the read-only consent flow and generate `secrets/token.json`:
   ```bash
   uv run pi-dashboard
   ```

## Off-Pi / Mock Development

Run the mocked test UI (windowed `800x480` CustomTkinter GUI when a display + Tk are available, or Rich terminal dashboard fallback in headless terminals):

```bash
uv run pi-dashboard-test-ui
# or via the main entrypoint:
uv run pi-dashboard --mock --windowed
```

You can also enable mock providers in `.env`:

```env
PI_DASHBOARD_MOCK_SENSOR=true
PI_DASHBOARD_MOCK_CALENDAR=true
```

## Screen Off Button (Official 7" Display Backlight)

The header includes a **Screen Off** button that runs:

```bash
sudo sh -c 'echo 1 > /sys/class/backlight/10-0045/bl_power'
```

To allow this without a password prompt on the Raspberry Pi, add a sudoers rule via `sudo visudo -f /etc/sudoers.d/pi-backlight` (adjust `pi` if your username differs):

```text
pi ALL=(root) NOPASSWD: /bin/sh -c echo\ 1\ >\ /sys/class/backlight/10-0045/bl_power
```

## Auto-Start on Boot (`systemd`)

Make `deploy/launch.sh` executable, adjust `User=` / paths in `deploy/pi-dashboard.service` if your username is not `pi`, and enable the service:

```bash
chmod +x deploy/launch.sh
sudo cp deploy/pi-dashboard.service /etc/systemd/system/pi-dashboard.service
sudo systemctl daemon-reload
sudo systemctl enable --now pi-dashboard.service
```

## Tests

```bash
uv run pytest
# or without uv / third-party dependencies installed:
python3 -m unittest -v
```
