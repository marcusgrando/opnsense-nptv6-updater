# OPNSense NPTv6 Prefix Auto-Updater

Automatically updates NPTv6 external prefix when ISP changes the delegated IPv6 prefix on PPPoE interfaces.

## Problem

When using PPPoE with IPv6 prefix delegation, ISPs may change the delegated prefix periodically. If you're using NPTv6, you need to manually update the "External IPv6 Prefix" in OPNSense each time the prefix changes.

## Solution

This Python script monitors the delegated prefix and automatically updates the NPTv6 configuration when changes are detected. If the delegated prefix is larger than /64 (e.g., /56), it converts to /64 for NPTv6.

## Installation

### 1. Copy script to OPNSense

```bash
scp update-nptv6-prefix.py root@your-opnsense-ip:/usr/local/bin/
```

### 2. Make executable

```bash
ssh root@your-opnsense-ip
chmod +x /usr/local/bin/update-nptv6-prefix.py
```

### 3. Test the script

```bash
# Syntax: update-nptv6-prefix.py <interface> <nptv6_rule_name>
/usr/local/bin/update-nptv6-prefix.py pppoe0 UNIFIQUE
tail -f /var/log/nptv6_update.log
```

### 4. Get help

```bash
/usr/local/bin/update-nptv6-prefix.py --help
```

## Cron Setup

### Via Web UI (Recommended)

1. Go to **System > Settings > Cron**
2. Click **Add** (+)
3. Configure:
   - **Minutes**: `*/1` (every minute)
   - **Hours**: `*`
   - **Day of the month**: `*`
   - **Months**: `*`
   - **Days of the week**: `*`
   - **Command**: `/usr/local/bin/update-nptv6-prefix.py pppoe0 UNIFIQUE`
   - **Description**: `Update NPTv6 prefix for UNIFIQUE`
4. Click **Save**

**Multiple interfaces**: Create one cron job per interface:
- `/usr/local/bin/update-nptv6-prefix.py pppoe0 UNIFIQUE`
- `/usr/local/bin/update-nptv6-prefix.py pppoe1 CLARO`

### Via SSH

```bash
crontab -e
```

Add one line per interface:

```cron
*/1 * * * * /usr/local/bin/update-nptv6-prefix.py pppoe0 UNIFIQUE
*/1 * * * * /usr/local/bin/update-nptv6-prefix.py pppoe1 CLARO
```

## Usage

```bash
update-nptv6-prefix.py [-h] [-p PREFIX_LENGTH] interface nptv6_rule

Positional arguments:
  interface             PPPoE interface name (e.g., pppoe0, pppoe1)
  nptv6_rule           NPTv6 rule description (case-sensitive)

Optional arguments:
  -h, --help           Show help message
  -p, --prefix-length  Force prefix length (e.g., 64, 56, 48)
                       If not specified, uses delegated prefix as-is

Examples:
  update-nptv6-prefix.py pppoe0 UNIFIQUE          # Uses delegated prefix (e.g., /56)
  update-nptv6-prefix.py pppoe0 UNIFIQUE -p 64    # Forces /64 from delegated prefix
  update-nptv6-prefix.py pppoe1 CLARO -p 56       # Forces /56 from delegated prefix
```

## How It Works

1. Reads delegated prefix from `/tmp/<interface>_prefixv6`
2. If `-p` is specified, forces that prefix length
3. Reads current NPTv6 prefix from `/conf/config.xml`
4. Compares delegated prefix with current NPTv6 prefix
5. If different, updates NPTv6 configuration
6. Reloads firewall configuration with `configctl filter reload`
7. Logs all activity to `/var/log/nptv6_update.log`

### Examples

**Without `-p` flag:**
- ISP delegates: `2804:30c:13fe::/56`
- Script uses: `2804:30c:13fe::/56` (as-is)

**With `-p 64` flag:**
- ISP delegates: `2804:30c:13fe::/56`
- Script uses: `2804:30c:13fe::/64` (forced)

**With `-p 56` flag:**
- ISP delegates: `2804:30c:13fe:abcd::/64`
- Script uses: `2804:30c:13fe::/56` (forced)

## Files

| File | Location | Description |
|------|----------|-------------|
| Script | `/usr/local/bin/update-nptv6-prefix.py` | Main Python script |
| Config | `/conf/config.xml` | OPNSense configuration |
| Log | `/var/log/nptv6_update.log` | Activity log (all interfaces) |
| Prefix | `/tmp/<interface>_prefixv6` | Delegated prefix (OPNSense native) |

## Monitoring

### View logs

```bash
tail -f /var/log/nptv6_update.log
```

### Check delegated prefix

```bash
cat /tmp/pppoe0_prefixv6
```

### Verify NPTv6 configuration

```bash
grep -A 10 '<description>UNIFIQUE</description>' /conf/config.xml
```

## Troubleshooting

### Script not detecting prefix

Check if prefix file exists:

```bash
cat /tmp/pppoe0_prefixv6
```

If empty or missing:
- Verify DHCPv6 is enabled on interface
- Check "Request only an IPv6 prefix" is enabled
- Reconnect PPPoE connection

### NPTv6 rule not updating

Verify rule description matches exactly (case-sensitive):

```bash
grep '<description>UNIFIQUE</description>' /conf/config.xml
```

### Check interface name

```bash
ifconfig | grep pppoe
```

## Uninstallation

```bash
# Remove cron job (System > Settings > Cron)
rm /usr/local/bin/update-nptv6-prefix.py
rm /var/log/nptv6_update.log
```

## License

MIT
