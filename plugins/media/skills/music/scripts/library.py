"""Library: music the skill did not compose, fitted to the cut, its licence and credit recorded.
Two sources: tracks it finds through free public APIs, offered as samples first: Openverse (Creative
Commons music from Jamendo, Freesound, ccMixter, Wikimedia), the Internet Archive (its netlabel
releases; with --community, also anyone's uploads, whose licences are often wrong), Wikimedia
Commons, and Jamendo (with the user's free client ID in JAMENDO_CLIENT_ID); and a track the user downloaded themselves (YouTube Audio Library, or any
track they hold the rights to).

    <venv python> -I library.py search "<words>" --out <dir> [spec.json | --duration S] [--n 4]
                                       [--seconds 20] [--pick 1,3] [--from openverse,archive,commons,jamendo] [--community]
    <venv python> -I library.py approve <dir>/<track folder>
    <venv python> -I library.py fit <dir>/<track folder> (<spec.json> | --duration S) --out <dir> [--start S] [--end fade]
    <venv python> -I library.py fit <track.mp3|wav> (<spec.json> | --duration S) --out <dir>
                                    --licence standard|cc-by|cc0|own [--credit "text"] [--source "text"]
                                    [--start S] [--end fade|natural]
    ... fit ... --phrases "0-48,16-48,48-end"
    <venv python> -I library.py analyse <track.mp3|wav>

search: music, from every provider (--from narrows it), whose licence lets a video use it, edited and on any platform, commercial
  included: CC BY, CC0 and public domain only (no NC, ND or SA). Tracks shorter than about half the
  cut are skipped; one track a creator. Each track is downloaded into <dir>/<n>-<title>/ with
  track.<ext>, meta.json (title, creator, licence, links, the attribution) and sample.wav, an
  excerpt of --seconds (from a third of the way in, faded, -16 LUFS) for the user to listen to.
  --pick 1,3 downloads only those results of the listing (a search is printed first in any case).
approve: records the user's pick (approved.json in the track folder). fit refuses a searched track
  without it: no full track before the user has listened to its sample and picked it.
fit: the track at the cut's exact `duration`. Longer than the cut: one edit takes the excess out of
  the middle, cutting on a beat and resuming where the rhythm pattern and the sound match best
  (aligned to the frame, 0.15 s crossfade), so the track keeps its own intro and ending. Shorter: a
  stretch of the middle whose end flows back into its start is repeated, the surplus trimmed the
  same way; but with --start, the start first moves earlier if the track has the music. Each edit reports its rhythm match (1 = the same groove on both sides). `--end fade`
  fades the last 3 s instead of keeping the track's ending. -> <dir>/music.wav (-16 LUFS),
  music.json (bpm, bars, the edits, the licence and credit), the pictures, and credit.txt when the
  licence needs a credit. For a file of the user's, `--licence` is required and `cc-by` needs
  `--credit`; a folder from `search` brings its own.
  `--phrases`: the stretches to play, by bar number (`analyse` numbers them; 0 is the file's start, "end" its
  end), instead of the automatic edit. A steady beat can still hide a melody cut in two: join only where a
  phrase starts (most often every 8 bars). Longer than the cut: it fades out; shorter: silence follows.
analyse: tempo, beats and downbeats (bar starts), loudness.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music as M  # noqa: E402
import numpy as np  # noqa: E402
from aerial import decode  # noqa: E402

SR = M.SR
HOP = 512


def onset_env(x):
    """Spectral-flux onset strength, one value per HOP samples."""
    mono = x.mean(axis=0)
    N = 2048
    nf = max(1, (len(mono) - N) // HOP)
    fr = np.lib.stride_tricks.sliding_window_view(mono, N)[::HOP][:nf] * np.hanning(N)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 20)
    flux = np.maximum(np.diff(S, axis=0, prepend=S[:1]), 0).sum(axis=1)
    flux -= np.convolve(flux, np.ones(16) / 16, mode="same")
    flux = np.maximum(flux, 0)
    f = np.fft.rfftfreq(N, 1 / SR)
    low = np.maximum(np.diff(S[:, f < 150], axis=0, prepend=S[:1, f < 150]), 0).sum(axis=1)
    return flux / (flux.max() + 1e-9), low / (low.max() + 1e-9)


def tempo(env, lo=60, hi=180):
    """The beat period (in frames) from the onset envelope's autocorrelation, favouring 80-140 bpm."""
    fps = SR / HOP
    e = env - env.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1:]
    best, bp = None, None
    for bpm in np.arange(lo, hi, 0.25):
        p = fps * 60 / bpm
        idx = [p, 2 * p, 4 * p]
        v = sum(np.interp(i, np.arange(len(ac)), ac) for i in idx if i < len(ac))
        v *= np.exp(-0.5 * (np.log2(bpm / 110) / 0.9) ** 2)
        if best is None or v > best:
            best, bp = v, bpm
    return bp


def beats(env, low, bpm, n_samples):
    """The beat grid: the tempo (refined) and phase with the most onset energy on the beats, the
    low-end attacks (the kick) weighing most so an offbeat bass or hat does not pull the grid onto
    the offbeats; downbeats: the phase of four whose beats carry the most low-end attacks."""
    fps = SR / HOP
    w = env + 2.0 * low
    idx = np.arange(len(w))
    best = None
    for b in np.arange(bpm - 0.6, bpm + 0.61, 0.05):
        p = fps * 60 / b
        for ph in np.arange(0, p, 0.25):
            s = np.interp(np.arange(ph, len(w), p), idx, w).mean()
            if best is None or s > best[0]:
                best = (s, b, ph)
    _, bpm, ph = best
    p = fps * 60 / bpm
    bt = (np.arange(ph, len(w), p) * HOP + 1024) / SR  # a frame's time is its window's centre
    bt = bt[bt < n_samples / SR]
    lows = np.interp((bt * SR - 1024) / HOP, idx, low)
    k = int(np.argmax([lows[i::4].sum() for i in range(4)]))
    return bpm, bt, bt[k::4]


def analyse(path):
    x = decode(path)
    env, low = onset_env(x)
    bpm = tempo(env)
    bpm, bt, bars = beats(env, low, bpm, x.shape[1])
    lufs, pk = M.loudness(path)
    return x, {"bpm": round(float(bpm), 2), "duration": round(x.shape[1] / SR, 3), "beats": [round(float(b), 3) for b in bt],
               "bars": [round(float(b), 3) for b in bars], "lufs": lufs, "peak": pk}


def likeness(x, a, b, w=0.5):
    """How alike the music sounds just before a and just before b (lower is better): an edit from
    a to b keeps what precedes a and continues with what follows b."""
    def spec(t):
        i = int(t * SR)
        seg = x[:, max(0, i - int(w * SR)):i].mean(axis=0)
        if len(seg) < 256:
            return None
        S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 4096))
        return np.log1p(S[:400])
    sa, sb = spec(a), spec(b)
    if sa is None or sb is None:
        return 1e9
    return float(np.mean((sa - sb) ** 2))


def xfade_join(a, b, n):
    n = min(n, a.shape[1], b.shape[1])
    r = np.linspace(0, 1, n)
    mid = a[:, -n:] * np.cos(r * np.pi / 2) + b[:, :n] * np.sin(r * np.pi / 2)
    return np.concatenate([a[:, :-n], mid, b[:, n:]], axis=1)


def align(env, a, b, fps, w=2.0, slack=0.4):
    """Where the music after b lines up best with the music after a (the rhythm continues across
    the edit): b moved by up to `slack` s to maximise the onset-pattern correlation. -> (b, corr)."""
    fa, fb, W, S = int(a * fps), int(b * fps), int(w * fps), int(slack * fps)
    if fa - W < 0 or fa + W >= len(env):
        return b, -1.0
    ref = env[fa - W:fa + W] - env[fa - W:fa + W].mean()
    best = (-2.0, fb)
    for lag in range(-S, S + 1):
        j = fb + lag
        if j - W < 0 or j + W >= len(env):
            continue
        seg = env[j - W:j + W] - env[j - W:j + W].mean()
        c = float(np.dot(ref, seg) / (np.linalg.norm(ref) * np.linalg.norm(seg) + 1e-9))
        if c > best[0]:
            best = (c, j)
    return best[1] / fps, best[0]


def play_phrases(x, bars, spec):
    """The stretches "0-48,16-48,48-end" (bar numbers) one after the other, 40 ms crossfades → (sound, joins)."""
    L, xf = x.shape[1] / SR, int(0.04 * SR)

    def at(b):
        if b == "end":
            return L
        if not b.isdigit() or int(b) >= len(bars):
            sys.exit(f"--phrases: no bar {b!r}, this track has bars 0 to {len(bars) - 1}, and \"end\"")
        return bars[int(b)] if int(b) else 0.0

    y, joins = None, []
    for part in spec.split(","):
        ends = part.strip().split("-")
        if len(ends) != 2 or at(ends[1]) <= at(ends[0]):
            sys.exit(f"--phrases: {part!r} should be <first bar>-<bar it stops before>")
        a, b = (int(at(e) * SR) for e in ends)
        if y is None:
            y = x[:, a:b + xf // 2]
        else:
            joins.append((y.shape[1] - xf // 2) / SR)
            y = xfade_join(y, x[:, max(0, a - xf // 2):b + xf // 2], xf)
    return y, joins


def fit(path, dur, out_dir, licence, credit, source, start, end, meta=None, phrases=None):
    x, info = analyse(path)
    if phrases:
        x, joins = play_phrases(x, info["bars"], phrases)
        total = x.shape[1] / SR
        print(f"phrases {phrases}: {total:.2f} s for a cut of {dur:.2f} s, joins at "
              + (", ".join(f"{j:.2f}" for j in joins) or "none"))
        end = "fade" if total > dur + 0.05 else end
    elif start:
        # too short from there, with unused music before it: start earlier, rather than repeat a stretch
        short = dur - (x.shape[1] / SR - start)
        if short > 0.05 and end != "fade":
            moved = max(0.0, start - short)
            print(f"  start moved from {start:.2f} to {moved:.2f} s: the track has the music, so nothing is repeated")
            start = moved
        x = x[:, int(start * SR):]
    env, low = onset_env(x)
    fps = SR / HOP
    L = x.shape[1] / SR
    xf = int(0.15 * SR)
    edits = []
    grid = [b - start for b in info["beats"] if b >= start]
    if phrases:
        edits.append({"phrases": phrases, "joins": [round(j, 3) for j in joins], "music": round(L, 3)})
        y = x
    elif abs(L - dur) < 0.05 or end == "fade":
        y = x[:, :int(dur * SR)]
        if y.shape[1] < int(dur * SR):
            y = np.pad(y, ((0, 0), (0, int(dur * SR) - y.shape[1])))
    elif L > dur:
        # one edit in the middle: cut at a (a beat), resume at b ~ a + excess where the rhythm and
        # the sound match best; what is left over is trimmed from the end's silence or faded
        excess = L - dur
        cands = []
        for a in grid:
            if a < 0.2 * L or a + excess > 0.85 * L:
                continue
            b, c = align(env, a, a + excess, fps)
            cands.append((likeness(x, a, b) - 4 * c + 2 * abs(b - a - excess), a, b, c))
        if cands:
            _, a, b, c = min(cands)
            y = xfade_join(x[:, :int(a * SR) + xf // 2], x[:, int(b * SR) - xf // 2:], xf)
            edits.append({"cut": round(a, 3), "resume": round(b, 3), "removed": round(b - a, 3), "rhythmMatch": round(c, 2)})
        else:
            y = x[:, :int(dur * SR)]
            end = "fade"
            edits.append({"note": "no edit point matched: kept the start and faded out"})
    else:
        # repeat a stretch of the middle: its end must flow back into its start
        need = dur - L
        best = None
        mids = [g for g in grid if 0.2 * L < g < 0.8 * L]
        for i, a in enumerate(mids[::2]):
            for b0 in mids[i * 2 + 1:]:
                if b0 - a < 4:
                    continue
                b, c = align(env, a, b0, fps, slack=0.25)
                if b - a < 4:
                    continue
                k = int(np.ceil(need / (b - a)))
                sc = likeness(x, b, a) - 4 * c + 0.02 * k
                if best is None or sc < best[0]:
                    best = (sc, a, b, k, c)
        if best:
            _, a, b, k, c = best
            head = x[:, :int(b * SR) + xf // 2]
            loop = x[:, int(a * SR) - xf // 2:int(b * SR) + xf // 2]
            y = head
            for _ in range(k - 1):
                y = xfade_join(y, loop, xf)
            y = xfade_join(y, x[:, int(a * SR) - xf // 2:], xf)
            edits.append({"repeat": [round(a, 3), round(b, 3)], "times": k, "rhythmMatch": round(c, 2)})
            over = y.shape[1] / SR - dur
            if over > 0.05:  # one more edit takes the surplus out of the repeated stretch
                cut = b + (k - 1) * (b - a)
                env_y, _ = onset_env(y)
                y = xfade_join(y[:, :int((cut - over) * SR) + xf // 2], y[:, int(cut * SR) - xf // 2:], xf)
                c = align(env_y, cut - over, cut, fps, slack=0)[1]
                edits.append({"trimmed": round(over, 3), "at": round(cut - over, 3), "rhythmMatch": round(c, 2)})
        else:
            y = np.pad(x, ((0, 0), (0, int(need * SR))))
            edits.append({"note": "too short and no repeatable stretch: padded with silence"})
    n = int(round(dur * SR))
    y = y[:, :n] if y.shape[1] >= n else np.pad(y, ((0, 0), (0, n - y.shape[1])))
    if end == "fade":
        f = min(n, int(3 * SR))
        y[:, -f:] *= np.linspace(1, 0, f) ** 1.5
    else:
        f = min(n, int(0.3 * SR))
        y[:, -f:] *= np.linspace(1, 0, f)
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "music.wav")
    M.write_wav(wav, np.clip(y, -1, 1))
    lufs, _ = M.loudness(wav)
    y *= 10 ** ((-16 - lufs) / 20)
    y = M.limit(y)
    M.write_wav(wav, y)
    lufs, pk = M.loudness(wav)
    M.pictures(wav, out_dir)
    rep = {"style": "library", "source": source or os.path.basename(path), "file": os.path.abspath(path),
           "licence": licence, "credit": credit, "bpm": info["bpm"], "duration": dur, "start": start, "end": end,
           "edits": edits, "trackBars": info["bars"], "lufs": lufs, "peak": pk}
    if meta:
        rep["library"] = {k: meta.get(k) for k in ("id", "title", "creator", "licence", "licenseUrl", "landing", "file")}
    json.dump(rep, open(os.path.join(out_dir, "music.json"), "w", encoding="utf-8"), indent=1)
    if credit:
        open(os.path.join(out_dir, "credit.txt"), "w", encoding="utf-8").write(credit.strip() + "\n")
    print(f"{rep['source']}: {info['bpm']} bpm, {L:.1f} s -> {dur:.2f} s, edits {edits}")
    print(f"  {lufs:.1f} LUFS, peak {pk:.1f} dBFS -> {wav}")
    weak = [e for e in edits if e.get("rhythmMatch", 1) < 0.6]
    if weak:
        print("  WARNING: an edit's rhythm match is under 0.6 (free tempo, or music that never repeats): "
              "have the user listen to it, or use --end fade (no edit, a fade at the end) or another --start")
    if licence == "standard":
        print("  licence: YouTube Audio Library standard: for videos on YouTube; check the track's terms in "
              "Studio before using it on another platform")
    if licence in ("cc0", "pdm"):
        print("  licence: public domain / CC0: no credit needed (a line crediting the creator is still kind)")
    if licence == "cc-by":
        print(f"  licence: CC BY: put the credit in the description of every video that uses it ({os.path.join(out_dir, 'credit.txt')})")


# --- Openverse ------------------------------------------------------------------------------------------------

API = "https://api.openverse.org/v1/audio/"
OK_LICENCES = ("by", "cc0", "pdm")  # usable in an edited video, commercial use included, without share-alike
UA = {"User-Agent": os.environ.get("MUSIC_SKILL_UA") or
      "media-music-skill/1.0 (Claude Code music skill; https://www.mediawiki.org/wiki/API:Etiquette)"}


def get(url, timeout=60, headers=None, data=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})}, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def token():
    """An access token from the user's Openverse client credentials (OPENVERSE_CLIENT_ID and
    OPENVERSE_CLIENT_SECRET), or None: anonymous searches are limited to a few a day."""
    cid, sec = os.environ.get("OPENVERSE_CLIENT_ID"), os.environ.get("OPENVERSE_CLIENT_SECRET")
    if not cid or not sec:
        return None
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": sec}).encode()
    try:
        return json.loads(get(API.replace("audio/", "auth_tokens/token/"), data=body,
                              headers={"Content-Type": "application/x-www-form-urlencoded"}))["access_token"]
    except Exception as e:  # noqa: BLE001
        print(f"  Openverse token refused ({e}): searching anonymously")
        return None


def search(words):
    q = urllib.parse.urlencode({"q": words, "category": "music", "license": ",".join(OK_LICENCES),
                                "mature": "false", "page_size": 20})
    tok = token()
    try:
        d = json.loads(get(f"{API}?{q}", headers={"Authorization": f"Bearer {tok}"} if tok else None))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            wait = int(e.headers.get("Retry-After") or 0)
            print(f"  Openverse: too many searches (try again in {wait // 60 + 1} min). Anonymous searches are "
                  "limited to about 10 a day; with the user's own Openverse client credentials in "
                  "OPENVERSE_CLIENT_ID / OPENVERSE_CLIENT_SECRET the limit is much higher.")
        else:
            print(f"  Openverse search failed ({e})")
        return [], 0
    except Exception as e:  # noqa: BLE001
        print(f"  Openverse search failed ({e}): is api.openverse.org reachable from here?")
        return [], 0
    for r in d.get("results", []):
        r["source"] = f"openverse/{r.get('source')}"
    return d.get("results", []), d.get("result_count", 0)


# --- Internet Archive ------------------------------------------------------------------------------------------

IA = "https://archive.org"
IA_LICENCES = [f"{p}://creativecommons.org/licenses/by/{v}/" for v in ("2.0", "2.5", "3.0", "4.0") for p in ("http", "https")] + \
    [f"{p}://creativecommons.org/publicdomain/{k}/1.0/" for k in ("zero", "mark") for p in ("http", "https")]
IA_NETLABELS = ("netlabels",)  # releases put up by the labels themselves
IA_COMMUNITY = ("opensource_audio", "audio_music", "folksoundomy_music")  # anyone's uploads: often mislabelled


def ia_licence(url):
    """CC BY (any version, ported or not), CC0 or the public domain mark from a licence URL, else None."""
    m = re.search(r"creativecommons\.org/(licenses/by|publicdomain/zero|publicdomain/mark)/(\d\.\d)", url or "")
    if not m:
        return None, None
    return {"licenses/by": "by", "publicdomain/zero": "cc0", "publicdomain/mark": "pdm"}[m.group(1)], m.group(2)


def seconds_of(v):
    try:
        parts = [float(p) for p in str(v).split(":")]
    except ValueError:
        return 0.0
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def archive_search(words, dur, community=False, rows=12):
    """Music items of the Internet Archive's netlabel collection (and, with `community`, its
    community audio collections) under CC BY, CC0 or the public domain mark; one MP3 a item, the one
    that best fits the cut. -> Openverse-like results."""
    cols = IA_NETLABELS + (IA_COMMUNITY if community else ())
    q = (f"({words}) AND mediatype:audio AND (" + " OR ".join(f'licenseurl:"{u}"' for u in IA_LICENCES) + ") AND ("
         + " OR ".join(f"collection:{c}" for c in cols) + ")")
    params = [("q", q), ("rows", str(rows)), ("output", "json"), ("sort[]", "downloads desc")] + \
        [("fl[]", f) for f in ("identifier", "title", "creator", "licenseurl", "subject", "collection")]
    try:
        d = json.loads(get(f"{IA}/advancedsearch.php?{urllib.parse.urlencode(params)}"))
        docs, count = d["response"]["docs"], d["response"]["numFound"]
    except Exception as e:  # noqa: BLE001
        print(f"  Internet Archive search failed ({e}): is archive.org reachable from here?")
        return [], 0
    out = []
    for doc in docs:
        lic, ver = ia_licence(doc.get("licenseurl"))
        if not lic:
            continue
        try:
            meta = json.loads(get(f"{IA}/metadata/{urllib.parse.quote(doc['identifier'])}"))
        except Exception:  # noqa: BLE001
            continue
        files = [f for f in meta.get("files", []) if "MP3" in f.get("format", "") and seconds_of(f.get("length")) > 0]
        if not files:
            continue
        want = dur or 90

        def score(f):
            s = seconds_of(f["length"])
            return (0 if want <= s <= 600 else 1 if s >= 0.5 * want else 2, abs(s - want))
        f = min(files, key=score)
        creator = doc.get("creator")
        creator = ", ".join(creator) if isinstance(creator, list) else creator
        subj = doc.get("subject") or []
        subj = [s.strip() for s in subj.split(",")] if isinstance(subj, str) else subj
        item = doc.get("title") or doc["identifier"]
        name = f.get("title") or os.path.splitext(f["name"])[0]
        out.append({"id": f"ia:{doc['identifier']}/{f['name']}", "title": name if name == item else f"{name} ({item})",
                    "creator": creator or "unknown", "license": lic, "license_version": ver,
                    "license_url": doc.get("licenseurl"), "foreign_landing_url": f"{IA}/details/{doc['identifier']}",
                    "url": f"{IA}/download/{urllib.parse.quote(doc['identifier'])}/{urllib.parse.quote(f['name'])}",
                    "filetype": "mp3", "duration": seconds_of(f["length"]) * 1000, "source": "internet archive",
                    "genres": [s for s in subj if s][:3],
                    "community": "netlabels" not in (doc.get("collection") or [])})
    return out, count


def credit_line(r):
    lic = "CC0" if r["license"] == "cc0" else "Public domain" if r["license"] == "pdm" else \
        f"CC {r['license'].upper()} {r.get('license_version') or ''}".strip()
    return (f"Music: \"{r.get('title') or 'Untitled'}\" by {r.get('creator') or 'unknown'} "
            f"({r.get('foreign_landing_url') or r.get('url')}), {lic} ({r.get('license_url')})")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "track").lower()).strip("-")[:40] or "track"


# --- Wikimedia Commons ------------------------------------------------------------------------------------------

COMMONS = "https://commons.wikimedia.org/w/api.php"


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def commons_search(words, dur):
    """Audio files of Wikimedia Commons (no key) under CC BY, CC0 or the public domain, 30 s or longer."""
    params = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{words} filetype:audio",
              "gsrnamespace": 6, "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
              "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ObjectName|Categories"}
    try:
        d = json.loads(get(f"{COMMONS}?{urllib.parse.urlencode(params)}"))
    except Exception as e:  # noqa: BLE001
        print(f"  Wikimedia Commons search failed ({e})")
        return [], 0
    pages = sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]
        m = {k: (v or {}).get("value") for k, v in (ii.get("extmetadata") or {}).items()}
        lic, ver = ia_licence(m.get("LicenseUrl"))
        short = (m.get("LicenseShortName") or "").lower()
        if not lic and short in ("public domain", "pd"):
            lic, ver = "pdm", None
        if not lic and short == "cc0":
            lic, ver = "cc0", "1.0"
        L = float(ii.get("duration") or 0)
        if not lic or L < 30 or not ii.get("url"):
            continue
        name = re.sub(r"^File:", "", pg.get("title", ""))
        out.append({"id": f"commons:{name}", "title": m.get("ObjectName") or os.path.splitext(name)[0],
                    "creator": strip_html(m.get("Artist")) or "unknown", "license": lic, "license_version": ver,
                    "license_url": m.get("LicenseUrl") or "https://commons.wikimedia.org/wiki/Commons:Licensing",
                    "foreign_landing_url": ii.get("descriptionurl"), "url": ii["url"],
                    "filetype": os.path.splitext(ii["url"])[1].lstrip(".").lower() or "ogg", "duration": L * 1000,
                    "source": "wikimedia commons", "genres": [c for c in (m.get("Categories") or "").split("|") if c][:3]})
    return out, len(pages)


# --- Jamendo ----------------------------------------------------------------------------------------------------

JAMENDO = "https://api.jamendo.com/v3.0/tracks/"


def jamendo_search(words, dur):
    """Jamendo tracks under CC BY whose artist allows downloads. Needs the user's free Jamendo client
    ID (devportal.jamendo.com) in JAMENDO_CLIENT_ID; skipped without one."""
    cid = os.environ.get("JAMENDO_CLIENT_ID")
    if not cid:
        print("  Jamendo: skipped (no JAMENDO_CLIENT_ID; the user can create one for free at devportal.jamendo.com)")
        return [], 0
    params = {"client_id": cid, "format": "json", "limit": 30, "search": words, "ccsa": "false", "ccnd": "false",
              "ccnc": "false", "audioformat": "mp32", "audiodlformat": "mp32", "include": "musicinfo",
              "order": "popularity_total"}
    if dur:
        params["durationbetween"] = f"{int(0.5 * dur)}_600"
    try:
        d = json.loads(get(f"{JAMENDO}?{urllib.parse.urlencode(params)}"))
    except Exception as e:  # noqa: BLE001
        print(f"  Jamendo search failed ({e})")
        return [], 0
    h = d.get("headers", {})
    if h.get("status") != "success":
        print(f"  Jamendo search failed: {h.get('error_message')}")
        return [], 0
    out = []
    for r in d.get("results", []):
        lic, ver = ia_licence(r.get("license_ccurl"))
        if lic != "by" or not r.get("audiodownload_allowed") or not r.get("audiodownload"):
            continue
        tags = ((r.get("musicinfo") or {}).get("tags") or {})
        out.append({"id": f"jamendo:{r['id']}", "title": r.get("name"), "creator": r.get("artist_name"),
                    "license": lic, "license_version": ver, "license_url": r.get("license_ccurl"),
                    "foreign_landing_url": r.get("shareurl"), "url": r["audiodownload"], "filetype": "mp3",
                    "duration": float(r.get("duration") or 0) * 1000, "source": "jamendo",
                    "genres": (tags.get("genres") or [])[:3]})
    return out, h.get("results_count", len(out))


PROVIDERS = ("openverse", "archive", "commons", "jamendo")


def cmd_search(words, out_dir, dur, n, seconds, picks, sources, community=False):
    lists, count = [], 0
    for src in sources:
        if src == "openverse":
            r, c = search(words)
        elif src == "archive":
            r, c = archive_search(words, dur, community)
        elif src == "commons":
            r, c = commons_search(words, dur)
        else:
            r, c = jamendo_search(words, dur)
        lists.append(r)
        count += c
    width = max([len(lst) for lst in lists] + [0])
    res = [r for group in zip(*[lst + [None] * (width - len(lst)) for lst in lists]) for r in group if r]
    good = []
    seen = set()
    for r in res:
        if r.get("license") not in OK_LICENCES or not r.get("url"):
            continue
        L = (r.get("duration") or 0) / 1000
        if dur and L and L < 0.5 * dur:
            continue
        who = (r.get("creator") or "").lower()
        if who in seen and who not in ("", "unknown"):
            continue
        seen.add(who)
        good.append(r)
    if dur:  # long enough for the cut without a repeat, and not a 20-minute set, first
        good.sort(key=lambda r: 0 if dur <= (r.get("duration") or 0) / 1000 <= 600 else
                  1 if (r.get("duration") or 0) / 1000 > 600 else 2)
    print(f"{' + '.join(sources)}: {count} results for {words!r}; {len(good)} usable (CC BY, CC0, public domain, long enough):")
    for i, r in enumerate(good, 1):
        L = (r.get("duration") or 0) / 1000
        print(f"  {i:2d}. {r.get('title')!s:<40.40} {r.get('creator')!s:<22.22} {r['license']:<4} {L:5.0f} s  "
              f"{', '.join(r.get('genres') or [])[:30]}  [{r.get('source')}{', community upload' if r.get('community') else ''}]")
    if not good:
        sys.exit("nothing usable: try other words (an instrument, a mood, a genre), in English")
    chosen = [good[i - 1] for i in picks if 0 < i <= len(good)] if picks else good[:n]
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for i, r in enumerate(chosen, 1):
        d = os.path.join(out_dir, f"{i}-{slug(r.get('title'))}")
        os.makedirs(d, exist_ok=True)
        ext = (r.get("filetype") or "mp3").lower()
        ext = "mp3" if ext.startswith("mp3") else ext
        track = os.path.join(d, f"track.{ext}")
        try:
            open(track, "wb").write(get(r["url"], timeout=180))
        except Exception as e:  # noqa: BLE001
            host = urllib.parse.urlparse(r["url"]).hostname
            print(f"  {r.get('title')}: download failed from {host} ({e}); skipped")
            continue
        x = decode(track)
        L = x.shape[1] / SR
        a = max(0.0, min(L / 3, L - seconds))
        y = x[:, int(a * SR):int((a + seconds) * SR)].copy()
        f = min(y.shape[1] // 4, int(0.8 * SR))
        y[:, :f] *= np.linspace(0, 1, f)
        y[:, -f:] *= np.linspace(1, 0, f)
        wav = os.path.join(d, "sample.wav")
        M.write_wav(wav, np.clip(y, -1, 1))
        lu, _ = M.loudness(wav)
        M.write_wav(wav, M.limit(y * 10 ** ((-16 - lu) / 20)))
        meta = {"id": r.get("id"), "title": r.get("title"), "creator": r.get("creator"), "creatorUrl": r.get("creator_url"),
                "licence": r["license"], "licenceVersion": r.get("license_version"), "licenseUrl": r.get("license_url"),
                "landing": r.get("foreign_landing_url"), "file": r["url"], "source": r.get("source"),
                "genres": r.get("genres"), "duration": round(L, 2), "query": words, "credit": credit_line(r),
                "sampleFrom": round(a, 2), "communityUpload": bool(r.get("community")), "downloadedAt": datetime.datetime.now().isoformat(timespec="seconds")}
        json.dump(meta, open(os.path.join(d, "meta.json"), "w", encoding="utf-8"), indent=1)
        made.append(d)
        print(f"{wav}\n    {meta['title']} by {meta['creator']}, {L:.0f} s, {meta['licence']}: {meta['landing']}")
        if meta["communityUpload"]:
            print("    COMMUNITY UPLOAD: the licence is the uploader's word. Check on the landing page that the "
                  "uploader is the artist or their label; a known commercial record is never cleared.")
    if not made:
        sys.exit("no track could be downloaded: the files are on the providers' hosts (Jamendo's storage, "
                 "the Internet Archive's data servers *.archive.org, ...), which must be reachable too")
    print("Give the user these samples to listen to. Fit nothing until they pick one; then "
          "`library.py approve <that folder>`.")


def cmd_approve(d):
    mj = os.path.join(d, "meta.json")
    if not os.path.exists(mj) or not os.path.exists(os.path.join(d, "sample.wav")):
        sys.exit(f"{d} is not a track folder from `library.py search` (no meta.json / sample.wav)")
    meta = json.load(open(mj, encoding="utf-8"))
    ap = {"id": meta["id"], "title": meta["title"], "sample": os.path.abspath(os.path.join(d, "sample.wav")),
          "approvedAt": datetime.datetime.now().isoformat(timespec="seconds")}
    json.dump(ap, open(os.path.join(d, "approved.json"), "w", encoding="utf-8"), indent=1)
    print(f"approved {meta['title']} by {meta['creator']} -> {os.path.join(d, 'approved.json')}")


def folder_track(d):
    meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
    if not os.path.exists(os.path.join(d, "approved.json")):
        sys.exit("the user has not picked this track: let them listen to its sample.wav, then "
                 f"`library.py approve {d}`")
    track = next((os.path.join(d, f) for f in os.listdir(d) if f.startswith("track.")), None)
    if not track:
        sys.exit(f"no track file in {d}")
    lic = "cc-by" if meta["licence"] == "by" else meta["licence"]
    return track, lic, meta["credit"], f"{meta['title']} by {meta['creator']} ({meta['source']})", meta


if __name__ == "__main__":
    out = M.opt("--out")
    durs = M.opt("--duration")
    licence = M.opt("--licence")
    credit = M.opt("--credit")
    source = M.opt("--source")
    start = float(M.opt("--start", "0"))
    end = M.opt("--end", "natural")
    phrases = M.opt("--phrases")
    pos = [a for i, a in enumerate(sys.argv[1:], 1)
           if not a.startswith("--") and not sys.argv[i - 1].startswith("--")]

    def cut_length(required=True):
        if durs:
            return float(durs)
        specs = [a for a in pos[2:] if a.endswith(".json")]
        if specs:
            return float(json.load(open(specs[0], encoding="utf-8"))["duration"])
        if required:
            sys.exit("the cut's length: a spec.json or --duration S")
        return None

    cmd = pos[0] if pos else None
    if cmd == "analyse" and len(pos) == 2:
        _, info = analyse(pos[1])
        print(f"{info['bpm']} bpm, {info['duration']} s, {len(info['bars'])} bars, {info['lufs']:.1f} LUFS")
        print("  bars: " + ", ".join(f"{n}: {b:.2f}" for n, b in enumerate(info["bars"])))
    elif cmd == "search" and len(pos) >= 2:
        if not out:
            sys.exit("--out <dir>")
        picks = [int(v) for v in M.opt("--pick", "").split(",") if v]
        sources = M.opt("--from", ",".join(PROVIDERS)).split(",")
        if not set(sources) <= set(PROVIDERS):
            sys.exit(f"--from: some of {','.join(PROVIDERS)}")
        cmd_search(pos[1], out, cut_length(False), int(M.opt("--n", "4")), float(M.opt("--seconds", "20")), picks, sources,
                   M.flag("--community"))
    elif cmd == "approve" and len(pos) == 2:
        cmd_approve(pos[1])
    elif cmd == "fit" and len(pos) >= 2:
        if not out:
            sys.exit("--out <dir>")
        if end not in ("natural", "fade"):
            sys.exit("--end natural | fade")
        dur = cut_length()
        if os.path.isdir(pos[1]):
            track, licence, credit, source, meta = folder_track(pos[1])
            fit(track, dur, out, licence, credit, source, start, end, meta, phrases)
        else:
            if licence not in ("standard", "cc-by", "cc0", "own"):
                sys.exit("--licence standard | cc-by | cc0 | own: the track's licence, as its source shows it")
            if licence == "cc-by" and not credit:
                sys.exit("a CC BY track needs --credit: the attribution text its source gives")
            fit(pos[1], dur, out, licence, credit, source, start, end, phrases=phrases)
    else:
        sys.exit(__doc__)
