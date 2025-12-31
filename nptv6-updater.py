#!/usr/local/bin/python3

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CONFIG_FILE = "/conf/config.xml"
LOG_FILE = "/var/log/nptv6_update.log"

def log_message(message, prefix=None):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prefix_str = f"[{prefix}] " if prefix else ""
    with open(LOG_FILE, "a") as f:
        f.write(f"{timestamp} - {prefix_str}{message}\n")

def get_delegated_prefix(interface, force_prefix_length=None, log_prefix=None):
    prefix_file = f"/tmp/{interface}_prefixv6"

    if not Path(prefix_file).exists():
        return None

    try:
        with open(prefix_file, "r") as f:
            prefix = f.read().strip()

        if not prefix:
            return None

        prefix_addr = prefix.split("/")[0]

        if force_prefix_length:
            log_message(f"Forcing prefix length to /{force_prefix_length}", log_prefix)

            if force_prefix_length == 64:
                prefix_base = ":".join(prefix_addr.split(":")[:4])
                return f"{prefix_base}::/64"
            elif force_prefix_length == 56:
                prefix_base = ":".join(prefix_addr.split(":")[:3])
                return f"{prefix_base}::/56"
            elif force_prefix_length == 48:
                prefix_base = ":".join(prefix_addr.split(":")[:3])
                return f"{prefix_base}::/48"
            else:
                return f"{prefix_addr}/{force_prefix_length}"
        else:
            return prefix

    except Exception as e:
        log_message(f"ERROR: Failed to read prefix file: {e}", log_prefix)
        return None

def get_current_nptv6_prefix(nptv6_rule_name, log_prefix=None):
    try:
        with open(CONFIG_FILE, "r") as f:
            content = f.read()

        rules = re.findall(r'<rule[^>]*>.*?</rule>', content, re.DOTALL)

        for rule in rules:
            if f'<description>{nptv6_rule_name}</description>' in rule:
                match = re.search(r'<destination_net>([^<]*)</destination_net>', rule)
                if match:
                    return match.group(1).strip()
        return None

    except Exception as e:
        log_message(f"ERROR: Failed to read current NPTv6 prefix: {e}", log_prefix)
        return None

def update_nptv6_config(new_prefix, nptv6_rule_name, log_prefix=None):
    if not new_prefix:
        log_message("ERROR: New prefix is empty", log_prefix)
        return False

    backup_file = f"{CONFIG_FILE}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    try:
        with open(CONFIG_FILE, "r") as f:
            content = f.read()

        with open(backup_file, "w") as f:
            f.write(content)

        rules = re.findall(r'<rule[^>]*>.*?</rule>', content, re.DOTALL)

        for rule in rules:
            if f'<description>{nptv6_rule_name}</description>' in rule:
                updated_rule = re.sub(
                    r'<destination_net>[^<]*</destination_net>',
                    f'<destination_net>{new_prefix}</destination_net>',
                    rule
                )
                content = content.replace(rule, updated_rule)
                break

        with open(CONFIG_FILE, "w") as f:
            f.write(content)

        log_message(f"XML configuration updated successfully: {new_prefix}", log_prefix)

        result = subprocess.run(
            ["configctl", "filter", "reload"],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            log_message("Firewall filter reconfigured successfully", log_prefix)
            return True
        else:
            log_message(f"ERROR: Failed to reconfigure firewall filter: {result.stderr}", log_prefix)
            return False

    except Exception as e:
        log_message(f"ERROR: Failed to update XML configuration: {e}", log_prefix)
        return False

def main():
    parser = argparse.ArgumentParser(
        description="Automatically update NPTv6 prefix when ISP changes delegated IPv6 prefix",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s pppoe0 MY_RULE
  %(prog)s pppoe0 MY_RULE -p 64
  %(prog)s pppoe1 OTHER_RULE -p 56
        """
    )
    parser.add_argument("interface", help="PPPoE interface name (e.g., pppoe0, pppoe1)")
    parser.add_argument("nptv6_rule", help="NPTv6 rule description (case-sensitive)")
    parser.add_argument("-p", "--prefix-length", type=int,
                        help="Force prefix length (e.g., 64, 56, 48). If not specified, uses delegated prefix as-is")

    args = parser.parse_args()

    interface = args.interface
    nptv6_rule_name = args.nptv6_rule
    force_prefix = args.prefix_length

    log_message(f"Starting IPv6 delegated prefix check for {interface}", nptv6_rule_name)

    current_prefix = get_delegated_prefix(interface, force_prefix, nptv6_rule_name)

    if not current_prefix:
        log_message(f"WARNING: Could not detect delegated IPv6 prefix on interface {interface}", nptv6_rule_name)
        sys.exit(1)

    log_message(f"Delegated prefix from /tmp: {current_prefix}", nptv6_rule_name)

    nptv6_prefix = get_current_nptv6_prefix(nptv6_rule_name, nptv6_rule_name)

    if nptv6_prefix:
        log_message(f"Current NPTv6 prefix in config: {nptv6_prefix}", nptv6_rule_name)

        if current_prefix == nptv6_prefix:
            log_message("Prefix matches NPTv6 config, no action needed", nptv6_rule_name)
            sys.exit(0)
        else:
            log_message(f"PREFIX MISMATCH DETECTED: NPTv6={nptv6_prefix} vs Delegated={current_prefix}", nptv6_rule_name)
    else:
        log_message(f"ERROR: NPTv6 rule '{nptv6_rule_name}' not found in config", nptv6_rule_name)
        log_message("No action taken. Please check the rule name (case-sensitive)", nptv6_rule_name)
        sys.exit(1)

    if update_nptv6_config(current_prefix, nptv6_rule_name, nptv6_rule_name):
        log_message(f"NPTv6 prefix updated successfully to: {current_prefix}", nptv6_rule_name)
    else:
        log_message("ERROR: Failed to update NPTv6 prefix", nptv6_rule_name)
        sys.exit(1)

if __name__ == "__main__":
    main()
