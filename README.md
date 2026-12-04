# QuantumBridge

Use the JBL Quantum 950 Wireless base-station dial to control master volume and Game/Chat balance on KDE Plasma. Turn the dial for master volume and KDE’s volume overlay. Hold and turn for Game/Chat balance and the QuantumBridge overlay.

QuantumBridge uses the headset’s two PipeWire outputs in the **Pro Audio** profile. Set **Pro** as your normal output and choose **Pro 1** in your voice app. Game/Chat balance is useful when the two apps play through separate outputs.

## Requirements

- One JBL Quantum 950 Wireless USB receiver (USB ID `0ecb:2127`).
- Linux with KDE Plasma, a graphical systemd user session, and PipeWire with PipeWire-Pulse and WirePlumber.
- Python 3.11+, PyQt6 with Qt’s Wayland platform plugin for Wayland sessions, and the `pactl`, `pw-cli` and `pw-dump` utilities.
- An active local session with read access to the receiver’s HID device.

The original build was tested on CachyOS with KDE Plasma Wayland. This community preview replaces machine-specific serial numbers with receiver discovery. The discovery and installer were tested locally, and additional hardware and distro reports are welcome.

## Install

1. Plug in the USB receiver and select **Pro Audio** for it in Plasma’s audio settings.
2. If your account cannot read the receiver’s HID device, install the included udev rule. It grants the active local user access to the matching receiver interface.

   ```sh
   sudo install -m 644 packaging/70-quantumbridge-jbl.rules /etc/udev/rules.d/70-quantumbridge-jbl.rules
   sudo udevadm control --reload-rules
   ```

   Unplug and replug the receiver after installing the rule.

3. Run the user installer from this directory, while signed in to Plasma.

   ```sh
   python3 install.py --install
   ```

Open **QuantumBridge** from the application menu to view status and logs or to change automatic startup.

## Optional output names and voice routing

With your receiver plugged in, generate configuration for its serial number.

```sh
python3 configure-routing.py
install -Dm644 work/routing/51-quantumbridge-jbl-names.conf ~/.config/wireplumber/wireplumber.conf.d/51-quantumbridge-jbl-names.conf
install -Dm644 work/routing/51-quantumbridge-chat-routing.conf ~/.config/pipewire/pipewire-pulse.conf.d/51-quantumbridge-chat-routing.conf
```

Sign out and back in to load the settings. In Plasma’s audio settings, choose **JBL Quantum 950 Game** as the default output. The optional routing rule prefers **Chat** for desktop Discord and communications-tagged playback. An explicit output selection takes precedence. Choose the JBL microphone separately in Plasma or in your voice app if needed.

To undo this setup, remove the two files you installed and sign out and back in.

## Troubleshooting

If the app says it is waiting for the headset, confirm that both Pro Audio outputs appear and that you have exactly one matching receiver. Open **View log** in the QuantumBridge panel for details. For an issue report, include your distro, Plasma and PipeWire versions, expected behaviour and a short log excerpt. Remove personal paths and device serials before posting.

## Remove

Run `python3 install.py --uninstall` from this directory. The installer preserves backups and saved preferences. If you installed the optional udev rule above, remove that rule and reload udev. Replug the receiver for the change to take effect.

Run `python3 check.py` for offline regression checks.

## Credits

The receiver host-presence poll was documented by Holger Milz in [MyJBxHeadsetControl](https://github.com/666mille/MyJBxHeadsetControl/blob/312b57b7bf13c15725b21e3e344553499f97cea8/src/jbl-path.ts). QuantumBridge is an independent community project.

## License and releases

QuantumBridge is available under the [MIT License](LICENSE). Official builds
will be listed on this repository’s Releases page. Forks and third-party builds
are maintained by their respective publishers.

## Development credits

SylvarixLabs led the project and tested it on the JBL Quantum 950 hardware. OpenAI Codex (AI) helped write, debug, and package the software.

AI coding assistant: [OpenAI Codex on GitHub](https://github.com/codex).
