# Changelog

## Changes on top of 0.2

### Exp11, 31 December 2026

中文：

- 当前版本为 Exp11。仓库不再附带 `ffinit.bin`、`ffboot.bin` 或 `SD` 文件夹。请用自己的官方 `FWUP0026.DAT` 构建，两个 BIN 必须来自同一次构建。
- 拍摄画面下滑打开 LUT 框，可换 LT 文件夹和 `.CUB` 文件，并用 0% 到 100% 的滑条调透明度。左滑打开拍摄曲线，可调 RGB 或单独的 R、G、B，最多 16 个控制点。曲线控制点已加大，便于在小屏幕上按住拖动。
- LUT OPACITY 默认 100%。菜单按 10% 一档，下滑框按 1% 一档。加载的 LUT 按这个比例和未加 LUT 的画面混合。
- 上次的 LUT 设置和曲线写在卡槽 1 的 `GFXPRO.CFG`。不换这张卡时，关机后可以恢复。
- 2.9K 4:3、4K 4:3 的 40p 和 59.94p、LIVE CROP，以及若干较少使用的机内功能已去掉。4K 4:3 和 3.2K 4:3 在没有 PDAF 的 Mode 4 读取下，录像自动对焦继续用反差对焦寻找。
- 若干项目还没有在相机上完整核对。

English:

- The current version is Exp11. This repository no longer ships `ffinit.bin`, `ffboot.bin` or an `SD` folder. Build with your own official `FWUP0026.DAT`. Both BIN files must come from the same build.
- A swipe down on the shooting screen opens the LUT box, where the LT folder and `.CUB` file can be changed and opacity can be set from 0% to 100%. A swipe left opens the shooting curve: RGB together or R, G and B apart, with up to 16 points. The curve points are larger, so they are easier to grab on the small screen.
- LUT OPACITY starts at 100%. The menu uses steps of 10%, and the swipe box uses steps of 1%. The loaded LUT is mixed with the ungraded picture by that amount.
- The last LUT settings and the curve are written to `GFXPRO.CFG` on the card in slot 1. They come back after power off if that card is not changed.
- 2.9K 4:3, 4K 4:3 at 40p and 59.94p, LIVE CROP, and several less-used camera features are no longer offered. Movie AF-S and AF-C keep hunting with contrast AF on the Mode 4 readout used by 4K 4:3 and 3.2K 4:3, which has no PDAF.
- Several of these items still need a full camera check.

### Curve points, 31 December 2026

- The shooting-curve points are larger squares, and a press near a square still grabs it for dragging. The graph is a little smaller so those squares stay inside the box. A camera check is still needed.

### Slot 1 look file, 31 December 2026

- The last CUSTOM 3D LUT mode, LUT folder, LUT file, LUT OPACITY, T-Fn3 folder and file, and the shooting curve are written to `GFXPRO.CFG` on the card in slot 1. They come back after power off if that card is not changed. A missing, swapped or damaged file uses the earlier start: LT1, the first `.CUB`, opacity 100%, and a straight curve. The file is not written while a photo is being taken or saved. Stock BKUP is not used. A camera check is still needed.

### Shooting curve, 31 December 2026

- The swipe-left curve now joins its points with a smooth monotone curve. The camera box shows the quarter grid, the original straight line, `IN` and `OUT` of the selected point, and the `TAP ADD` / `DRAG MOVE` hints. RGB and R, G, B stay separate. A camera check is still needed.

### LUT opacity, 31 December 2026

- Image Quality has LUT OPACITY, from 100% to 0% in steps of 10. The default is 100%. The loaded card LUT is mixed with the ungraded picture by that amount. The swipe-down LUT box has an OPACITY slider from 0% to 100% in steps of 1%. Dragging it updates Live View, and the value is written to `GFXPRO.CFG` when the finger lifts. A camera check is still needed.

### Features closed, 30 December 2026

- LIVE CROP, the cinema scopes and false colour, Directors PIP, the keystone guide, the shake meter, Surround View, the sub-monitor display, anamorphic preview, the T-Fn1 and T-Fn4 folder and file rows, RAW conversion to HDR HIF, LIVE GND and focus stack are no longer offered. LEVEL / STATUS, LIVE ND, T-Fn2, T-Fn3, the swipe-down LUT box and the swipe-left curve stay. Swipe up and swipe right keep the stock T-Fn action unless T-Fn3 is given a file.

### Movie modes closed, 30 December 2026

- 2880 x 2160 is no longer offered. 3840 x 2880 keeps 23.98p and 24p. Its 40p and 59.94p items are closed. 3200 x 2400 still records at 23.98 to 29.97p and 59.94p. Old 2880 x 2160 clips can still play.

### Shooting curve, 30 December 2026

- A swipe left on the shooting screen opens a curve box. RGB can be moved together or one channel at a time. The graph takes up to 16 points, joined by straight spans. The curve rewrites the same 31-knot tone stage as stock, after the film, log and recipe. Swipe left no longer runs T-Fn2. A camera check is still needed.

### 4:3 contrast AF, 30 December 2026

- 3840 x 2880, 3200 x 2400 and 2880 x 2160 use the Mode 4 readout, which has no PDAF. The earlier table already switched those sizes to contrast AF, but movie AF-S then reported a lock and AF-C stopped. Both now keep hunting. Request 202 stays the stock contrast-AF live view. A camera check is still needed.

### LUT swipe box, 29 December 2026

- A swipe down on the shooting screen opens a box. In it the LT folder and the `.CUB` file can be changed. The stock T-Fn4 action, such as a saved ISO shortcut, no longer runs on that swipe. The new table is attached only after the menu is open or the live-view video plane is off.
- On a camera the box opened as a half-clear black frame. A white line at the bottom flickered, and the folder and file names stayed hidden except for a moment on a half press of the shutter. The box is now drawn with the live-view frame, not in the display interrupt. A later camera photo showed the folder name and the `.CUB` names.
- The box uses the stock menu list: y 64 to 688, rows of 78 px, and a header and BACK bar of the same height. The file list is two columns, twelve names a page, and a flick moves one page. The folder list stays one column of six names, and a flick still moves one row. Choosing a file marks it blue at once. On a camera, loading a file then left the shooting picture black until a photo was taken. The photo and the Live View after it showed the new filter. The load now copies the new table into the picture that is already showing, and does not ask Live View for a new picture. That change has not been tried on a camera.
- Swipe up, left and right stay T-Fn1 to T-Fn3. Button/Dial still has a folder and a file for those three. OFF keeps the stock T-Fn action.

### T-Fn LUT swipe, 29 December 2026

- On the viewfinder, swipe up, left, right and down are T-Fn1 to T-Fn4. Button/Dial now has a folder and a file for each one. OFF keeps the stock T-Fn action. Choosing a `.CUB` makes that swipe load the file from LT1 to LT64 and turn CUSTOM 3D LUT on. The choice is RAM-only.

### Exp10: 3.2K 4:3 badge, 29 December 2026

- MOVIE MODE draws 3200 x 2400 with the same film-frame badge, size rail and Q-menu tile as 3840 x 2880 and 2880 x 2160. The badge reads 3.2K 4:3. The hidden 1:1 crop no longer owns that badge.
- 4K 4:3 supports only Long GOP encoding. The Chinese and English notes say to set compression to Long GOP and not to use ALL-I.
- That Exp10 publication also placed `ffinit.bin`, `ffboot.bin`, `LT1`, `LT2` and `LT3` in an `SD` folder. Those BIN files were unofficial, provided with no warranty, and limited to personal non-commercial testing. The `SD` folder was later removed from the repository.

### Exp9: 4K 4:3 at 40p, 29 December 2026

- The 3840 x 2880 rate that stands on the stock 50p item is now 40p. While that size is selected the item shows 40P. Request 208 keeps the 3882 x 1456 readout. The sensor frame is 2256 lines, 39.99 fps at 72 MHz and 798 clocks. The recorder count, MVE rate and 4:3 50p movie rows follow 40 fps. Pool 6, 16 pictures and the request 208 handoff stay the same. 2880 x 2160 and 3200 x 2400 do not gain this rate. Timecode still counts the 50p way.

### Exp8: 3.2K 4:3, 29 December 2026

- `--gate-43-60` also opens 3200 x 2400. The size records at 23.98, 24, 25, 29.97 and 59.94p. 59.94p uses the same request 208 readout as 2880 x 2160. The height is above 2160, so the mode keeps the 3840 x 2880 pool: 16 pictures of 2940 lines and pool 6. 50p stays closed for this size.

### Exp7: 4K 4:3 at 45p, 29 December 2026

- `--gate-43-60` also opens 3840 x 2880 at 45p. The mode stands on the stock 50p item, shows 45P while that size is selected, and retimes request 208 to 2005 lines. The recorder count, MVE rate and 4:3 50p movie rows follow 45 fps. Pool 6, 16 pictures and the request 208 handoff stay the same as 4K 4:3 at 59.94p. 2880 x 2160 does not gain this rate. Timecode still counts the 50p way.

### Exp6: 4K 4:3 at 59.94p and stronger LiveCrop, 28 December 2026

- `--gate-43-60` also opens 3840 x 2880 at 59.94p. The mode keeps the FULL output pool, 16 pictures and encoder reference pages, and uses the request 208 readout, ten stock RAW addresses and the 59.94p handoff from the 2.9K experiment. ISP row 25 scales the 3882 x 1456 image to 3840 x 2880. The stock high-frame-rate selector is redirected to pool 6 only for this size and rate.
- `--live-crop` adds 3x, 4x and 8x. The JPEG sizes are 3872 x 2904, 2912 x 2184 and 1440 x 1080, the nearest 4:3 crops whose removed width is a whole zoom step. 11648 is not divisible by 3 or 8.

### Exp5: 2.9K 4:3 at 59.94p and LiveCrop, 28 December 2026

- `--profile full --monitor-43 --gate-43-60` adds 2880 x 2160 recording at 59.94p with the subsampled readout of request 208. Exp4 still repeated four pictures every ten frames. Exp5 retains the 4:3 frontend flags and restores ten independent stock UHD RAW buffers for this rate only.
- `--live-crop` adds LIVE CROP to Fn1 SHORTCUT. The port of [LiveCrop T7.1](https://github.com/Zane0227/GFX100S-LiveCrop) adapts live view, AF and native-size JPEG output for L 4:3 stills. The Fn1 setting and crop level are separate; the level starts at OFF and is latched per shot. Both experiments need camera testing.

### Build 25 (monitor revision 8), 28 December 2026

- `--profile full --monitor-43` builds the full-screen 4:3 monitoring version. Both 3840 x 2880 and 2880 x 2160 use the 10-bit Mode 4 capture pipeline from [YuYue1208/gfx-cinema-firmware](https://github.com/YuYue1208/gfx-cinema-firmware) v9.2.1, with the local buffer allocations.
- The LCD (1024 x 768) and EVF (1280 x 960) show the same 4:3 composition. Digital stabilization is disabled in these modes. Camera text, user LUTs and film simulations remain available; recording shows a red border, and a luma waveform is shown during 4:3 standby and recording.
- 3840 x 2880 uses 16 output pictures and ten independent RAW buffers. The tester confirmed that this mode works on the camera with build 24.
- 2880 x 2160 now uses the same capture and display pipeline at 23.98, 24, 25 and 29.97p, retaining its 22 output pictures and RAW mapping. Build 25 passed verification, replay tests in both slots and 24 unit tests. This new 2.9K pipeline still needs a camera test.

### Earlier changes

This tree is based on [YutingXu/GFX100SFirmwarePatch](https://github.com/YutingXu/GFX100SFirmwarePatch) 0.2, tag `v0.2`, commit `eb4f15e216a5b273f7ce2d41145ba94cdf9c2a9c`, published on 24 December 2026.

- LUT FOLDER chooses LT1 to LT64. LUT FILE lists every `.CUB` file in that folder, up to 64, and shows the file name. A `.CUBE` file must be renamed to `.CUB`. The card can hold up to 4096 LUTs.
- CUSTOM 3D LUT starts as STILLS + DISPLAY. The shooting screen loads the first listed LUT in LT1. Choosing another LT folder lists that folder and loads its first file.
- 4:3 requests 95 to 98 use the same sensor window as requests 91 to 94.
- 3840 x 2880 record start keeps a picture queue of 11. Needs a camera test.
- Experimental 4K 16:9 at 50p and 59.94p. Moved shared UHD/4:3 table updates under the movie pool lock, restored the RAW height hook's return address and corrected the 59.94p ready flag and double source-slot hold. Earlier builds showed corruption, BUSY or a freeze. Camera validation pending.

## 0.2

A test release for bug reports. Most new features have only passed simulation. The [README](README.md#what-has-been-tested) says which ones have worked on a camera.

### Licence and credits

- The licence is now GPL-2.0-only. The GPL-3.0 label on 0.1.0 was wrong.
- Credits now name the code adapted from fujimod and xlxsui/gfx100s-firmware. Earlier statements that no upstream code was used, and descriptions of parts of this project as clean-room, were wrong.
- The six fujimod loader files are no longer in this repository. `patch.py` downloads and checks them.
- The film label in 0.1.0 contained a piece of a picture of the camera's own screen. It is gone. `tools/gen_artwork.py` now draws the film labels and the other icons and letters that it lists. [NOTICE](NOTICE.md#icons-and-letters) names two small letter tables of unknown origin.

### Changed

- The added settings now stand beside the Fujifilm rows they belong to, or are choices inside Fujifilm's lists. MJPEG and RAW are in FILE FORMAT, ES SHORT LAG is in SHUTTER TYPE, STARLIGHT MODE is in DARK MENU.
- The focus calculation for contrast AF refused some peaks that the camera's own code accepts. It now gives the same answers as the camera's own code in our tests. Tested in simulation only, not on a camera.

### Fixed

- 3840 x 2880 could jump or repeat a picture a few frames later. The 16-picture pool left the recorder a queue of 5 places. Record start now keeps the stock queue of 11. Needs a camera test.
- The README of 0.1.0 said that starting without the SD card restores the stock firmware completely. That was wrong. Fujifilm's firmware comes back, but settings that our choices replaced stay replaced. See [Going back to the normal camera](README.md#going-back-to-the-normal-camera).
- Quick boot is on: the files for the card are packed smaller. On one camera, our own part of the start took about 0.31 seconds instead of 1.99.
- Full HD has a larger buffer for 600 and 720 Mb/s, experimental. On a camera, short clips had all their frames, but only about 195 Mb/s on a plain scene. The rates are upper targets, not proven. High-speed movie keeps the camera's own bitrates. In 0.1.0, one second of video at the higher rates does not fit the camera's buffer, so the recording is expected to stop by itself within the first second. For 0.1.0 this is worked out from the code, not recorded on a camera.
- Q98 and Q99 JPEG had no effect in 0.1.0. On a camera, a photo with Q99 now has a finer quality table than SUPER FINE. Q98 is not yet tried on a camera.
- SURROUND VIEW was changed after failing on a camera. It needs a new camera test.
- LIVE GND has new code. On a camera, single photos had a smooth gradient and clean colors. In an earlier version, photos in series were damaged. 0.2 has a fix for series. With the test form of 0.2-m9 the filter ran on a camera, but the pictures could not be judged. So it is not proven to work in 0.2, and not proven broken.
- BACK in a list now brings back the setting you had. The [known issues](README.md#known-issues) name the lists where it doesn't. On a camera, BACK worked in DYNAMIC RANGE, D RANGE PRIORITY, SMOOTH SKIN EFFECT, SHUTTER TYPE, SUBJECT DETECTION, MF ASSIST, JPEG QUALITY, LEVEL / STATUS and DRIVE, and with an earlier version in Fn1 SHORTCUT, SURROUND VIEW, SNAP FOCUS, DUAL GAIN and the list of movie sizes. The other lists, the Q menu and the lists on function buttons are not yet tried on a camera.
- Playback no longer waits for ever for a clip that doesn't open. Clips that the camera can't play no longer cause a system error. Only tested in simulation, not yet tried on a camera.
- TOUCH IN MENUS is new code and off by default. It opens pages, rows and tabs, and sets values with one tap. Number lists, LANGUAGE, DATE/TIME, FORMAT and RESET react to the keys only. On a camera, an earlier version was slow and ignored taps on values. The faster version in 0.2 is not yet tried on a camera. In 0.1.0, tests of the code showed that a quick second tap could reach Live View, that a tap could act on the list behind the FORMAT question, that a flick to the left counted as OK, and that some taps hit the row beside.

### Known limits

- HLG in OPENLOG / HLG is not real HLG, although its clips carry an HLG tag. In 0.1.0 none of the profiles was true log. See [Movie profiles](README.md#movie-profiles).

### Added

- Movies: shutter angle and synchro scan. The 500 Mb/s that 0.1.0 already had is now recorded on a camera too, in UHD at 24p and 29.97p. The rest: not yet tried on a camera.
- DR800 in DYNAMIC RANGE has new code. In a camera test, photos from an earlier version were about one stop too bright. On a camera, in one scene, the DR800 photo was as bright as the DR100 photo, and its RAW file was 0.96 stops darker than with DR400. That is the extra room for highlights.
- ES SHORT LAG for single photos with the electronic shutter, experimental. On a camera, with the electronic shutter in 16 bit, the time from full press to the end of the shot fell from 385 to 45 milliseconds, two photos each. We have not finished checking those photos for faults, and 14 bit has not been tried.
- Ultra HDR JPEG. On a camera, with the test form of 0.2-m9, one photo had its brightness map in the JPEG, and with JPEG QUALITY back on OFF the next photo was an ordinary JPEG. An earlier version saved an ordinary JPEG with CLARITY 0. The CLARITY setting of the new photo was not noted, so the fix for that is only proven in simulation.
- RAW CONV. HDR HIF in the playback menu. In a camera test, an earlier version saved no file. 0.2 has a fix. The new version is only tested in simulation, not yet tried on a camera.
- LIVE ND: On a camera, with build 0.2-m7, the build before the movie-rate fix, LIVE ND 2 in mode M took three photos with one press and merged them in 30 to 35 seconds, in all three tries. In the one series whose RAW files were compared, the third RAW was the average of the first two. LIVE ND 8 was only stopped on purpose, so no finished LIVE ND 8 exists yet. LIVE ND 4 and 16 have only been tested in simulation.
- STAR TRAILS: Only tested in simulation, not yet tried on a camera.
- HDR MERGE in BKT: On a camera, with build 0.2-m7, the build before the movie-rate fix, one press with HDR MERGE took a bracket of three photos, and the camera reported it as merged, in all three tries. Whether the merged picture is right has not been checked yet.
- LIVE ND, STAR TRAILS and HDR MERGE take and merge a series with one press. LIVE ND and STAR TRAILS need the same exposure for every photo: use mode M with a fixed ISO. HDR MERGE needs AE BKT SETTING on 3 frames and CONTINUOUS.
- CLARITY SPEED with the choice AHEAD: the next photo while Clarity is still working. Only tested in simulation, not yet tried on a camera.
- Movies in 4:3 at 2880 x 2160 and 3840 x 2880. 2880 x 2160: On a camera, an earlier build recorded 2880 x 2160 chosen in the menu, 11 seconds each at 23.98p and 29.97p, with all 264 and 330 frames. With build 0.2-m7, the build before the movie-rate fix, 10 seconds at 23.98p had all 240 frames, but a recording at 29.97p could not be stopped, and the clip was lost. With the fix, in build 0.2-m8, 11 seconds each at 23.98p and 29.97p ended normally, with all 264 and 330 frames. So did 10 seconds at 23.98p and 11 seconds at 29.97p with build 0.2-m9, with all 240 and 330 frames, and three clips of 10 seconds at 24p, with all 240 frames each. 25p was only recorded with the size loaded over USB. 3840 x 2880: On a camera, with the test form of 0.2-m9, three short clips were recorded, all at 23.98p, Long GOP and 100 Mb/s: two in H.264, 3 and 4 seconds, and one in H.265, 5 seconds. The two H.264 clips were decoded completely on a computer, all 72 and 96 pictures, with no fault seen in the lower quarter. The H.265 clip has all 120 pictures by its header. The first 67 were decoded, with no fault seen, and the other 53 have not been checked. 24p has only been tested in simulation.
- MJPEG movies in Full HD up to 29.97p, experimental. In a camera test, an earlier version never ended the recording. The new version is only tested in simulation, not yet tried on a camera.
- RAW movies as RAW 2.3K, RAW 3K and RAW 4K, experimental, and a script that turns them into DNG files. On a camera, one clip of 5 seconds at 23.98p was recorded at about 37 MB/s, and all 120 frames are in the file. By the numbers they match a RAW photo of the same scene. Converted frames were looked at as pictures on 23 December 2026: a natural picture, no faults seen at 200 percent. Nobody has tried them in an editing program. 24, 25 and 29.97p, RAW 3K and RAW 4K have only been tested in simulation.
- With Clarity on, PLAY shows the last photo while the camera is still storing it. This ran once on a camera. Nobody has judged the colors.
- Log profiles on top of the camera's F-LOG. Only tested in simulation, not yet tried on a camera.
- Photos: NATURAL and NATURAL REPRO looks in the new COLOUR PIPELINE menu, snap focus, bulb timer, pre-shot, recipes and adapted lens corrections. Not yet tried on a camera.
- PIXEL SHIFT WAIT: GYRO has new code. It waits until the reported sensor position is still, up to 1.5 seconds.
- Screen: scopes, zoom window, desqueeze, framing guides and screenshots on Fn1. Not yet tried on a camera.
- Screen: false color, exposure zones and Live View at 60 or 59.94 Hz. They ran on a camera without a fault; the picture was not judged.
- Card: a LUT or a log curve of your own, loaded from the card while the menu stays usable. Only tested in simulation, not yet tried on a camera.
- PEOPLE FINDER, off after every start: two small networks of our own look for faces and eyes while the camera finds none. The files are on the release page. Only tested in simulation, not yet tried on a camera.
- Focus: subject hold, eye retry and eye choice. They ran on a camera without a fault, but nobody has shown yet that focus gets better. An experimental bird model is a separate file on the release page. Not yet tried on a camera. So are the first models for animals and vehicles. Only tested in simulation, not yet tried on a camera. SECOND LOOK takes a closer look for ANIMAL and VEHICLE. Only tested in simulation, not yet tried on a camera.

### Removed

- Focus Stack is not in 0.2. In a test on a computer it refused a real series of photos.
- Full HD at 75p is not in 0.2. On 23 December 2026, on a camera with a test build, moving the cursor onto 75P in the list of frame rates for Full HD restarted Live View with our sensor settings for 75p. That restart never finished, and the menu no longer took any key. In simulation the restart always finishes, so no test had shown it. The row stays out until the right settings are found.
- **Coming from 0.1.0:** Full HD at 75p is gone from the menus. A setting made there reads as off. SOFT SLEEP and AUTO AI SUBJECT are gone too. If you had set REAR LCD REFRESH to 60 or 59.94 Hz, take the battery out for a moment before the first start of 0.2. SMOKED SLATE THEME is now called DARK MENU. IBIS STABILITY is now called SHAKE METER. TOUCH IN MENUS now starts as OFF and has new code. In tests of the 0.1.0 code, a quick second tap could reach Live View, a tap could act on the list behind the FORMAT question, a flick to the left counted as OK, and some taps hit the row beside.
- The old subject detection code and its training script. The new model file format replaces them.
- The eye ranking code that was never switched on.

## 0.1.0

19 December 2026. First public release: a builder that makes a card image for firmware 2.13 from the user's own firmware file, with extra menus, film looks, log curves, bitrates and speed-ups.
