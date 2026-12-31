# 拍摄曲线

拍摄画面左滑打开曲线框。这不是原机菜单里的高光/阴影曲线，而是一条单独的 RGB 曲线。下滑仍打开 LUT 框。

曲线改的是原机 stage 5 色调：`0x0219B05C` 写出的 3×31 个 14-bit 点。胶片模拟、NATURAL、F-Log / OpenLog 和配方都先写完这些点，再套上这条曲线。3D LUT 仍在它后面。

## 怎么用

框的位置和 LUT 框相同：上沿 y 64，下沿 y 688。顶上四个页是 `RGB`、`R`、`G`、`B`。`RGB` 先作用，再作用单通道。格子是四分格，并画出原来的直线。当前点会加亮，右侧显示该点的 `IN` 和 `OUT`。底部是 `RESET`、`DEL`、`BACK`。

- 点格子空白处添加控制点，最多 16 个。点与点之间走平滑曲线，并且不越过相邻点。
- 按住一个点拖动。控制点画成较大的方框，手指点在方框附近也能抓住。两端只能上下移，中间的点可以左右移。
- 点 `DEL` 或长按中间的点，删掉当前点。两端删不掉。
- `RESET` 把当前页恢复成直线。
- `BACK` 或点框外关闭。

默认是直线，画面与原来相同。改点、删除、复位或关闭曲线框后，曲线会写到卡槽 1 根目录的 `GFXPRO.CFG`。只要不换这张卡，关机后再从这张卡加载固件，曲线会恢复。换卡、文件缺失或损坏时回到直线。

改点之后，取景会按原机 Live View 的同一条参数路径重写色调。这一步还没有在相机上核对。

## English

Swipe left on the shooting screen to open the curve box. This is not the stock highlight/shadow curve. Swipe down still opens the LUT box.

The curve rewrites the same 31-knot, 14-bit stage that stock builds at `0x0219B05C`, after the film, log and recipe. The 3D LUT still comes after that.

`RGB` runs first, then the separate `R`, `G` or `B` curve. The graph has a quarter grid, the original straight line, and `IN` / `OUT` of the selected point. Each point is a large square, and a press near that square still grabs it. Tap the graph to add a point, up to 16. Points are joined by a smooth monotone curve. Drag a point to move it. The ends move only up and down. `DEL` or a long press removes the selected inner point. `RESET` restores the straight line on the current page. After an edit or after the box is closed, the curve is written to `GFXPRO.CFG` on the card in slot 1. It comes back after power off if that card is still in slot 1. A missing, swapped or damaged file returns the straight line. Live View rebuild after an edit has not been checked on a camera.
