"""Build radar.html from radar.src.html by inlining the official Emma logo and smiley as data URIs."""
import base64, os
R = os.path.dirname(os.path.abspath(__file__))
def uri(path, replace=None):
    s = open(os.path.join(R, "assets", path), encoding="utf-8").read()
    if replace: s = s.replace(*replace)
    return "data:image/svg+xml;base64," + base64.b64encode(s.encode()).decode()
src = open(os.path.join(R, "radar.src.html"), encoding="utf-8").read()
src = src.replace("%%LOGO%%", uri("Logo Orange.svg")).replace("%%SMILEY%%", uri("Smiley_02.svg", ("#FF8900", "#FFFFFF")))
open(os.path.join(R, "radar.html"), "w", encoding="utf-8").write(src)
print("built", len(src), "bytes")
