# Credits and licence

This project is licensed under the **GNU General Public License, version 2 only** (GPL-2.0-only). See [LICENSE](LICENSE).

## Base version

This tree is a modification of [YutingXu/GFX100SFirmwarePatch](https://github.com/YutingXu/GFX100SFirmwarePatch) **0.2**.

- Tag: [`v0.2`](https://github.com/YutingXu/GFX100SFirmwarePatch/releases/tag/v0.2)
- Commit: [`eb4f15e216a5b273f7ce2d41145ba94cdf9c2a9c`](https://github.com/YutingXu/GFX100SFirmwarePatch/commit/eb4f15e216a5b273f7ce2d41145ba94cdf9c2a9c)
- Published: 24 December 2026
- Target: Fujifilm GFX100S firmware 2.13

The later changes are LUT FOLDER for LT1 to LT64, the LUT folder listing of up to 64 names, CUSTOM 3D LUT starting as STILLS + DISPLAY with the first LUT in LT1 loaded at the shooting screen, LUT OPACITY, the swipe-down LUT box, the swipe-left shooting curve, `GFXPRO.CFG` on the card in slot 1, the 4:3 request 95 to 98 sensor window, the 3840 x 2880 picture queue of 11, 4K 16:9 at 50p and 59.94p, and full-screen 4:3 monitoring for the remaining 4:3 sizes.

Version 0.1.0 was published on 19 December 2026 with a GPL-3.0 label and without some of the credits below. That was wrong. Parts of it were adapted from GPL-2.0 projects. This file corrects the record.

## Code adapted from other projects

### LiveCrop T7.1

[Zane0227/GFX100S-LiveCrop](https://github.com/Zane0227/GFX100S-LiveCrop/tree/0f626e8863fdf2b4565fcbb6fdba3de6b1ab265b/src), GPL-2.0-only, based on the digital crop work in [xlxsui/gfx100s-firmware](https://github.com/xlxsui/gfx100s-firmware/tree/a9fa3772e30668c536f64504c5a808e003097703/src/digital_crop).
On 28 December 2026 `live.S`, `crop_rsz_t7.S` and `jpeg_profiles.S` were adapted in `payload/src/pro_live_crop.S` and `packer/live_crop.py` for FWUP0026 addresses, A/B dispatch, a RAM-only Fn1 shortcut, L-only per-shot sizing and a common JPEG lookup hook. No upstream boot image, guide-setting writes, OSD replacement or postview hook is included.

### fujimod

[justjake/fujimod](https://github.com/justjake/fujimod), also at [openfugaku/openfugaku-tools](https://github.com/openfugaku/openfugaku-tools). GPL-2.0-only. Compared with commit `21037a1da` of 16 December 2026.

The parts below are Python versions of fujimod's Rust code. Yuting Xu ported and changed them for the GFX100S in December 2026. They were first published here on 19 December 2026.

| Our file and function | fujimod source |
|---|---|
| `packer/hyb2_sd_pack.py`: `build_xp4_ffinit`, `_decode_branch`, `_mov_half`, `_replace_mov_imm16` | `crates/recovery/src/xp4.rs` |
| `packer/hyb2_sd_pack.py`: `_install_fast_read`, `_find_branch_site` | `crates/recovery/src/xp4/sd_card_fast_read.rs` |
| `packer/hyb2_sd_pack.py`: `_attach_early_green_led` | `crates/recovery/src/early_led.rs`, `crates/recovery/src/xp4.rs` |
| `packer/hyb2_sd_pack.py`: `verified_green_led_writes` | `crates/recovery/src/green_led/initialization.rs` |
| `packer/dat_unpack.py`: `decompress_method4` | `crates/firmware/src/lib.rs`, `decode_method4` |

What we changed: rewritten in Python, limited to the GFX100S with firmware 2.13, with our own checks added. The HYB2 image format and the two-slot layout are ours.

Authors named in the history of these fujimod files include Jake Teton-Landis (loader, green lamp and firmware decoder), byxk (fast card read) and fr0styx. The project's own history has the full list.

**Loader files.** Building also needs six small files from fujimod: the XP4 loader, the early lamp program and the fast card read program, each with a description file. They are not in this repository. `patch.py` downloads them from fujimod at commit `52f503729` and checks their size and SHA-256. [packer/loader_files.py](packer/loader_files.py) has the exact addresses.

### xlxsui/gfx100s-firmware

[xlxsui/gfx100s-firmware](https://github.com/xlxsui/gfx100s-firmware), GPL-2.0. The author name in its history is liweijin.

- `payload/src/eye_fast_neon.c` contains the region structure and parts of the patch resampling from `src/eye_search/native_eye_flow.c` (commit `b9532fb`, 5 December 2026). Yuting Xu changed them for firmware 2.13 on 17 December 2026 and again on 20 and 22 December 2026. The search around them is our own faster version. The region ranking in v0.1.0 also came from that file. It was never switched on, and 0.2 removes it.
- `payload/src/pro_eye_retry.c` uses the same idea as `src/eye_search/native_eye_window36.c`: search a smaller window first and try again when one eye is missing. The code is our own.
- `payload/src/pro_uhd_hfr.c` follows the 4K 50p and 59.94p readout in that project: the fast sensor modes, the UHD rate list, the half-height RAW geometry, and the 59.94p source-slot handoff. The code here is written for the GFX100S 2.13 application. Their published build uses a 2.12 application image, so those addresses were not copied.

### YuYue1208/gfx-cinema-firmware

[YuYue1208/gfx-cinema-firmware](https://github.com/YuYue1208/gfx-cinema-firmware) v9.2.1, GPL-2.0. The `--monitor-43` build follows its 10-bit Mode 4 sensor, image processing, autofocus and display configuration for both 4:3 sizes. Movie AF-S and AF-C continue with contrast AF while that table is loaded. The tables are generated by `tools/make_cinema_words.py`; the display hooks are in `payload/src/pro_cinema_display.c`. Memory allocations are those of this project.

### xt3-cfw

fujimod's fast card read follows the read plan of [xt3-cfw](https://github.com/johnborillo/xt3-cfw), and our port follows fujimod's. It is distributed under this notice:

> MIT License
>
> Copyright (c) 2026 the xt3-cfw contributors
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Bird model

`BIRD.GSC`, a separate file on the release page, is our own small network, GPL-2.0-only. It started from random numbers and was trained on 54,906 photos from [Open Images V7](https://storage.googleapis.com/openimages/web/index.html) and on no other photos. Annotations by Google LLC, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Images listed as [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). No photos are included. A separate detector, RF-DETR Nano, was used to remove 744 training photos that looked like unlabelled birds. We have not checked what RF-DETR Nano itself was trained on. `tools/pack_subject.py` writes the file format.

## People and eye models

`PEOPLE.GSC` and `EYE.GSC`, two separate files on the release page, are our own small networks, GPL-2.0-only. Both started from random numbers and were trained only on photos from [Open Images V7](https://storage.googleapis.com/openimages/web/index.html). `PEOPLE.GSC` was trained on 306,325 photos, `EYE.GSC` on small cut-outs from training photos of the same collection. Two larger networks helped with the training. They are our own, also started from random numbers and saw the same photos. Annotations by Google LLC, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Images listed as [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). No photos are included. The networks find faces and eyes. They do not recognise anyone.

## Animal and vehicle models

`ANIMAL.GSC` and `VEHICLE.GSC`, two separate files on the release page, are our own small networks, GPL-2.0-only. They were trained only on photos from [Open Images V7](https://storage.googleapis.com/openimages/web/index.html). Annotations by Google LLC, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Images listed as [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). No photos are included.

## Icons and letters

[tools/gen_artwork.py](tools/gen_artwork.py) draws the tables that it lists, such as icons, film labels, small letters and countdown digits, from coordinates and letter grids written in that file. It reads no font, screen picture or firmware. Two small 5x7 letter tables for the top display, `k_font_5x7` in `pro_toplcd_hud.c` and `k_ss_glyphs` in `pro_soft_sleep.c`, have been in this project since v0.1.0. Their origin is unknown, and we plan to replace them. The camera's own icons and letters can appear beside ours. They are read from your camera while it runs and are not included here.

## Where the numbers come from

- **NATURAL and NATURAL REPRO.** These numbers have three different origins. The daylight matrix comes from public camera data: LibRaw, RawSpeed and RawTherapee publish the same GFX100S matrix. The tungsten matrix is calculated from camera colour matrices that were obtained by analysing another product. The curves, the colour strength by brightness and the hue corrections are fitted to match an output.
- **REALA ACE, FORTE CHROME, WARM NEG+ and NATURAL COLOR.** Hand-made matrices and curves. REALA ACE, FORTE CHROME and WARM NEG+ are inspired by Fujifilm film looks and are not copies of them.
- **Log curves.** Written from published formulas, such as ACEScct and HLG, or our own formulas. They are applied after the camera's film simulation, so the clips do not follow those standards.
- **JPEG, HLG, PQ, sRGB and CRC tables.** From the published standards.

## What is not included

You supply your own official `FWUP0026.DAT` when you build. Menu text and tables are read from it while you build. The finished `ffboot.bin` and `ffinit.bin` contain parts of that firmware, which this licence cannot cover.

This repository does not include `ffinit.bin` or `ffboot.bin`. Build those files from your own official firmware. Any pair you build is unofficial, comes with no warranty, and must not be sold or bundled into a paid product or service.

This repository includes no trained model. The model files are separate files on the release page.

## Names

Fujifilm, GFX, REALA and other product names belong to their owners. They are used only to say what this project works with or was inspired by. This project is not made, approved or supported by Fujifilm or by any of the projects above.

## No warranty

This is experimental software for a camera. It can lose pictures, damage a card's contents or make the camera stop responding, and it could damage the camera. To the extent the law allows, it comes with no warranty and the authors accept no liability. See sections 11 and 12 of the [licence](LICENSE).
