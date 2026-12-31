# The normal Safari opens local files, as after a double click.
shot() { screencapture -x /tmp/$1.png && sips -s format jpeg -s formatOptions 50 -Z 1100 /tmp/$1.png --out /tmp/$1.jpg > /dev/null && echo "PICTURE $1" && base64 -i /tmp/$1.jpg | fold -w 3000 && echo "END $1"; }
mkdir -p ~/Downloads/work && cp check/store.html ~/Downloads/work/
pip install -q . && offline-annotator make examples/harmful-en/messages.csv --project examples/harmful-en/project.toml --out ~/Downloads/work/messages.html
open -a Safari ~/Downloads/work/store.html; sleep 6; shot one
osascript -e 'tell application "Safari" to quit' || killall Safari
sleep 3
open -a Safari ~/Downloads/work/store.html; sleep 6; shot two
open -a Safari ~/Downloads/work/messages.html; sleep 5; shot three
