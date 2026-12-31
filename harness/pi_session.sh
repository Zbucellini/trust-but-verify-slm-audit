#!/usr/bin/env bash
# slm-auditor-bench - session conditions on the Pi 5 before a measurement session (protocol §6)
#
#   bash ~/harness/pi_session.sh
#
# Run once per session (after every reboot), before pi_run.sh. Everything it prints is also saved
# in ~/inference-prov/session-<date-time>.txt, copied to the laptop with the rest of inference-prov.
# It stops with code 1 if a condition is not met.
#   - fan curve: the [pi5] lines of config.txt and the trip points of thermal_zone0; the lowest
#     active trip must be 40 C (fan_temp0=40000, set 2026-12-02, agreed with the advisor 2026-12-03)
#   - zram swap: the four rpi-swap units masked for this boot only (--runtime, gone at reboot),
#     then swapoff; any service started later would otherwise re-create the swap through swap.target
#   - apt timers stopped (until the freeze; disabled for good at the freeze, protocol §9)
#   - governor "performance"
#   - state: temperature, throttling, clock, memory, pswpout
set -u
mkdir -p ~/inference-prov
OUT=~/inference-prov/session-$(date +%Y%m%d-%H%M%S).txt
exec > >(tee "$OUT") 2>&1
fail=0
echo "== $(date -Is) session start on $(hostname), kernel $(uname -r)"
echo "script: ${BASH_SOURCE[0]} sha256 $(sha256sum "${BASH_SOURCE[0]}" | cut -d' ' -f1)"

echo "== fan curve (config.txt) and thermal_zone0 trip points"
grep -A4 '^\[pi5\]' /boot/firmware/config.txt
lowest_active=""
for t in /sys/class/thermal/thermal_zone0/trip_point_*_temp; do
  n=${t%_temp}; typ=$(cat "${n}_type"); temp=$(cat "$t"); hyst=$(cat "${n}_hyst" 2>/dev/null || echo "?")
  echo "$(basename "$n"): type $typ, temp $temp, hyst $hyst"
  if [ "$typ" = "active" ] && { [ -z "$lowest_active" ] || [ "$temp" -lt "$lowest_active" ]; }; then lowest_active=$temp; fi
done
if [ "$lowest_active" != "40000" ]; then echo "FAIL: lowest active trip is ${lowest_active:-none}, expected 40000"; fail=1; fi

echo "== zram swap"
ZRAM_UNITS="systemd-zram-setup@zram0.service dev-zram0.swap rpi-zram-writeback.timer rpi-zram-writeback.service"
sudo systemctl mask --runtime $ZRAM_UNITS
for u in $ZRAM_UNITS; do echo "$u: $(systemctl is-enabled "$u" 2>/dev/null)"; done
sudo swapoff -a
sw=$(swapon --show --noheadings)
echo "swapon --show: [${sw}]"
[ -z "$sw" ] || { echo "FAIL: swap is still on"; fail=1; }

echo "== apt timers"
sudo systemctl stop apt-daily.timer apt-daily-upgrade.timer
for u in apt-daily.timer apt-daily-upgrade.timer rpi-zram-writeback.timer; do
  st=$(systemctl is-active "$u"); echo "$u: $st"
  [ "$st" != "active" ] || { echo "FAIL: $u is active"; fail=1; }
done

echo "== governor"
echo performance | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor >/dev/null
gov=$(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor); echo "governor: $gov"
[ "$gov" = "performance" ] || { echo "FAIL: governor is $gov"; fail=1; }

echo "== state"
vcgencmd measure_temp; vcgencmd get_throttled; vcgencmd measure_clock arm
free -m | sed -n 2p; grep pswpout /proc/vmstat
echo "== $(date -Is) $([ $fail -eq 0 ] && echo 'session ready' || echo 'NOT ready'); saved in $OUT"
exit $fail
