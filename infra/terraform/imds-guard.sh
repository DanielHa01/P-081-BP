#!/bin/sh
set -eu

chain=GSM08-IMDS
if ! iptables -w -t mangle -S "$chain" >/dev/null 2>&1; then
  iptables -w -t mangle -N "$chain"
fi
if ! iptables -w -t mangle -C "$chain" -j DROP 2>/dev/null; then
  iptables -w -t mangle -A "$chain" -j DROP
fi
if ! iptables -w -t mangle -C "$chain" -i br-gsm08-imds -s 172.29.250.2/32 -j RETURN 2>/dev/null; then
  iptables -w -t mangle -I "$chain" 1 -i br-gsm08-imds -s 172.29.250.2/32 -j RETURN
fi
if ! iptables -w -t mangle -C FORWARD -d 169.254.169.254/32 -j "$chain" 2>/dev/null; then
  iptables -w -t mangle -I FORWARD 1 -d 169.254.169.254/32 -j "$chain"
fi
