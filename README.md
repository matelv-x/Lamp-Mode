# Lamp Mode

[![Downloads](https://img.shields.io/github/downloads/matelv-x/Lamp-Mode/total?label=downloads)](https://github.com/matelv-x/Lamp-Mode/releases)

Clean-install LED strip lamp mode add-on.

## Install

Clone or unzip this add-on into `/home/pi`, then run:

```bash
cd /home/pi
rm -rf Lamp-Mode
git clone https://github.com/matelv-x/Lamp-Mode.git
cd Lamp-Mode
chmod +x install.sh restore.sh
sudo ./install.sh --target /home/pi/sg1_v4
sudo systemctl restart stargate.service
```

## Restore / uninstall

```bash
cd /home/pi/Lamp-Mode
sudo ./restore.sh --target /home/pi/sg1_v4
sudo systemctl restart stargate.service
```

The uninstaller removes the Lamp Mode controls from the active debug page and,
when Stellar Archive is present, from its `managed` and `originals` page
snapshots. This prevents a later Archive update or restore from bringing the
removed controls back.

## What it changes

- Adds LED lamp animation controls.
- Applies a surgical overlay, preserving Alarm Clock and other installed add-ons.
- Updates static color and brightness live without an Apply button.
- Applies brightness live to Static Color, Wormhole Effect, Black Hole and Kawoosh Loop.

## Physical DHD shortcut

With an idle gate and an empty address buffer, press the DHD center button
three times, allowing up to 2.5 seconds between presses. Lamp Mode uses the
current color, brightness and animation settings. Press the center button
once to switch the lamp off. The lamp also switches off when incoming or
outgoing dialing begins. During dialing and an active connection, the center
button keeps its normal behavior.

## Attribution and originality

Original base project: StargateProject SG1 software from the BuildAStargate/Jordan/Kristian/Jonnerd project lineage.

Additional source/idea credit: Feature idea by matelv-x/Codex over StargateProject LED/wormhole animation code.

How much is copied or changed: Clean-install overlay; use carefully on heavily patched live gates.
