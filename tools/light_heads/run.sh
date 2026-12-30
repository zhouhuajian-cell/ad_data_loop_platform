set -eu
cores=$1; shift
umask 077
test "$(findmnt -T . -no FSTYPE)" = ext4
test "$(findmnt -T /mnt/logs_new -no SOURCE)" = //192.168.20.206/logs_new
mount -o remount,bind,ro /mnt/logs_new
findmnt -T /mnt/logs_new -no VFS-OPTIONS | grep -E '^ro,'
exec ionice -c3 nice -n 19 taskset -c "$cores" /opt/ad_mining/venv/bin/python -Bu "$@"
