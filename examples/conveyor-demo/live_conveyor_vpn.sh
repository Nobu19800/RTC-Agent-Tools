#!/usr/bin/env bash
# Start only the tunnel interface owned by this run. Reuse an active link.
set -eo pipefail
side=$1
if [[ $side == local ]]; then
    local_ip=10.203.77.1
    peer_ip=10.203.77.2
    peer_key=P0J0piRAvTDaj0HjatpGXsD2H8Aa+g0FKX/STsmLvhU=
    private=/etc/rtc-agv-wg/private
    wg=$(command -v wg)
else
    local_ip=10.203.77.2
    peer_ip=10.203.77.1
    peer_key=BKACeb7NjIqp/y2G9NNiFjn3RE4+dRkJlPsSNCLG+1M=
    dir="$HOME/.local/share/rtc-agv-wg"
    private="$dir/private"
    wg="$dir/usr/bin/wg"
fi
if ip -4 -o addr show | awk '{print $4}' | cut -d/ -f1 | grep -Fxq "$local_ip"; then
    exit 0
fi
iface=wgconv
sudo -n test -r "$private"
if [[ $side == local ]]; then
    sudo -n ip link add "$iface" type wireguard
else
    [[ ! -e /sys/class/net/$iface ]]
    sudo -n "$dir/wireguard" -f "$iface" >&2 &
fi
cleanup_vpn() { sudo -n ip link del "$iface" 2>/dev/null || true; }
trap cleanup_vpn EXIT
for _ in {1..50}; do
    [[ -e /sys/class/net/$iface ]] && break
    sleep .1
done
sudo -n ip addr add "$local_ip/24" dev "$iface"
sudo -n ip link set "$iface" mtu 1200 up
if [[ $side == local ]]; then
    sudo -n "$wg" set "$iface" private-key "$private" peer "$peer_key" allowed-ips "$peer_ip/32" endpoint 192.168.0.3:51829 persistent-keepalive 15
else
    sudo -n timeout 5 "$wg" set "$iface" listen-port 51829 private-key "$private" peer "$peer_key" allowed-ips "$peer_ip/32" || [[ $? == 124 ]]
fi
trap - EXIT
printf "%s\n" "$iface"
