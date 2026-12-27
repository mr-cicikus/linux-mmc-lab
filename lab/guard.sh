# source me: waits while on battery below MINBAT percent, or while the CPU is too hot
guard() {
  local c s t
  while :; do
    c=$(cat /sys/class/power_supply/BAT*/capacity | head -1); s=$(cat /sys/class/power_supply/BAT*/status | head -1)
    t=$(sensors 2>/dev/null | awk '/Tctl/{gsub(/[^0-9.]/,"",$2); print int($2)}')
    if [ "$s" = Discharging ] && [ "$c" -lt "${MINBAT:-20}" ]; then echo "PAUSED battery=$c%"; [ -n "${NOWAIT:-}" ] && return 1; sleep 30; continue; fi
    if [ "${t:-0}" -ge 93 ]; then echo "PAUSED temp=$t"; sleep 10; continue; fi
    return 0
  done
}
