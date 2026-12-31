set -eu
for i in $(seq 1 120);do
 if [ "$(systemctl show tsrfocus-all -p ActiveState --value)" != active ];then break;fi
 sleep 2
done
test -s inventory.local
touch scan.done
for i in $(seq 1 80);do
 if [ "$(systemctl show tsrfocus-allscore2 -p ActiveState --value)" != active ];then break;fi
 sleep 2
done
bash run.sh -c 'from pathlib import Path; files={p.stem for p in Path("crop").glob("all_*.png")};missing=files-{p.stem for p in Path("scores").glob("all_*.npz")};print("missing",len(missing));assert not missing'
bash run.sh learn35.py
bash run.sh report35.py
bash run.sh classify35.py crop/user_ad.png crop/user_rock.png crop/user_cona.png
