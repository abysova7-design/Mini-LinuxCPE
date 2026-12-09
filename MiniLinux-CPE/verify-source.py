#!/usr/bin/env python3
"""Check device isolation after applying the custom firmware patches.
210B-E variant: no TF (SDIO) slot, no fan, no I2C OLED; 16MB flash layout."""
import re
import subprocess
import sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
variant = sys.argv[2] if len(sys.argv) > 2 else 'standard'


def original(path):
    return subprocess.check_output(
        ['git', 'show', 'HEAD:' + path], cwd=source
    ).decode('utf-8')


def current(path):
    return (source / path).read_text(encoding='utf-8')


def require(condition, message):
    if not condition:
        raise SystemExit(message)


old_dts = 'target/linux/ramips/dts/mt7628an_hilink_hlk-7628n.dts'
require(current(old_dts) == original(old_dts),
        'The upstream HLK-7628N device tree was modified; use a fresh source tree.')
image_path = 'target/linux/ramips/image/mt76x8.mk'
profile = r'^define Device/hilink_hlk-7628n\n.*?^TARGET_DEVICES \+= hilink_hlk-7628n$'
before = re.search(profile, original(image_path), re.M | re.S)
after = re.search(profile, current(image_path), re.M | re.S)
require(before and after and before.group() == after.group(),
        'The upstream HLK-7628N image definition must remain unchanged.')
require('define Device/yang_minilinux-cpe\n' in current(image_path),
        'The standalone MiniLinux-CPE image definition is missing.')
board = current('target/linux/ramips/dts/mt7628an_yang_minilinux-cpe.dts')
require(variant in ('standard', 'full'), 'Unknown firmware variant.')
require('spi-max-frequency = <10000000>;' in board,
        'Use a fresh source tree: the original Linux SPI Flash configuration is required.')
require('compatible = "yang,minilinux-cpe", "mediatek,mt7628an-soc";' in board,
        'MiniLinux-CPE must use its own board identifier.')
require('hilink' not in board.lower(), 'MiniLinux-CPE must not inherit another board identifier.')

# --- 210B-E specific invariants ---
require('reg = <0x50000 0xfb0000>;' in board,
        'The 210B-E 16MB flash layout (firmware 0x50000 +0xfb0000) is required.')
require('mediatek,ephy-digital-mask' not in board,
        'The 210B-E has no TF slot: all EPHY ports must stay in analog Ethernet mode.')
sdhci = re.search(r'&sdhci \{(.*?)\};', board, re.S)
require(sdhci and 'status = "disabled"' in sdhci.group(1),
        'The 210B-E has no TF slot: the SDHCI controller must be disabled.')
require('mediatek,cd-poll;' in board,
        'Keep the SD card-detect property for upstream compatibility.')
require('pwm-fan' not in board and 'fan_pwm' not in board,
        'The 210B-E has no fan: donor PWM-fan nodes must be removed.')

network = current('target/linux/ramips/mt76x8/base-files/etc/board.d/02_network')
require(network.count('yang,minilinux-cpe') == 2,
        'MiniLinux-CPE network and MAC-address defaults are required.')
require('yang,minilinux-cpe)' in current(
    'target/linux/ramips/mt76x8/base-files/etc/board.d/01_leds'),
    'MiniLinux-CPE LED defaults are required.')
print('210B-E device isolation verified; upstream HLK-7628N definitions unchanged.')
