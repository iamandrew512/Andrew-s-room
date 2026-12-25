S=/tmp/claude-0/s/317301363201/scratchpad; V=$S/venv/bin/python; cd /home/user/Andrew-s-room
P=$(pgrep -f "$S/clip.py 5"); [ -n "$P" ] && kill -STOP $P; trap '[ -n "$P" ] && kill -CONT $P' EXIT
printf '%s\n' "$@" | xargs -d '\n' -P 4 -I{} sh -c "$V $S/t360.py {} > \"$S/t360/{}.log\" 2>&1"
grep -hE "Error|line [0-9]" $S/t360/*.log | grep -v CUEW
