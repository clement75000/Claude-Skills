# Cut recipes (ffmpeg)

All of these were run on this PC (ffmpeg from WinGet, on PATH). Log each render to a file and read
its end, rather than piping through `tail`, which hides ffmpeg errors:
`… > render.log 2>&1; echo "exit $?" >> render.log`. Finals use NVENC
(`-c:v h264_nvenc -preset p5 -cq 19 -bf 2`), tests `libx264 -preset veryfast`. Never encode while
recording.

## Approach

1. **Normalise** every source to one format, so joins and xfades work:
   `-vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x0E141B,fps=30,format=yuv420p,setsar=1" -af "aresample=48000,aformat=channel_layouts=stereo"`.
   A clip without sound gets one: `-f lavfi -i anullsrc=r=48000:cl=stereo -shortest`.
2. Cut each **beat** to its own file (`beats/NN-name.mp4`) with its zooms and graphics baked in.
3. **Join with a soft transition at every join** (no raw cuts, `editing.md`):
   `python -I $K/scripts/xfade_join.py joins.json picture.mkv`. In `joins.json`, give each beat
   its file, its timeline `dur` and the `transition` into it (`fade`, or `fadeblack` into the
   outro), plus one `handle` (0.5 s). Render every beat and card `handle` seconds **past** its `dur`:
   the next one crossfades in over that tail, picture (`xfade`) and sound (`acrossfade`,
   equal-power). Beat k still starts at the sum of the `dur`s before it, so titles and voice cues
   placed on the timeline stay right. The script joins in chunks of 12, because one graph decoding
   ~100 1080p files runs out of memory. Don't put fades inside the beats: only a fade up from black
   at 0:00 and down to black at the very end.
4. **Logo**, then the **music** (the music skill: an original score composed for the cut, or a track the user supplies; never pick one off the web yourself), then the
   **narration** (`narrate.py mix`, which ducks the music and the game together under the voice).
5. **Check** (end of this file).

In and out points come from the timeline, `logs/<pass>.shots.jsonl` and the contact sheets,
never from memory. A take's own start and end (t0/t1) are the cleanest cut points: the camera
switches there. Which cut, how long and why: `editing.md`.

`templates/teaser-build.py` does all of this from one list of beats (source, in, length, framing,
take label), plus titles, an intro and an outro card: copy it into the project and edit the lists.
Per beat it crops the Dev Mode bar (`crop=1880:1058:20:22,scale=1920:1080`), puts the focus on the
panel without cropping it ("Window focus" below), blurs the status line's airline name, draws the
take label, and renders `HANDLE` seconds past the beat for the crossfade join.

## Window focus (the panel, App-Installer: whole, never zoomed)

Box = the window's x, y, w, h on the frame (read it off a full-size frame). Everything else is
softened and dimmed, the window stays sharp, and it gets an accent outline:

```sh
-vf "split[m][s];[s]gblur=sigma=7,eq=brightness=-0.16:saturation=0.75[sb];[m]crop=W:H:X:Y[w];[sb][w]overlay=X:Y,drawbox=x=X-5:y=Y-5:w=W+10:h=H+10:color=0x5CB2FF@0.18:t=5,drawbox=x=X-1:y=Y-1:w=W+2:h=H+2:color=0x5CB2FF@0.9:t=2"
```

Shot Director docked right at 1080p: X 1347, Y 9, W 564, H 1060. Blur personal details first (the
user name in a path), before the split, with the `boxblur` recipe above.

## Transitions

```sh
# A (length LA) → B with a 0.5 s zoom: offset = LA - 0.5
ffmpeg -i a.mp4 -i b.mp4 -filter_complex "[0:v][1:v]xfade=transition=zoomin:duration=0.5:offset=3.5[v];[0:a][1:a]acrossfade=d=0.5[a]" -map "[v]" -map "[a]" out.mp4
```

Tested here (ffmpeg 7/8): `fade`, `dissolve`, `fadeblack`, `fadewhite`, `hblur`, `smoothleft`,
`slideleft`, `wipeleft`, `zoomin`, `circleopen`, `radial`, `pixelize`. When to use which:
`editing.md`.

| Feel               | xfade `transition=` (duration)                                                                    |
| ------------------ | ------------------------------------------------------------------------------------------------- |
| Clean product cut  | `fade` 0.4–0.5 s at every join; `fade`/`dissolve` 0.5–1 s for time passing; `fadeblack` chapters  |
| Whip               | `hblur` 0.2–0.3 s between two fast shots moving the same way (a strong horizontal smear)          |
| Flash              | `fadewhite` 0.1–0.15 s on a hit (2–4 white frames)                                                |
| Zoom transition    | `zoomin` ≤ 0.3 s, from a centred ▶: it dives into shot A's centre and shows a flat colour mid-way |
| Directional energy | `smoothleft/right/up/down`, `slideleft`, `wipeleft` (match the camera's motion direction)         |
| Brand sweep        | `wiperight` under a blue arc graphic (the logo's motion arc, `graphic.mjs`)                       |
| Novelty (avoid)    | `pixelize`, `radial`, `circleopen`, `squeezeh`: they work, but cheapen a cinematic cut            |

### J-cut and L-cut (sound leads or trails the picture)

The picture cuts at 2.0 s; A's sound trails 0.8 s under B (L-cut) while B's fades in:

```sh
ffmpeg -t 3 -i a.mp4 -t 3 -i b.mp4 -filter_complex "[0:v]trim=0:2,setpts=PTS-STARTPTS[va];[1:v]trim=0:3,setpts=PTS-STARTPTS[vb];[va][vb]concat=n=2:v=1:a=0[v];[0:a]atrim=0:2.8,afade=t=out:st=2.0:d=0.8[aa];[1:a]atrim=0:3,adelay=2000|2000,afade=t=in:st=2.0:d=0.5[ab];[aa][ab]amix=inputs=2:normalize=0[a]" -map "[v]" -map "[a]" lcut.mp4
```

For a J-cut, start B's sound 0.5–1 s before its picture (`adelay` smaller than the cut time, A's
sound fading out early). In a beat-per-file build, render each beat's sound 0.8 s longer than its
picture and mix the sound track separately from the picture concat.

## Speed ramp and time

Stepped 1× → 2× → 4× → 2× → 1×, smooth enough at 30 fps. The ramp is silent: put music or a whoosh
over it, or crossfade the game sound back in afterwards.

```sh
ffmpeg -i b.mp4 -filter_complex "[0:v]split=5[s1][s2][s3][s4][s5];[s1]trim=0:1,setpts=PTS-STARTPTS[p1];[s2]trim=1:1.6,setpts=(PTS-STARTPTS)/2[p2];[s3]trim=1.6:3.2,setpts=(PTS-STARTPTS)/4[p3];[s4]trim=3.2:3.6,setpts=(PTS-STARTPTS)/2[p4];[s5]trim=3.6:4,setpts=PTS-STARTPTS[p5];[p1][p2][p3][p4][p5]concat=n=5:v=1:a=0,fps=30[v]" -map "[v]" -an ramp.mp4
```

Ramp B-roll only, never a panel interaction the viewer must follow. In a feature demo, keep the
take itself in real time at least once, because smoothness is the selling point. Slow motion
(×0.5) on a hero moment: `setpts=2*PTS,minterpolate=fps=30:mi_mode=blend` (`mci` smears propellers
and text). Time-lapse for taxi or a long turn: ×6–×12 with a `»×8` badge in a corner.

## Looks and effects (all tested)

```sh
# Grade: a little contrast and saturation, warm highlights / cool shadows, a soft vignette
-vf "eq=contrast=1.06:saturation=1.12:gamma=0.98,colorbalance=rs=0.03:bs=-0.04:rh=0.03:bh=-0.03,vignette=PI/5"
# or a preset curve
-vf "curves=preset=medium_contrast"
# Letterbox 2.39:1 on 1080p (140 px bars)
-vf "drawbox=x=0:y=0:w=iw:h=140:color=black:t=fill,drawbox=x=0:y=ih-140:w=iw:h=140:color=black:t=fill"
# Bloom: blend in RGB, or the screen blend tints everything purple
-filter_complex "[0:v]format=gbrp,split[a][b];[b]gblur=sigma=24[g];[a][g]blend=all_mode=screen:all_opacity=0.22,format=yuv420p[v]"
# Film grain (light)
-vf "noise=alls=6:allf=t"
# Camera shake, small and slow (spotter shots only)
-vf "crop=iw-48:ih-48:24+12*sin(2*PI*t*1.3):24+9*sin(2*PI*t*1.9),scale=1920:1080"
# Motion blur on a fast move (or a whip's frames)
-vf "tmix=frames=3:weights=1 2 1"
# Slow motion x0.5 with motion interpolation (smears props and text: crop them out)
-vf "setpts=2*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1"
# Freeze the last frame 1.5 s (for a title), with silence padded under it
-vf "tpad=stop_mode=clone:stop_duration=1.5" -af "apad=pad_dur=1.5"
# Punch-in on a hit: 1 -> 1.15x over 0.2 s
-vf "crop=w='iw/(1+0.15*min(t/0.2\,1))':h='ih/(1+0.15*min(t/0.2\,1))':x='(iw-out_w)/2':y='(ih-out_h)/2',scale=1920:1080,setsar=1"
# Ken Burns on a still (3 s, to 1.12x)
-loop 1 -t 3 -i still.png -vf "zoompan=z='min(zoom+0.0009,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=90:s=1920x1080:fps=30"
# Take label chip, bottom-right, fading in after 0.15 s and out at the end of a D-second beat
-vf "drawtext=fontfile='C\:/Windows/Fonts/segoeuib.ttf':text='Gate orbit':fontsize=38:fontcolor=0xEEF3F7:alpha='min(1,max(0,(t-0.15)/0.3))*min(1,max(0,(D-t)/0.25))':box=1:boxcolor=0x0E141B@0.72:boxborderw=16|22:x=w-tw-70:y=h-th-80"
# Blur a private detail (x,y,w,h of the box)
-filter_complex "[0:v]split[m][c];[c]crop=96:26:1458:223,boxblur=luma_radius=8:luma_power=2:chroma_radius=5:chroma_power=2[b];[m][b]overlay=1458:223"
```

`boxblur`'s chroma radius must stay under the crop's half-height: give luma and chroma separately.

## Split view: panel | camera (the cause-effect shot)

The panel sits inside the sim picture, so crop it out of the same capture (find its box on a frame:
it is docked at the left by default) and put it beside the move:

```sh
ffmpeg -i raw/<pass>.mp4 -filter_complex "color=c=0x0E141B:s=1920x1080:d=<len>[bg];[0:v]crop=<pw>:<ph>:<px>:<py>,scale=-2:900[p];[0:v]scale=1280:-2[s];[bg][s]overlay=600:(H-h)/2[t];[t][p]overlay=48:(H-h)/2,drawtext=fontfile='C\:/Windows/Fonts/segoeuib.ttf':text='THE PANEL':fontcolor=0x5CB2FF:fontsize=26:x=48:y=40,drawtext=fontfile='C\:/Windows/Fonts/segoeuib.ttf':text='THE SHOT':fontcolor=0x5CB2FF:fontsize=26:x=600:y=40[v]" -map "[v]" -map 0:a -t <len> split.mp4
```

The tested equal-halves layout: two 928 px pictures at x=24 and x=968, labels above them. Its
variant: the sim large with the panel as a framed card (`#2A3846` 3 px border via `pad`). Animate
the split in: start the sim full-frame, then scale it down over 0.4 s while the panel slides in
(`overlay` x with `t`, e.g. `x='if(lt(t,0.4),-600+648*t/0.4,48)'`). For pure B-roll, ask the
user to close the panel: takes keep playing with it closed.

## Punch-in zoom / callout (and the "focal length")

There's no field of view in takes (ADR-0006), so tighter framing is a crop. Zoom 1 → 1.6× over
0.6 s towards a point at (0.7, 0.4) of the frame:

```sh
-filter_complex "[0:v]crop=w='iw/(1+0.6*min(t/0.6\,1))':h='ih/(1+0.6*min(t/0.6\,1))':x='(iw-out_w)*0.7':y='(ih-out_h)*0.4',scale=1920:1080,setsar=1[z]"
```

Keep it ≤ 1.5× on 1080p footage (it softens). Record at 1440p or 4K when a beat needs more. A
static crop (`crop=…,scale=1920:1080`) is a "longer lens". A slow 1.0 → 1.1× creep adds life to a
held shot. A callout on a panel control: an HTML graphic (ring pulse + label) rendered with
`graphic.mjs`, overlaid at the click's time.

## Logo

```sh
-i $K/products/<product>/logo-1024.png -filter_complex "[1:v]scale=96:-1,format=rgba,colorchannelmixer=aa=0.92[lg];[0:v][lg]overlay=W-w-48:48"
```

Top-right by default (48 px margins at 1080p, 84–110 px wide), on every frame except the
intro and outro stings, which carry it large. Move it to the bottom-right
(`overlay=W-w-48:H-h-48`) when the top-right holds the subject or a callout. In vertical video,
keep it inside the safe band, never in the top 130 px. Never over the aircraft or the control the
beat is about: check a frame.

## Motion graphics

`node $K/scripts/graphic.mjs <page.html> <out.mov> [--size 1920x1080] [--dur s]` renders CSS
animations frame by frame (headless Edge) to a transparent QuickTime PNG. Overlay it at time T:

```sh
ffmpeg -i cut.mp4 -itsoffset T -i lt.mov -filter_complex "[0][1]overlay=eof_action=pass" …
```

Templates in `templates/`. Copy one per use, change the text, keep the brand (`products/<product>/brand.md`):

- `lower-third.html`: a feature label or lower third (blue bar, dark box, wipe in and out, 3.7 s).
- `thumbnail.html`: the thumbnail layout (`references/thumbnails.md`).
- For a **chapter card**, an **intro/outro sting**, a **version banner** or a **transition sweep**,
  build from the lower third's vocabulary: a `#0E141B`→`#16202A` gradient, the blue accent, Segoe
  UI Black upper case, `cubic-bezier(.2,.8,.2,1)`, 0.3–0.6 s in and 0.3 s out. The intro sting:
  the logo's arc draws left to right (SVG `stroke-dashoffset`), the camera fades up, then
  "SHOT DIRECTOR" and the tagline. The outro: the logo, "Free · MSFS 2020 & 2024", where to get
  it, 4–6 s. Save new templates here when they turn out well.
- **Long or heavy pages**: no `filter: blur()` on something that moves. It repaints the whole page
  on every frame and Edge stops answering; draw a glow as two or three wide translucent strokes.
  Render more than ~3 s in parts, side by side (`--from <s> --dur <s>`, then a concat), as
  `bookends.mjs` does.
- Read a frame of each graphic before you overlay it: `--png` keeps the frames, or render a still
  with `out.png --at <s>`.
- **One animation per element** (in, hold and out as one keyframes rule with percentages). Two
  animations with `fill-mode: both` on one element fight, and the text blinks.
- **Bad frames**: headless Edge sometimes hands back a frame before the compositor has painted it,
  blank or drawn in tiles. One such frame blinks a title or glitches a card (2026-12 teaser: an
  outro frame in tiles, a blank frame in a title). `graphic.mjs` keeps a capture only when the
  next one is identical, then scans the sequence (`tblend` difference + `signalstats`) and
  re-shoots any frame that jumps away from both neighbours while they agree, until it is clean. It
  prints how many it re-took. The same scan checks any rendered graphic (not sim footage: the
  game capture repeats frames, which the scan also flags):
  `ffmpeg -i g.mov -vf "format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-" -f null -`
  then look for two large values in a row (in and out of one frame) between small ones.
- **Stalls**: headless Edge now and then never answers one call (a frame wait or a screenshot).
  Before the fix, the render then hung for good mid-sequence: a 2026-12 chapter card stopped at frame
  46 of 57, and again at 51 on a retry. An earlier "6 s card took over 5 minutes" was very likely the
  same thing. A full-frame card takes a steady ~0.55 s a frame. `graphic.mjs` now gives every call
  20 s, and the frame wait has a timer fallback. On a stall it prints `no answer from Edge …:
  relaunching Edge`, then re-shoots the same frame, up to 4 times. So a render that stays silent for
  minutes is not just slow: look at it. Wrap long batches in a timeout anyway.
- **Renderer speed**: a full-frame card is about 0.55 s a frame, plus re-takes. Render a card's
  animated part only (`--dur 2.1 --png`), then hold its last frame and
  fade it in ffmpeg: `-framerate 30 -i card/f%05d.png -vf "tpad=stop_mode=clone:stop_duration=<s>,fade=t=out:st=<s-0.45>:d=0.45,format=yuv420p"`.
  An opaque card needs no alpha: encode it to H.264, not to a PNG `.mov`.
- Embed images in a page as `data:` URIs when in doubt; `file:` paths work too.

## Vertical (Shorts / TikTok / Reels)

- Exterior: the aircraft stays whole (wingtips, fin, wheels, with a margin). `short.mjs` does it
  from the measured `"subject"` box; by hand: `crop=ih*9/16:ih:(iw-ow)*X:0,scale=1080:1920`
  (X = the aircraft's horizontal position, 0–1) only when the aircraft fits in the column with
  space around it on every frame of the clip. A wide aircraft in a side view needs the wider
  shot in a band over a blurred fill:
  `split[a][b];[a]scale=1080:-2[fg];[b]crop=ih*9/16:ih,scale=1080:1920,boxblur=20[bg];[bg][fg]overlay=0:(H-h)*0.6`.
- Stacked: the sim (1080×608) on top, the panel crop below, the logo under the panel.
- Captions burned in from `narration.srt`:
  `subtitles=narration.srt:force_style='FontName=Segoe UI Black,FontSize=16,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Alignment=2,MarginV=420'`.
- Keep the text out of the top 130 px, the bottom 330 px and the right-hand buttons.

## Narration and sound

- `narrate.py mix` ducks the cut's sound under the voice (sidechain) and normalises the voice to
  −16 LUFS.
- Loudness per second, to check the ducking:
  `ffmpeg -i x.mp4 -af "asetnsamples=48000,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level" -f null - 2>&1 | grep -o "RMS_level=-[0-9.]*"`.
  Expect the voice around −18 dB and the game ~10 dB under it.
- YouTube master: about −14 LUFS integrated, with a fixed per-shot gain and then one fixed master
  gain plus `alimiter` (`seg_gain()` and `master()` in `templates/teaser-build.py`). Avoid
  `loudnorm` on game-sound cuts: with a wide range it switches to dynamic mode and rides the level.
- Silence before a sound (a lead-in under a card): generate it as samples
  (`anullsrc=r=48000:cl=stereo:d=<s>` + `concat`), not with `adelay`: adelay left a timestamp gap
  that the decoded join collapsed, so the whole soundtrack after it played 3.6 s early.
  `xfade_join.py` trims and re-times every file's sound (`atrim`, `asetpts`) before the crossfade.
- Measuring short windows: `astats` prints nothing for pure digital silence, so its list starts
  late and misleads. Use `volumedetect` on explicit ranges (`-ss <t> -t <d> … -af volumedetect`)
  to check a join: the level just before and just after the cut should match.
- Silences: `ffmpeg -i cut.mp4 -af silencedetect=noise=-45dB:d=2 -f null -`. A near-silent
  exterior (high orbit, crane) gets a bed: a few seconds of steady engine or wind from the same
  recording, looped with crossfades, ~10 dB under the normal level. Or a music bed
  (the music skill's `music.py mix`).
- Offline voice: Piper (`pip install piper-tts`, voices `en_US-hfc_female-medium`,
  `en_GB-cori-high`). It sounds less natural, so tell the user about the trade-off.

## Checks before hand-over

- Frames at 10 % and 90 % of every beat (heads, tails, occlusions such as an orbit passing behind a
  jet bridge), every graphic, every split and the logo in each layout: Read them.
- A 5 fps strip across one title (`fps=5,crop=…,tile=4x5`): it shows a blink or a jump. A strip
  can step over a one-frame blink: also run the bad-frame scan on every rendered graphic, and look
  at both cards frame by frame (`select='lt(n\,72)',tile=12x6`).
- Every join into and out of a card: the picture (fades, no bare background) and the sound level
  on both sides of the cut (`volumedetect`), plus one loud cut mid-film to confirm sync.
- No static shot over 5 s: `-vf "select='gt(scene,0.3)',showinfo"` lists the cuts. Look at the
  gaps between them.
- No shot under ~1 s that nobody can read (a camera switch just inside a clip edge).
- Duration vs target. Audio: peaks < −1 dB, no silence over 2 s.
- Vertical: text and logo inside the platform's safe areas.
