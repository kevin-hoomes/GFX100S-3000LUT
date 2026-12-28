"""Opt-in LiveCrop T7.1 port for FWUP0026. SPDX-License-Identifier: GPL-2.0-only"""

import struct

from features import HookSpec


# Destination and callers verified against FWUP0026. The offsets relative to
# the upstream firmware differ even between the first and last AF callers.
CALLS = {
    "pro_crop_view": (0x02377C1C, (0x023797D0,)),
    "pro_crop_flip": (0x02518E18, (0x0252A44C,)),
    "pro_crop_row": (0x0129D568, (
        0x02460F84, 0x02460FD0, 0x02462634, 0x024626CC, 0x02462840,
        0x02462958, 0x0246504C, 0x024650FC, 0x024653B8, 0x02465414)),
    "pro_crop_rect": (0x0239A608, (
        0x0236EFAC, 0x02370040, 0x0237079C, 0x0238B518, 0x023CB0D4,
        0x023E510C, 0x0242C96C, 0x0243BFC8, 0x0243CAA8, 0x0243CB28,
        0x0243CD98, 0x0243CDEC, 0x02493158)),
    "pro_crop_fov": (0x02386EDC, (0x02362918, 0x02368094)),
    "pro_crop_size": (0x012E13A0, (0x022E9348,)),
    "pro_crop_buf": (0x012DCA44, (0x022EFD70, 0x02301184)),
    "pro_crop_raw_buf": (0x012DC9DC, (0x022F2B58,)),
}
TARGETS = (*CALLS, "pro_crop_multi", "pro_crop_rsz", "pro_crop_profile")
SIZES = ((8960, 6720), (7296, 5472), (5824, 4368), (3872, 2904), (2912, 2184), (1440, 1080))


def hooks(ram, tramp, branch):
    # The JPEG entry hook replays two instructions and relies on the callers'
    # frame layouts, stock ratio calculation and specific record banks.
    for addr, word in (
        (0x042F49F8, 0xE28DB010), (0x042F4E1C, 0xEBFFFEF4), (0x042F5080, 0xEBFFFE5B),
        (0x042F4E50, 0xE30F1D7C), (0x042F4E70, 0xE30F02FC), (0x042F4F34, 0xE3005AC0),
        (0x042F4EAC, 0xE30F3154), (0x042F4F8C, 0xE306348C),
        (0x0229FAA8, 0xE3530004), (0x0229F8F0, 0xE5D538DA), (0x022E934C, 0xE5C40D46),
        (0x0175A530, 11648), (0x0175A830, 8736),
    ):
        if struct.unpack_from("<I", ram, addr)[0] != word:
            raise ValueError(f"LiveCrop stock layout mismatch at {addr:#010x}")
    for index, pair in ((147, b"\x84\x85"), (188, b"\x86\x86")):
        addr = 0x027687AC + 2 * index
        if ram[addr:addr + 2] != pair:
            raise ValueError(f"LiveCrop sensor row mismatch at {index}")
    for target, (stock, sites) in CALLS.items():
        for site in sites:
            yield HookSpec(f"{target}_{site:x}", "stills", "branch", site,
                           branch(site, stock, link=True), target, True)
    yield HookSpec("crop_multi", "stills", "branch", 0x022CE7F8, 0xE5D43D46, "pro_crop_multi", True)
    yield HookSpec("crop_profile", "stills", "branch", 0x042F49F4, 0xE92D4870, "pro_crop_profile")
    site = 0x0229FAAC
    bne = (branch(site, tramp["pro_crop_rsz"]) & 0x0FFFFFFF) | 0x10000000
    yield HookSpec("crop_rsz", "stills", "word", site, 0x1AFFFF8F, word_val=bne)
    for row, (width, height) in enumerate(SIZES, 14):
        for base, value in ((0x0175A530, width), (0x0175A830, height)):
            addr = base + 32 * row
            yield HookSpec(f"crop_size_{addr:x}", "stills", "word", addr, 0, word_val=value)
