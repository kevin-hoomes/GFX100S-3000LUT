# SD 卡文件 / SD card files

这个文件夹是 Exp10 的卡上内容。把里面的文件按原样复制到 SD 卡根目录即可。

This folder is the card contents for Exp10. Copy these files to the root of the SD card as they are.

```text
SD card root / 卡的根目录
  ffinit.bin
  ffboot.bin
  LT1\
  LT2\
  LT3\
```

## 中文

当前版本是 Exp10，对应 GFX100S 官方固件 2.13。`ffinit.bin` 和 `ffboot.bin` 必须来自同一次构建，并且要一起放在卡槽 1 的根目录。不要只复制其中一个。

4K 4:3（3840×2880）只支持 Long GOP 编码。录制前请在视频菜单把压缩方式设为 Long GOP，不要使用 ALL-I。

`LT1`、`LT2`、`LT3` 是测试卡上现有的 LUT 文件夹。相机只读取 `.CUB` 文件。开机后 `CUSTOM 3D LUT` 默认为 STILLS + DISPLAY，并加载 `LT1` 里按名字排序后的第一个文件。

校验：

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `ffinit.bin` | 41568 | `5dc16c63cb4b5b27ee1b96650ba8e77925351040d3731617978ec36535808d38` |
| `ffboot.bin` | 1047924 | `cf4d1f4b774108de8ec7905058a1977e306bb56fcd391b4646bdedc323796aba` |

### 免责说明

这两个 BIN 是非官方实验文件，不是富士胶片发布或认可的固件。本项目与富士胶片没有关联，也没有得到其支持。

文件按现状提供，不附带任何保证。使用后相机可能死机、无法开机、损坏照片或视频，也可能损坏卡上已有的文件。由此产生的损失由使用者自行承担。请先用空卡测试，不要用于无法重拍的内容。

这两个文件含有官方固件 2.13 的部分内容。GPL-2.0 许可证覆盖本项目自己的代码，不能覆盖这些官方固件部分。需要自行构建时，请使用你自己的官方 `FWUP0026.DAT`。

恢复原厂状态：关机，从卡槽 1 同时删除 `ffinit.bin` 和 `ffboot.bin`，取出电池十秒后再开机。

### 非商用说明

`SD` 文件夹里的 `ffinit.bin` 和 `ffboot.bin` 只供个人、非商业的测试使用。不得出售，不得捆绑进收费产品、收费服务或商业发行，也不得作为商品提供下载。

源码仍按 GPL-2.0-only 提供。若要行使该许可证下的权利，请从源码和你自己的官方固件重新构建。

`LT1` 到 `LT3` 里的 LUT 一并按现状提供，仅供配合本补丁做个人测试。请只使用你有权使用的文件。

## English

The current version is Exp10, for GFX100S official firmware 2.13. `ffinit.bin` and `ffboot.bin` must come from the same build and must both be placed in the root of the card in slot 1. Do not copy only one of them.

4K 4:3 (3840×2880) supports only Long GOP encoding. Set compression to Long GOP in the movie menu before recording, and do not use ALL-I.

`LT1`, `LT2` and `LT3` are the LUT folders from the test card. The camera reads only `.CUB` files. After startup, CUSTOM 3D LUT defaults to STILLS + DISPLAY and loads the first file in `LT1`, sorted by name.

Checksums:

| File | Size | SHA-256 |
|---|---|---|
| `ffinit.bin` | 41568 | `5dc16c63cb4b5b27ee1b96650ba8e77925351040d3731617978ec36535808d38` |
| `ffboot.bin` | 1047924 | `cf4d1f4b774108de8ec7905058a1977e306bb56fcd391b4646bdedc323796aba` |

### Disclaimer

These two BIN files are unofficial experimental files. They are not firmware released or approved by Fujifilm. This project is not affiliated with Fujifilm and is not supported by Fujifilm.

The files are provided as they are, with no warranty. The camera may freeze, fail to start, or damage photos, movies, or other files already on the card. You use them at your own risk. Test on an empty card first, and do not use them for work you cannot repeat.

The two files contain parts of official firmware 2.13. The GPL-2.0 licence covers this project's own code. It does not cover those official firmware parts. To build the files yourself, use your own official `FWUP0026.DAT`.

To return to the original firmware, switch the camera off, delete both `ffinit.bin` and `ffboot.bin` from the card in slot 1, remove the battery for ten seconds, and switch on again.

### Non-commercial use

`ffinit.bin` and `ffboot.bin` in this `SD` folder are for personal, non-commercial testing only. Do not sell them, bundle them into a paid product, paid service, or commercial release, or offer them as a product.

The source code remains GPL-2.0-only. To use the rights granted by that licence, rebuild from the source and your own official firmware.

The LUTs in `LT1` to `LT3` are also provided as they are, for personal testing with this patch. Use only files you have the right to use.
