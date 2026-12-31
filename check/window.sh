# The normal Safari opens local files, as after a double click.
shot() { screencapture -x /tmp/$1.png && sips -s format jpeg -s formatOptions 50 -Z 1000 /tmp/$1.png --out /tmp/$1.jpg > /dev/null && echo "PICTURE $1" && base64 -i /tmp/$1.jpg | fold -w 3000 && echo "END $1"; }
W=~/Downloads/work; mkdir -p $W; U=file://$HOME/Downloads/work
pip install -q .
offline-annotator make examples/harmful-en/messages.csv --project examples/harmful-en/project.toml --out $W/messages.html
python - <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
from tests.test_browser import ALONE
w = os.path.expanduser("~/Downloads/work/"); t = open(w + "messages.html", encoding="utf-8").read()
def write(name, script): open(w + name, "w", encoding="utf-8").write(t.replace("<head>", script, 1))
look = "<script>addEventListener('load', () => setTimeout(() => document.getElementById('note').scrollIntoView({block: 'center'}), 1500))</script>"
write("alone99.html", ALONE % 99 + look)
write("save.html", """<head><script>addEventListener("load", () => setTimeout(() => {
  const w = document.getElementById("who"); w.value = "KN"; w.dispatchEvent(new Event("input"));
  document.getElementById("save").click(); document.getElementById("note").scrollIntoView({block: "center"});
}, 1500));</script>""")
PY
open -a Safari $W/messages.html; sleep 9; shot normal
open -a Safari $W/alone99.html; sleep 5; shot never
open -a Safari $W/save.html; sleep 5; shot save
ls -l ~/Downloads ~/Downloads/work
for f in ~/Downloads/*.json*; do echo "SAVED $f"; head -c 300 "$f"; echo; done
