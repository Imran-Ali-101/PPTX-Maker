import json
import math
import os
import re
import time
import urllib.request
from http.server import BaseHTTPRequestHandler

MAX_BODY = 2_000_000
MAX_SLIDES = 200
MAX_ITEMS = 400
MAX_TEXT = 8000

EFF = {"fade": (10, True), "appear": (1, False)}
DIRS = ("l", "r", "u", "d")
NS_MC = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
NS_P14 = 'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"'
NS_P159 = 'xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main"'


def _hv(d):
    return "vert" if d in ("l", "r") else "horz"


def _io(d):
    return "in" if d in ("l", "u") else "out"


def _lr(d):
    return "r" if d == "r" else "l"


def _corner(d):
    return {"l": "ld", "r": "ru", "u": "lu", "d": "rd"}[d]


TRANS = {
    "none": lambda d: "",
    # Subtle
    "fade": lambda d: "<p:fade/>",
    "morph": lambda d: '<p159:morph option="byObject"/>',
    "cut": lambda d: "<p:cut/>",
    "cutblack": lambda d: '<p:cut thruBlk="1"/>',
    "fadeblack": lambda d: '<p:fade thruBlk="1"/>',
    "push": lambda d: f'<p:push dir="{d}"/>',
    "wipe": lambda d: f'<p:wipe dir="{d}"/>',
    "cover": lambda d: f'<p:cover dir="{d}"/>',
    "pull": lambda d: f'<p:pull dir="{d}"/>',
    "split": lambda d: f'<p:split orient="{_hv(d)}" dir="{_io(d)}"/>',
    "randomBar": lambda d: f'<p:randomBar dir="{_hv(d)}"/>',
    "shape_circle": lambda d: "<p:circle/>",
    "shape_diamond": lambda d: "<p:diamond/>",
    "shape_plus": lambda d: "<p:plus/>",
    "wedge": lambda d: "<p:wedge/>",
    "wheel": lambda d: '<p:wheel spokes="4"/>',
    "zoom": lambda d: f'<p:zoom dir="{_io(d)}"/>',
    # Exciting
    "dissolve": lambda d: "<p:dissolve/>",
    "checker": lambda d: f'<p:checker dir="{_hv(d)}"/>',
    "blinds": lambda d: f'<p:blinds dir="{_hv(d)}"/>',
    "comb": lambda d: f'<p:comb dir="{_hv(d)}"/>',
    "strips": lambda d: f'<p:strips dir="{_corner(d)}"/>',
    "newsflash": lambda d: "<p:newsflash/>",
    "random": lambda d: "<p:random/>",
    "vortex": lambda d: f'<p14:vortex dir="{d}"/>',
    "switch": lambda d: f'<p14:switch dir="{_lr(d)}"/>',
    "flip": lambda d: f'<p14:flip dir="{_lr(d)}"/>',
    "ripple": lambda d: '<p14:ripple dir="center"/>',
    "honeycomb": lambda d: "<p14:honeycomb/>",
    "prism": lambda d: "<p14:prism/>",
    "doors": lambda d: f'<p14:doors dir="{_hv(d)}"/>',
    "window": lambda d: f'<p14:window dir="{_hv(d)}"/>',
    "ferris": lambda d: f'<p14:ferris dir="{_lr(d)}"/>',
    "gallery": lambda d: f'<p14:gallery dir="{_lr(d)}"/>',
    "conveyor": lambda d: f'<p14:conveyor dir="{_lr(d)}"/>',
    "pan": lambda d: f'<p14:pan dir="{d}"/>',
    "glitter": lambda d: f'<p14:glitter pattern="diamond" dir="{d}"/>',
    "warp": lambda d: f'<p14:warp dir="{_io(d)}"/>',
    "flythrough": lambda d: f'<p14:flythrough dir="{_io(d)}"/>',
    "flash": lambda d: "<p14:flash/>",
    "shred": lambda d: f'<p14:shred pattern="strip" dir="{_io(d)}"/>',
    "reveal": lambda d: f'<p14:reveal dir="{_lr(d)}"/>',
}


def num(v, d=0.0, lo=-1e6, hi=1e6):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    if not math.isfinite(v):
        return d
    return max(lo, min(hi, v))


def pick(v, allowed, d):
    return v if isinstance(v, str) and v in allowed else d


def hex_of(s):
    n = re.findall(r"[\d.]+", str(s))[:3]
    if len(n) < 3:
        return "000000"
    return "".join(format(int(min(255, max(0, num(v))) + 0.5), "02x") for v in n)


def px(v):
    return v / 96


# ---------- input cleaning ----------
def clean_settings(g):
    g = g if isinstance(g, dict) else {}
    return {
        "anim": pick(g.get("anim"), EFF, "fade"),
        "dur": num(g.get("dur"), 0.5, 0, 60),
        "delay": num(g.get("delay"), 0, 0, 60),
        "group": pick(g.get("group"), ("after", "click"), "after"),
        "same": pick(g.get("same"), ("with", "after"), "with"),
        "trans": pick(g.get("trans"), TRANS, "fade"),
        "dir": pick(g.get("dir"), DIRS, "l"),
        "tdur": num(g.get("tdur"), 1, 0.1, 10),
        "auto": num(g.get("auto"), 0, 0, 3600),
        "first": bool(g.get("first")),
    }


def clean_item(i, it):
    it = it if isinstance(it, dict) else {}
    return {
        "i": i,
        "t": str(it.get("t", "text"))[:20],
        "o": num(it.get("o"), 0, 0, 10000),
        "x": num(it.get("x")),
        "y": num(it.get("y")),
        "w": num(it.get("w"), 0, 0, 100000),
        "h": num(it.get("h"), 0, 0, 100000),
        "text": str(it.get("text", ""))[:MAX_TEXT],
        "fs": num(it.get("fs"), 16, 1, 1000),
        "b": bool(it.get("b")),
        "c": str(it.get("c", ""))[:60],
        "al": str(it.get("al", ""))[:12],
        "ff": str(it.get("ff", ""))[:200],
    }


# ---------- animation engine ----------
def configs(items, g):
    grp = {}
    for it in items:
        if it["o"] > 0:
            grp.setdefault(it["o"], []).append(it)
    cfg = {}
    for gi, o in enumerate(sorted(grp)):
        for k, it in enumerate(grp[o]):
            cfg[it["i"]] = {
                "order": o,
                "anim": g["anim"],
                "dur": g["dur"],
                "trig": g["same"] if k else (g["group"] if gi else "click"),
                "delay": 0 if k else g["delay"],
            }
    return cfg


def eff(sp, anim, dur, delay, node, ids):
    pid, fx = EFF.get(anim, EFF["fade"])
    c, d, e = ids
    fx_xml = (
        f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{e}" dur="{int(dur * 1000)}"/>'
        f'<p:tgtEl><p:spTgt spid="{sp}"/></p:tgtEl></p:cBhvr></p:animEffect>'
    ) if fx else ""
    return (
        f'<p:par><p:cTn id="{c}" presetID="{pid}" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="{node}">'
        f'<p:stCondLst><p:cond delay="{int(delay * 1000)}"/></p:stCondLst><p:childTnLst>'
        f'<p:set><p:cBhvr><p:cTn id="{d}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{sp}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="visible"/></p:to></p:set>{fx_xml}</p:childTnLst></p:cTn></p:par>'
    )


def timing(seq):
    clicks = []
    for e in seq:
        if e["trig"] == "click" or not clicks:
            clicks.append([[e]])
        elif e["trig"] == "with":
            clicks[-1][-1].append(e)
        else:
            clicks[-1].append([e])
    n = [2]

    def nid():
        n[0] += 1
        return n[0]

    body, bld = "", ""
    for click in clicks:
        a = nid()
        inner, off = "", 0.0
        for gi, grp in enumerate(click):
            b = nid()
            effs = ""
            for ei, e in enumerate(grp):
                node = "withEffect" if ei else ("afterEffect" if gi else "clickEffect")
                sp = f"@@{e['idx']}@@"  # the browser swaps this for the real shape id
                effs += eff(sp, e["anim"], e["dur"], e["delay"], node, (nid(), nid(), nid()))
                if e["text"]:
                    bld += f'<p:bldP spid="{sp}" grpId="0"/>'
            inner += (
                f'<p:par><p:cTn id="{b}" fill="hold"><p:stCondLst><p:cond delay="{int(off * 1000)}"/></p:stCondLst>'
                f'<p:childTnLst>{effs}</p:childTnLst></p:cTn></p:par>'
            )
            off += max(e["delay"] + (0 if e["anim"] == "appear" else e["dur"]) for e in grp)
        body += (
            f'<p:par><p:cTn id="{a}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
            f'<p:childTnLst>{inner}</p:childTnLst></p:cTn></p:par>'
        )
    bld_xml = f"<p:bldLst>{bld}</p:bldLst>" if bld else ""
    return (
        '<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        f'{body}</p:childTnLst></p:cTn>'
        '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        f'</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>{bld_xml}</p:timing>'
    )


def transition(n, g):
    kind = "none" if (n == 1 and g["first"]) else g["trans"]
    if kind == "none" and not g["auto"]:
        return ""
    spd = "fast" if g["tdur"] < 0.75 else "slow" if g["tdur"] > 1.5 else "med"
    adv = f' advTm="{int(g["auto"] * 1000)}"' if g["auto"] else ""
    inner = TRANS[kind](g["dir"])
    if kind == "none":
        return f'<p:transition spd="{spd}"{adv}></p:transition>'
    req = "p159" if kind == "morph" else "p14"
    ms = int(g["tdur"] * 1000)
    return (
        f'<mc:AlternateContent {NS_MC}><mc:Choice {NS_P14} {NS_P159} Requires="{req}">'
        f'<p:transition spd="{spd}" p14:dur="{ms}"{adv}>{inner}</p:transition></mc:Choice>'
        f'<mc:Fallback><p:transition spd="{spd}"{adv}><p:fade/></p:transition></mc:Fallback>'
        f'</mc:AlternateContent>'
    )


# ---------- layout -> shape instructions ----------
def shape_of(it):
    if it["t"] in ("eq", "img"):
        return {"k": "i", "x": px(it["x"]), "y": px(it["y"]), "w": px(it["w"]), "h": px(it["h"])}
    al = it["al"]
    sh = 0.025 if al == "center" else 0.05 if al == "right" else 0
    face = it["ff"].split(",")[0].strip().replace('"', "").replace("'", "")
    return {
        "k": "t",
        "text": " ".join(it["text"].split()),
        "o": {
            "x": px(it["x"] - it["w"] * sh),
            "y": px(it["y"]),
            "w": px(it["w"] * 1.05),
            "h": px(it["h"]),
            "margin": 0,
            "valign": "top",
            "align": al if al in ("center", "right") else "left",
            "fontSize": it["fs"] * 0.75,
            "bold": it["b"],
            "color": hex_of(it["c"]),
            "fontFace": face,
        },
    }


def build_plan(body):
    gl = clean_settings(body.get("g"))
    slides = body.get("slides")
    if not isinstance(slides, list) or not 0 < len(slides) <= MAX_SLIDES:
        raise ValueError("Invalid slide list")
    out = []
    for n, sl in enumerate(slides, 1):
        sl = sl if isinstance(sl, dict) else {}
        g = clean_settings(sl["g"]) if isinstance(sl.get("g"), dict) else gl
        raw = sl.get("items") or []
        if not isinstance(raw, list) or len(raw) > MAX_ITEMS:
            raise ValueError(f"Slide {n}: too many elements")
        items = [clean_item(i, it) for i, it in enumerate(raw)]
        cfg = configs(items, g)
        shapes, seq = [], []
        for it in items:
            shapes.append(shape_of(it))
            c = cfg.get(it["i"])
            if c:
                seq.append({**c, "idx": it["i"], "text": it["t"] == "text"})
        seq.sort(key=lambda e: e["order"])
        out.append({
            "bg": hex_of(sl.get("bg") or "rgb(255,255,255)"),
            "shapes": shapes,
            "inject": transition(n, g) + (timing(seq) if seq else ""),
        })
    return {"slides": out}


# ---------- optional rate limit (Upstash Redis REST) ----------
def rate_ok(ip):
    url = os.environ.get("UPSTASH_REDIS_REST_URL")
    tok = os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    if not url or not tok:
        return True
    key = f"pm:{ip}:{int(time.time() // 60)}"
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/pipeline",
            data=json.dumps([["INCR", key], ["EXPIRE", key, 90]]).encode(),
            headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=2) as r:
            res = json.loads(r.read())
        return int(res[0]["result"]) <= int(os.environ.get("RATE_LIMIT", "20"))
    except Exception:
        return True  # if Redis is down, do not block real users


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):  # warm-up ping
        self._send(200, {"ok": True})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                return self._send(413, {"error": "Request too large"})
            ip = (self.headers.get("x-forwarded-for") or "unknown").split(",")[0].strip()
            if not rate_ok(ip):
                return self._send(429, {"error": "Too many requests, try again in a minute"})
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                raise ValueError("Invalid request")
            self._send(200, build_plan(body))
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception:
            self._send(500, {"error": "Server error"})