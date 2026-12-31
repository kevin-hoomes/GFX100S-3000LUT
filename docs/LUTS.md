# 卡上的 LUT：LT1 到 LT64

这个版本从 SD 卡读取 LUT。卡上可以放 `LT1` 到 `LT64` 共 64 个文件夹，每个文件夹最多列出 64 个 `.CUB` 文件，合计最多 4096 个。3000 个 LUT 放得下。

仓库不再附带 `ffinit.bin`、`ffboot.bin` 或 `SD` 文件夹。请用自己的官方固件构建这两个 BIN，再和 `LT1` 等文件夹一起放到卡槽 1 的根目录。两个 BIN 必须来自同一次构建。

相机不会把这几千个 LUT 写进机身。一次只把当前选中的那一个读进内存。换文件夹或换文件时，再读新的那一个。

菜单选项本身仍不写机身 BKUP。上次的 `CUSTOM 3D LUT`、`LUT FOLDER`、`LUT FILE`、`LUT OPACITY`、`T-Fn3` 和拍摄曲线写在卡槽 1 根目录的 `GFXPRO.CFG`。只要不换这张卡，关机后再从这张卡加载固件，这些设置会恢复。换卡、文件缺失或损坏时，开机仍回到 `LT1`、不透明度 100%，并读取该文件夹里按名字排序后的第一个文件。保存的 `.CUB` 若已不在，也按这个开机办法读取第一个文件。这张表要等到取景画面被菜单或视频层关闭打断之后才挂上。官方胶片模拟列表打开时不挂这张表，避免影响原机滤镜切换。

## 卡怎么放

1. 用卡槽 1。卡的根目录放同一次构建出来的 `ffinit.bin` 和 `ffboot.bin`。
2. 在同一张卡的根目录建文件夹，名字必须是 `LT1`、`LT2`、…、`LT64`。不要写成 `LUTS`、`LT01` 或 `lt1`。
3. 只把扩展名为 `.CUB` 的文件放进对应文件夹。不要再套一层子文件夹。原来的文件如果是 `.CUBE`，把最后的 `E` 删掉，改成 `.CUB`。
4. 旧的 `LUTS` 文件夹不会被这个菜单读取。需要用的文件请拷到 `LT1` 或其他 `LTn`。

例子：

```text
卡槽 1 根目录
  ffinit.bin
  ffboot.bin
  LT1\
    K5219P4.CUB
    PORTRA.CUB
  LT2\
    CINE1.CUB
  LT64\
    LASTLOOK.CUB
```

每个文件夹里可以少于 64 个文件。空文件夹在菜单里选得到，但 LUT FILE 会显示没有文件。

## 相机上怎么用

1. 插入卡槽 1，开机，进入拍摄画面。
2. `CUSTOM 3D LUT` 默认是 `STILLS + DISPLAY`。开机后若卡槽 1 有可读的 `GFXPRO.CFG`，先恢复其中的 LUT 设置和曲线，再按保存的文件夹和文件名读取。没有这份文件时，相机会列出 `LT1`，并读取其中按名字排序后的第一个 `.CUB`。读取完成后，这张表要等到菜单打开、或取景视频层关闭之后才挂上，再由下一次取景启动使用。拍摄画面正在显示时不会中途挂表。官方胶片模拟、ACROS、MONO 列表打开时也不挂这张表，原机滤镜切换仍按原来的方式马上生效。这一步还没有在相机上核对。
3. 打开影像质量菜单里的 `LUT FOLDER`，选择 `LT1` 到 `LT64`。换文件夹后，相机会重新列出该文件夹，并在 LUT 打开时加载该文件夹的第一个文件。
4. 打开 `LUT FILE`，按文件名选择该文件夹里的某一个 LUT。菜单显示文件名，不显示 `U1` 这种编号。
5. 打开影像质量菜单里的 `LUT OPACITY`，选择 100% 到 0%，每次 10%。默认是 100%，也就是完整的 LUT。0% 是没有这张 LUT 的画面。拍摄画面下滑打开 LUT 框后，底部 `BACK` 上方有一条 `OPACITY` 滑条，可从 0% 拖到 100%，每次 1%。拖动时取景按新的混合结果更新，松手后写入 `GFXPRO.CFG`。
6. 若 `CUSTOM 3D LUT` 为 `OFF`，换文件夹只会换列表，不会加载 LUT。再打开 `DISPLAY ONLY` 或 `STILLS + DISPLAY` 后才会加载当前选中的文件。
7. 拍摄画面下滑会弹出 LUT 选择框，不再执行原来的 T-Fn4，例如快捷 ISO。框的位置和原机菜单列表一致：上沿在 y 64，下沿在 y 688。顶栏、`OPACITY` 滑条和底部 `BACK` 各 78 像素，文件行 65 像素。文件名分成两列，一屏显示 12 个名字。文件列表上下滑一次翻一页。文件夹列表仍是原来的一列，上下滑仍一次一行。左右箭头切换 `LT1` 到 `LT64`，点中间的文件夹名可以打开文件夹列表。列表里点某一个 `.CUB` 就会读取该文件，并把 `CUSTOM 3D LUT` 打开。点中的文件会马上标成蓝色。文件读完后挂上新表，并把这张表装进取景正在使用的画面；正在存照片时会等到存完。框内文件列表下方是 `OPACITY` 滑条。点框外或底部 `BACK` 关闭。相机上已经能看到文件夹名和文件名。上一版在加载后取景马上变黑，要拍一张照片后，照片和之后的取景才出现新滤镜。改成直接装表后，还没有在相机上再试。左滑打开曲线框，不再执行原来的 T-Fn2。上滑仍执行原来的 T-Fn1。右滑仍由按钮/拨盘里的 `T-Fn3` 决定：`FILE` 为 `OFF` 时执行原来的 T-Fn，选了 `.CUB` 则直接加载该文件。`T-Fn1` 和 `T-Fn4` 的文件夹、文件菜单已去掉。曲线见 [曲线](CURVE.md)。这些滑动项还没有在相机上试过。

读取时菜单显示 `LOADING`，旧效果会保持到新文件读完。失败时会显示 `NO FILE`、`BAD FILE`、`BAD SIZE`、`BUSY` 等原因。

## CUB 命名规范

- 扩展名只能用 `.CUB`。大小写都可以，例如 `.CUB`、`.cub`。
- 原来的文件如果是 `.CUBE` 或 `.cube`，把最后的 `E` 删掉，改成 `.CUB`。例如 `WARM.CUBE` 要改成 `WARM.CUB`。
- `.CUBE` 不会出现在 LUT FILE 列表里，相机也不会加载它。
- 文件名只用 ASCII：英文字母、数字、常见英文符号。不要用中文、日文或其他非 ASCII 字符。
- 不要用 `\ / :`，也不要用 `..`。
- 不要以 `._` 开头。macOS 自动生成的 `._名字.CUB` 会被跳过。
- 文件名含扩展名最长 47 个字符。菜单按这个名字显示。
- 为了在相机上稳定识别，建议用 8.3 短名：主名最多 8 个字符，扩展名 `.CUB`。例如 `K5219P4.CUB`、`PORTRA.CUB`。
- 同一文件夹里，名字只差大小写的两个文件会当成同一个，只保留先读到的那个。
- 列表按文件名排序，不按你拷贝的先后顺序。想让某个 LUT 成为该文件夹的默认第一个，就让它的名字排在最前。

可用例子：

- `K5219P4.CUB`
- `WARM.CUB`
- `LOOK_A.CUB`

不可用例子：

- `WARM.CUBE`：扩展名多了一个 `E`，要改成 `WARM.CUB`
- `柯达5219.CUB`：含中文
- `LT1\sub\LOOK.CUB`：不在 `LTn` 这一层
- `LOOK.CUB.BAK`：扩展名不对
- `._LOOK.CUB`：系统附属文件

## 文件内容限制

- 文件内容仍是 3D LUT 文本，并且写有 `LUT_3D_SIZE`。扩展名必须是 `.CUB`。
- `LUT_3D_SIZE` 必须在 16 到 65 之间。常见的 16、17、33、65 都可以。小于 16 或大于 65 会显示 `BAD SIZE`。
- 不支持 1D LUT，也就是带 `LUT_1D_SIZE` 的文件。
- 输入范围必须是 0 到 1。若文件写了 `DOMAIN_MIN` / `DOMAIN_MAX` 或 `LUT_3D_INPUT_RANGE`，也必须是这个范围。
- 单个文件最大 8 MiB。
- 相机硬件实际使用的是 16×16×16、12-bit 的表。读入后会把你的 LUT 重采样到这张表上。
- 每个文件夹最多列出 64 个合格文件。多出来的文件不会出现在 `LUT FILE` 里。
- 相机会先看卡槽对应的盘。`LT1` 到 `LT64` 都从当前选中的那个文件夹读。

## 数量怎么算

| 项目 | 上限 |
|---|---|
| 文件夹 | `LT1` 到 `LT64`，共 64 个 |
| 每个文件夹的 LUT | 64 个 |
| 卡上可选用的 LUT | 64 × 64 = 4096 个 |
| 同时载入相机内存的 LUT | 1 个 |

把大约 47 个文件夹各放满 64 个，就可以超过 3000 个。不必每个文件夹都放满。

## English

This version reads LUTs from the SD card. The card can hold folders `LT1` to `LT64`, and each folder can list up to 64 `.CUB` files, for 4096 LUTs in all.

This repository no longer ships `ffinit.bin`, `ffboot.bin` or an `SD` folder. Build those two BIN files from your own official firmware, and put them with the `LT1` folders in the root of the card in slot 1. Both BIN files must come from the same build.

The camera does not store those thousands of LUTs in the body. It loads only the currently selected LUT. Changing the folder or the file reads the new one.

The menu choices themselves are not written to the camera BKUP. The last `CUSTOM 3D LUT`, `LUT FOLDER`, `LUT FILE`, `LUT OPACITY`, `T-Fn3` and shooting curve are written to `GFXPRO.CFG` in the root of the card in slot 1. If that card is not changed, those settings come back after power off. A missing, swapped or damaged file starts again on `LT1`, opacity 100%, and the first `.CUB` in that folder, sorted by name. If the saved `.CUB` is gone, the camera also reads the first file. The table is attached only after Live View is interrupted by the menu or the video plane is off. It is not attached while the official film list is open, so stock filter switching still applies at once.

### Card layout

1. Use slot 1. Put `ffinit.bin` and `ffboot.bin` from the same build in the root of the card.
2. Create folders named `LT1`, `LT2`, …, `LT64` in that same root. Do not use `LUTS`, `LT01` or `lt1`.
3. Put only `.CUB` files in those folders. Do not add another folder level. If a file is `.CUBE`, delete the last `E` so the name ends in `.CUB`.
4. An old `LUTS` folder is not read. Copy the files you need into `LT1` or another `LTn`.

A folder may hold fewer than 64 files. An empty folder can still be chosen, but LUT FILE then shows that there is no file.

### On the camera

1. Insert the card in slot 1, switch on, and go to the shooting screen.
2. `CUSTOM 3D LUT` starts as `STILLS + DISPLAY`. If slot 1 has a readable `GFXPRO.CFG`, the camera restores the saved LUT settings and curve, then reads the saved folder and file. Without that file, it lists `LT1` and reads the first `.CUB` there, sorted by name. After the read, the table is attached only after the menu is open or the live-view video plane is off. It is not attached in the middle of a showing Live View. It is also not attached while the official film, ACROS or MONO list is open, so stock filter switching still applies at once. This step has not been checked on a camera.
3. Open `LUT FOLDER` in Image Quality and choose `LT1` to `LT64`. After a folder change, the camera lists that folder and, while the LUT is on, loads its first file.
4. Open `LUT FILE` and choose one LUT in that folder by file name. The menu shows the file name, not a number such as `U1`.
5. Open `LUT OPACITY` in Image Quality and choose 100% to 0% in steps of 10. The default is 100%, the full LUT. 0% is the picture without that LUT. After a swipe down opens the LUT box, an `OPACITY` slider sits above `BACK` and can be dragged from 0% to 100% in steps of 1%. Live View follows the new mix while you drag, and the value is written to `GFXPRO.CFG` when the finger lifts.
6. If `CUSTOM 3D LUT` is `OFF`, changing the folder only changes the list. The selected file is loaded after `DISPLAY ONLY` or `STILLS + DISPLAY` is chosen again.
7. A swipe down on the shooting screen opens the LUT box and no longer runs the stock T-Fn4 action, such as a saved ISO shortcut. The box matches the stock menu list: top at y 64, bottom at y 688. The header, the `OPACITY` slider and `BACK` are each 78 pixels, and the file rows are 65 pixels. File names are in two columns, twelve names a page. A flick in the file list moves one page. The folder list stays one column, and a flick still moves one row. The left and right arrows change `LT1` to `LT64`. Tap the folder name in the middle to open the folder list. Tap a `.CUB` to read that file and turn `CUSTOM 3D LUT` on. The chosen file turns blue at once. After the read, the new table is attached to the picture Live View is already showing; if a photo is being saved, the attach waits. Tap outside the box or `BACK` to close it. A swipe left opens the curve box and no longer runs the stock T-Fn2 action. Swipe up still runs the stock T-Fn1 action. Swipe right still follows `T-Fn3` in Button/Dial: while `FILE` is `OFF` the stock T-Fn runs, and a chosen `.CUB` is loaded at once. The T-Fn1 and T-Fn4 folder and file rows are gone. See [the curve notes](CURVE.md). These swipes have not all been tried on a camera.

While a file is read, the menu shows `LOADING`, and the old look stays until the new file is complete. A failure shows a reason such as `NO FILE`, `BAD FILE`, `BAD SIZE` or `BUSY`.

### CUB names

- The extension must be `.CUB`. Case does not matter.
- If the file is `.CUBE` or `.cube`, delete the last `E`.
- `.CUBE` does not appear in LUT FILE, and the camera does not load it.
- Use ASCII only: letters, digits and common English punctuation. Do not use Chinese, Japanese or other non-ASCII characters.
- Do not use `\ / :` or `..`.
- Do not start the name with `._`. macOS `._name.CUB` files are skipped.
- The name, including the extension, can be at most 47 characters.
- For reliable recognition, prefer an 8.3 name: at most 8 characters plus `.CUB`.
- Two names in one folder that differ only by case are treated as one file. The first one read is kept.
- The list is sorted by file name, not by copy order. To make a LUT the default first file, give it a name that sorts first.

### File limits

- The file is still 3D LUT text with `LUT_3D_SIZE`. The extension must be `.CUB`.
- `LUT_3D_SIZE` must be from 16 to 65. 16, 17, 33 and 65 are common. Outside that range the camera shows `BAD SIZE`.
- 1D LUTs, files with `LUT_1D_SIZE`, are not supported.
- The input range must be 0 to 1. If the file has `DOMAIN_MIN` / `DOMAIN_MAX` or `LUT_3D_INPUT_RANGE`, that range must also be 0 to 1.
- One file can be at most 8 MiB.
- The camera hardware uses a 16×16×16, 12-bit table. After reading, the LUT is resampled onto that table.
- Each folder lists at most 64 valid files. Extra files do not appear in `LUT FILE`.
- The camera reads `LT1` to `LT64` from the currently selected folder.

### Counts

| Item | Limit |
|---|---|
| Folders | `LT1` to `LT64`, 64 folders |
| LUTs in each folder | 64 |
| LUTs that can be chosen on one card | 64 × 64 = 4096 |
| LUTs loaded into camera memory at once | 1 |

About 47 full folders of 64 files each are enough to pass 3000. Not every folder needs to be full.
