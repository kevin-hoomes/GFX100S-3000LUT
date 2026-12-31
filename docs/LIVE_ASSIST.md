# Live View assists on GFX100S 2.13

Surround View, Cinema Scopes, Directors PIP, Keystone Guide, Shake Meter, the pan scale, the manual focus guide and Anamorphic View share [one source file](../payload/src/pro_live_assist.c). The coloured pictures are in [another](../payload/src/pro_live_zones.c). All are off by default. Full-gate monitoring also uses the video hook when these options are off.

## Current 4:3 monitoring build

Build the current version with:

```bash
python3 patch.py --input /path/to/FWUP0026.DAT --profile full --monitor-43 --output build/full
python3 verify.py build/full
```

Both 3840 × 2880 and 2880 × 2160 use the pipeline described in
[monitor revision 7](#monitor-revision-7) and
[monitor revision 8](#monitor-revision-8).
The V3 to V6 sections below record earlier experiments and their display
corrections, which the current build no longer applies to either size.

## Hooks

| Address | Stock word | Stock call | Use |
|---|---|---|---|
| `0x01281408` | `0xEB03A989` | `vgClear` of the whole back buffer in the `vglib` task | Draws rectangles with the same stock call, under the stock icons |
| `0x0126961C` | `0xEBB7C65B` | Last video geometry write of an LCDC1 commit | Full-gate monitor, squeeze, tele window and coloured picture |
| `0x01281780` | `0xEB00D5D8` | Message wait of the `vglib` task | Starts a frame when data is due or the frame is missing |
| `0x01281D8C` | `0xEB000672` | Lock call at the start of every UI frame | Stock's own lock routine, except for a frame started in the wait, which already holds the lock |

## 3840 × 2880 recording: LCD and EVF

[Fujifilm's specifications](https://fujifilm-dsc.com/en/manual/gfx100s/technical_notes/spec/)
list 2360k and 3690k dots. The 2.13 panel sizes are 1024 × 768 and
1280 × 960, respectively. They are not buffer pitches. The stock LCDC1
commit copies shadow `0x01CB1CE8 + 0x150..0x168` to video registers
`0xFFFA9164..0xFFFA917C`: address pair, pitch (8 bytes per unit, four
YYCbCr pixels), source size, destination origin, destination size and Q12 steps.

The recorded EVF example shows a moving vertical seam about 25–31% of
the way across the image and large colour changes while the focus box
stays almost still. A final destination adjustment alone cannot repair
pixels that are already split in the preview. The top margin on the LCD
photo is approximately 1/8 of the panel height.

With a 16:9 request, `0x02512658` calls `0x0132AA50` for the Live View
layout. Row 2 uses top and bottom margins; row 8 sets the shorter height
and moves the window down. In both cases the stock descriptor writer
`0x02389834` produces `(0,96,1024,576)` or `(0,120,1280,720)` in replay.
The V3 experiment replaced these rows and the rectangle for `0x0226EF98`
with the full panel. Standby then flashed purple at the edges, and the
recording seam persisted. Keep **both tables stock**, including during
FULL pool setup. A panel-sized rectangle does not mean every source row
contains a valid picture.

### V4 diagnostic build
Add `--monitor-probe` to `patch.py --profile full`. This is a test build,
not a correction for the seam. In 3840 × 2880 it bypasses the normal
video fit and optional picture effects. It samples only LCDC1 shadow
words during commit; no video memory access, extra redraw loop or card
log. The next ordinary UI redraw displays two lines:

- `4` (probe identifier), pitch in four-pixel units, source width and
  height, window x and y, destination width and height.
- `2` (standby) or `3` (record pool), horizontal and vertical Q12 steps,
  the two 13-bit fields each of `+0x180` and `+0x184`, then a change mask.
  Values above 9999 display as 9999.

Bits 0–8 of the mask indicate which stock words from `+0x164` to `+0x184`
changed since the first sample for this canvas and state. Bit 9 flags a
change in the low byte of the frame address. Address changes alone can
be ordinary buffer rotation. The replay checks the actual digit rectangles
and verifies all nine video words pass through unmodified. For field tests,
film the display from standby through the appearance of the REC timer;
capture LCD and EVF separately. Do not run the card down to zero.

### V5 local preview observations

The two V4 camera recordings show the source changing from 1024 × 768
to 1024 × 576 on the LCD and 1280 × 960 to 1280 × 720 on the EVF.
Pitch stayed at 320, both steps at 4096 and the destination rectangles
stayed fixed. The REC change mask `0010` (decimal) flags the address low
word and source dimensions, not a moving x coordinate. This does not
identify where the seam originates or prove the pixels are valid.

The trial redirects the branch at `0x0250FEAC` in `0x0250F854`.
It requests a narrower secondary surface for the local REC path:
768 × 576 or 960 × 720. This changes active width only, **not** the
1280-pixel pitch, height, buffer address, other output or shared layout
tables. The 25% reduction in active pixels is not a measured bandwidth
saving. The normal bounded fit uses the actual LCDC1 source; for the
trial sizes the expected final Q12 steps are 3072 on both axes.

On ordinary REC redraws, the one-line HUD shows `5`, LCDC1 source width
and height, then Live View state, stream, route, mode and format
(`0x032BD278` offsets `1C`, `155`, `15F`, `F2`, `2CEF` in hex).
Check the first three fields after the timer appears. The ARM replay
checks the size builder against stock with identical inputs, the ring
writer `0x02514ADC`, the local submission `0x02512E04` and, separately,
synthetic LCDC1 commits. Only a camera can confirm the actual input
path, field of view, colour and stability.

### V6 local preview and edge trim

Use `--profile full --monitor-43` (not `--monitor-probe`).
The V5 LCD clip still showed `1024 0576` in state 14 and a fixed wrap
of about 12–14 LCD columns. Stock `0x0136A42C` maps **both** device 0
and 1 to the LCD layout on route 0. V5 only handled 0. Replay reproduces
the missed case on 1; the V5 clip did not report the actual device ID.
V6 accepts both IDs with the exact LCD dimensions and retains the EVF
request for ID 2.

In the earlier V6 path, the LCDC1 hook skips 16 columns
(32 bytes) at the left of each short preview and reduces the declared
width accordingly. It trims 6 rows at either end for 4:3, or 4 above
and 5 below if stock still supplies 16:9. The resulting 752 × 564 or
944 × 708 picture fills the panel. This is a small monitoring crop,
not a reconstruction of missing pixels. It never changes the recording
or writes to YUV memory. The display address is derived from the current
shadow on every commit; pitch and bank are unchanged. Unrecognized
geometry, offsets, unaligned addresses or a possible bank crossing skip
the trim. At standby or drain the stock commit passes through.

On this legacy path, the EVF preview can store Cb and Cr
exchanged after the first rows. Yellow then appears cyan, and a thin
strip at the top keeps the earlier colour. The three calls of
`0x02512E04` now run `pro_monitor_submit` first. On the EVF only, the
wrapper looks through the first rows for one whose chroma is the
exchange of the body, restores Cb/Cr from the first later row that
matches the body, and cleans the cache. A near-neutral leading row is
left unchanged. Row 0 is not used as the reference:
a camera read of that row did not match the visible top edge. A correct
frame, the LCD, and a second submission of the same buffer are left
unchanged. The recorded file is not touched. The leading rows can still
sit at a different horizontal place from the body; that shift is
separate from the chroma restore.

### Full-size 4:3 preview and recording overlay

With `--monitor-43`, both 4:3 movie modes follow GFX Cinema Firmware in
standby and recording. At `0x0250FD9C`, after the HDMI check, the local
preview takes the stock full-panel 4:3 branch at `0x0250FE5C`: 1024 × 768
on the LCD and 1280 × 960 on the EVF. The pitch remains 1280 pixels.

The UI reads 4:3, so the camera's text is drawn over the picture. The local
layout selects the existing full-panel row; both layout tables remain stock.
While the 4:3 table is loaded, standby uses Cinema's full-sensor readout,
the EVF DMA offset is zero and digital stabilization is disabled. Leaving
the mode restores these words.

<a id="monitor-revision-7"></a>
### Monitor revision 7 (build 24): 3840 × 2880 only

Builds 19/20 changed ISP rows alone; build 22 changed them temporarily for
preview. All froze at REC on the camera. Build 23 restored rows 21/22.
Revision 7 instead switches the following together under the movie pool lock:

- GFX Cinema Firmware v9.2.1 Mode 4 (10-bit) sensor mode 40, SLVS-EC window,
  3868 × 2896 active area, optical black index 16, single and dual ROI tables,
  two 1456-line strips, ISP rows 23/24 for both outputs and contrast AF.
  Movie AF-S and AF-C keep hunting when the Mode 4 readout has no PDAF.
- The running image and local Live View use 4:3. Mode 13 accepts aspect 0
  and maps it to 4K. The encoder scans alias `(8,0)` to `(8,2)` only for row
  matching. Both dimension slots return 3840 × 2880. Stored settings stay
  unchanged, unlike the Cinema menu.
- Sixteen 2940-line output slots. Fifteen precede the existing encoder
  reference extension and one occupies the first shortened chunk's tail.
  The local ten RAW buffers, reference pages, chunk limits and bitrate
  checks are retained. Do not import physical addresses from another build.
- No in-place EVF chroma rewrite or 16-column trim for FULL. A native
  frame passes through unchanged. The hardware fit remains available for a
  letterboxed window without moving the source address.

Generate the two tables with `python tools/make_cinema_words.py FWUP0026.DAT`
or add `--check` to verify them. `tests/replay_uhd_hfr.py` executes both
encoder scans, both ISP channels and the display hooks in each packed slot.
The expected vertical endpoint is 2934 instead of 2571. Replay does not
exercise real DMA timing. Check REC/stop, colours, all four edges of a grid,
LCD/EVF switching and at least a minute of real recording before relying on it.

### Shared overlays and smaller mode

The ordinary recording overlay replaces the diagnostic line. Both displays
show a 12-pixel red border during recording and a green luma waveform at
the lower right. The waveform also appears in 4:3 movie standby, without
the red border, and is drawn by the UI task at about 7.5 updates per second.
It reads only existing mapped video memory and does not change recorded files.

<a id="monitor-revision-8"></a>
### Monitor revision 8 (build 25): 2880 × 2160

Build 24 was confirmed working on the camera in 3840 × 2880.
Revision 8 applies the same Mode 4 capture, ISP rows 23/24, native 4:3
ratio and LCD/EVF submission to 2880 × 2160 at 23.98, 24, 25 and 29.97p.
Both dimension slots return 2880 × 2160 in this mode. The smaller mode
retains its existing RAW addresses, 22 output pictures of 2160 lines and
full-size compressed-data buffers. Its RAW publisher reports the expanded
RAW capacity, as in 3840 × 2880. Neither size applies the legacy
16-column trim or in-place EVF chroma rewrite. Stock UHD and UHD 50/60p
retain their previous display. Revision 8 still requires a camera test
for 2880 × 2160.

### LCD and EVF switching during 4:3 recording

In Live View state 14, `0x02513250` waits until the queued preview width
matches the stock layout before it calls the switch completion callback.
The stock layout expects 1024 for the LCD and 1280 for the EVF, whereas
the 4:3 preview is 768 or 960. Without an additional check, the callback
never runs. The branch at `0x0251329C` now also accepts the 4:3 preview
when its width, height and pitch match the target display. A frame from
the other display still waits. The queued metadata and the displayed
picture remain unchanged, and the stock completion callback runs as before.
This also accepts a queued 4:3 frame if recording stopped during the switch.

The V6 HUD reads `6`, incoming width and height, Live View state, device,
route, incoming horizontal Q12 step and columns skipped on the latest
matching commit (`0016` or `0000`). The HUD reports register settings,
not the resulting pixels. Verify the seam, proportions and framing on
both displays against a saved clip with a stationary subject.

### Display fitting without --monitor-43

In a 2.13 replay, requests 91–98 still selected auxiliary rows 21/22
(3864 × 2174) at `0x02367DC0` with the full-gate table loaded. These rows
are shared with other processing. This does not prove what happens two
seconds into a live recording. The display-only workaround assumes the
current movie scan contains a squeezed 4:3 picture. It anchors the main
picture at the panel origin and fits that scan to the panel, bounded by
source size and pitch. It never reuses the previous frame's buffer or
increases the sampled extent. No HDMI, sensor or encoder parameters change.

The display interrupt checks the active recording owner and pool, the open
clip and the loaded FULL descriptors (2880 lines, 20 output pictures). It
does not re-evaluate the menu selection. At drain or standby the next stock
commit passes through even if the clip pointer is still present. Full menus
and pending UI transitions also suspend the correction.

Fit the main window even with REC margins (at least 80% of panel width).
For a non-native 1024 × 576/864 or 1280 × 720 canvas, require agreement
with the single powered LCD or EVF. The register packing at `0x01268E14`
and `0x01269094` uses 13 bits per origin, 12 per dimension and 15 per
step. Preserve the other bits when updating those three registers.

`tests/replay_uhd_hfr.py` runs both stock layout selectors and the descriptor
writer with synthetic inputs, then separately feeds synthetic shadows through
the stock register sequence and packed A/B dispatch. The previous filter rejected a simulated
960 × 540 window at x=32 on the LCD. This is a regression case, not a
capture of the camera's REC layout. Tests also cover a 1152 × 648 EVF
window, alternate buffers, horizontal shifts, clip drain and non-gate
controls. Replay does not model the hardware's frame contents, colour or
scan timing. Check both displays on the camera against a stationary grid
and the recorded file.

## Why Surround View failed on 20 December

1. The old test needed `0x01CBFC9D == 1`. That byte holds the last accepted UI action. BACK from Setup leaves 4 and a half press leaves 5, so the frame stayed hidden until Playback reset it.
2. Stock clears and copies the whole UI buffer on every UI frame, which wiped the matte. The old hook painted it again inside the display interrupt, about 1.62 million instructions each time. Recorded display commits fell from 50–56 to about 28 a second. The link to the power-cycle warning is likely but not proven.

The matte is now part of the UI frame. It takes 8 rectangles and about 1,500 instructions, none of them in an interrupt.

## FALSE COLOR and EV ZONES

Both are choices in CINEMA SCOPES. The display shows a coloured 256 by 192 copy of the live picture, made up to 20 times a second and enlarged by the display hardware. Recording and photos are not touched. If the copy is more than 0.6 seconds old, the plain picture comes back. DIRECTORS PIP still shows the plain picture in its window.

The live picture is read only while Live View or movie is running. Before each of the 192 rows the code checks that:

- the stock UI mode at `0x01CBFC98` is 3
- the pending mode at `0x01CBFC9B` is 0. Stock sets it as it starts to leave for Playback (4), Setup (5), sleep (13) or power-off (14, 15)
- no menu is open (`0x01B08A24`) and the video layer is on
- the pass has used less than 4 ms, by stock timer 7

A pass also starts only if the display was given a new picture within the last 0.3 seconds. A pass that runs out of time goes on from the same row 40 to 50 ms later, so slow memory lowers the refresh rate and does not hold up the interface. When stock goes to sleep or powers off, the message wait is the stock one again.

**EV ZONES** shows stops above and below middle grey, one colour a stop from -6 to +6. Each zone is centred on a whole stop, so 0 runs from half a stop under to half a stop over. White means the sensor is full. Black is darker than -6, or too dark for the picture to tell.

**FALSE COLOR** goes by the level of the picture on screen, 0 to 100 percent. Plain grey means nothing to report.

| Colour | Meaning |
|---|---|
| Blue | Bottom 1 percent |
| Teal | 1 to 4 percent |
| Green | Middle grey, a quarter stop each way |
| Sand | One stop over middle grey, a quarter stop each way |
| Amber | 93 to 98.5 percent |
| Magenta | Above 98.5 percent |

The strip at the bottom left shows the same colours. For FALSE COLOR the mark and the middle number give the level of middle grey for the active picture, for example 46 for F-Log and 38 for HLG.

### Where the stops come from

The log tables get a picture that has already been toned, so a log formula alone would give wrong stops. Instead, light levels from sensor black to sensor full are run through the tables that the camera has loaded for the live picture: the gain curve, the tone curve and the 16 x 16 x 16 colour table. That gives the screen level of every sixteenth of a stop, and the zones are read back from it. Film looks, recipes, D-range, F-Log, HLG, custom tables and log tables are covered because each of them works by changing those tables. The tables are only read.

F-Log and HLG put middle grey at 45.9 and 38 percent of their own signal. For film pictures it is where the tables of the stock standard film show level 118 of 255.

The stops are approximate:

- The live picture has 8 bits. Below about -4 on film pictures several stops share one level.
- Strongly coloured subjects are read by their brightness alone.
- The section widths of the gain curve are inferred. They reproduce the published F-Log curve to about 0.15 stop.
- The zones describe the picture on screen. If exposure preview is off, that is not the exposure you will get.

If the tables fail a check, EV ZONES shows `--` and leaves the picture alone, and FALSE COLOR drops the two bands tied to middle grey.

### Memory

The coloured copy and its tables take 100,992 bytes. They are borrowed from `uiMPL001`, the 768,000 byte heap in which stock's interface keeps its mailboxes, only while one of the two options is on.

- Stock takes memory there in one place, `0x012B6910`, when it makes a mailbox. All 73 places that make a mailbox with a fixed number have already run in Live View. The other 10 ask for about 5 KB each.
- 329,116 bytes were free in the emulated camera in Live View, the menu, the Q menu and Playback, and stock had never written there. Movie mode was not run. At least 131,072 always stay with stock. If that is not possible, the legend shows `--` and the picture stays as it is.
- The request never waits. It is made only in Live View, never while stock is leaving it.
- With the option off, the memory goes back at the next interface frame in Live View, once the display has left the copy for 50 ms. In menus, Playback, sleep and at power-off nothing is read or written there and nothing is given back: no change of mode takes this heap away.

The tables are built in the message wait, not in a frame that holds the drawing lock. Before every step, at most about 4,400 instructions, the code asks whether stock is leaving Live View.

## Viewfinder

Sizes are written for the 1024 x 768 rear screen and grow by 5/4 on the 1280 x 960 viewfinder. The tele window and the squeeze follow the size of the video picture. The film label looks for the stock icons beside it at each place they can be, and is not drawn if it finds none.

## Starlight

With STARLIGHT MODE on, marks, numbers, focus boxes, the horizon line, the level display and the timecode turn red. Plain text and marks take the red of the stock icons, read from the stock palette. The brightest red means locked or level. The coloured pictures and their strips keep their colours, because the colours are the information.

## Live inputs

| Input | Source |
|---|---|
| Picture | Displayed YUV 4:2:2 buffer from the LCDC1 shadow registers, byte order Y0 Y1 Cb Cr |
| Live picture settings | `0x02D6CD18`: film, F-Log or HLG |
| Live picture tables | `0x02D6E544`, the monitor part of the stock output block, and the colour table at `0x029152E0` |
| Level | Stock level task at `0x018798D0` |
| Focus | Newest finished row of the stock history at `0x02AB3994` |
| Focal length | Lens name at `0x0552803A`. Zooms give no single value, so pan, keystone and focal length frames stay hidden |

Movement and pan come from matching small strips of the picture. The gyro does not reach the main processor on any path traced so far.

## Test

`PYTHONPATH=. python3 tests/trace_live_assist.py RAM BUILD/_build` checks every overlay and the display writes on both slots.

`python3 tests/replay_zones.py CARD_DIR --stock-ram RAM --cfgdata CFGDATA --lib LIBUNICORN` lets the stock builder make the tables for 47 picture settings and checks that every whole stop lands in its own zone.
