<p align="center">
  <img src="assets/logo.png" width="112" alt="Ghosted logo">
</p>

<h1 align="center">Ghosted</h1>

<p align="center"><b>Vanish from your video calls.</b><br>
Say a phrase and you disappear with an effect, while your room stays behind, as if you had just left.</p>

<p align="center">
  <a href="https://github.com/jaayala03/ghosted-camera-app/releases/latest"><b>Download</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#support">Support</a>
</p>

<p align="center">
  <img src="docs/demo.gif" width="720" alt="Ghosted demo: a character says “See you!” and dissolves into Matrix code, is abducted by a UFO, and freezes and shatters">
</p>

---

Ghosted is a free desktop app that sits between your webcam and your video call (Google Meet, Zoom, Teams, Discord…).
It works as a virtual camera: everything others see goes through Ghosted. Everything runs **on your computer**: no account, no cloud, and voice recognition works offline.

## Features

- **26 vanish effects**, each with a matching background:
  - *Classics:* Matrix code rain, portal, golden dust, teleport, ninja smoke, glitch, milk carton, paper bag.
  - *Video games:* Game Over, falling blocks, eliminated, block break.
  - *Movies:* UFO abduction, flash, camouflage, fire trail, burning photo, frozen, cartoon escape.
  - *Pranks:*
    - "Internet dropped": looks like a real connection problem.
    - "Worst face": the image freezes on your most awkward face of the last seconds.
    - "Security loop": the last seconds of you replay in a seamless loop, so you can leave while the call still sees you.
    - "Fake camera off": a low-battery notice, a flicker, and the camera turns off.
    - VHS rewind, clones, and tiny as an ant.
  - Or *Random*: a different effect every time.
- **Voice activation, offline.** Say "see you" to vanish and "I'm back" to return. You choose the phrases, in English or Spanish.
- **Gestures.** When you can't talk, raise your open palm or cover your face with your hands to vanish or come back. Also offline, and off by default.
- **Favorites.** Give any effect its own phrase or shortcut: "the aliens are here" for the UFO, <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>1</kbd> for the portal…
- **Timers.** Vanish in 5 to 60 seconds, and come back by yourself after a while.
- **Effect sounds.** Every effect has its own sound (off by default). Only you hear them, unless you [send them to the call](#sounds-in-the-call).
- **Backgrounds.** Your real room (the empty room shows when you vanish), blur, 20 built-in scenes, your own image, or *Automatic*, which matches the scene to the effect.
- **Better image.** Auto lighting, fill light when backlit, sharpening, and auto framing that follows you like a camera operator.
- **Shortcuts.** <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>V</kbd> to vanish and <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>R</kbd> to come back, from any app, or <kbd>F9</kbd>/<kbd>F10</kbd> inside Ghosted.
- **Clips.** Press *Record clip* to save your vanish as an MP4 or a GIF, ready to share. Only your video is recorded, without sound.
- **Runs in the background.** Close the window and control Ghosted from its icon next to the clock: vanish, come back, change the effect, record or turn the camera off.
  It can also start with the system, hidden and with the camera and microphone off. On Windows the camera then turns on by itself when a call opens Ghosted Camera, and off when the call ends.
- **English and Spanish.** The app uses your system language and lets you switch.
- **Automatic updates.** Ghosted tells you when a new version is out and installs it with one click, without uninstalling (Windows installer and Linux AppImage). You can turn the check off in *About*.

## Getting started

### Windows 10/11

1. Download `Ghosted-…-Windows-Setup.exe` from the [latest release](https://github.com/jaayala03/ghosted-camera-app/releases/latest) and run it.
   The installer is not code-signed yet, so SmartScreen may warn you: click **More info → Run anyway**.
2. The installer adds a virtual camera called **Ghosted Camera**. You don't need OBS.
3. Open Ghosted: a short guide helps you choose your camera, capture your empty room and try your phrase. Then in your call pick **Ghosted Camera** as the camera (in Google Meet: *Settings → Video*).

### Linux (x86_64)

1. Install the virtual camera module once:
   ```bash
   sudo apt install v4l2loopback-dkms libportaudio2        # Debian/Ubuntu
   sudo modprobe v4l2loopback devices=1 exclusive_caps=1 card_label="Ghosted Camera"
   ```
   To load it on every boot, add `v4l2loopback` to `/etc/modules-load.d/ghosted.conf` and
   `options v4l2loopback devices=1 exclusive_caps=1 card_label="Ghosted Camera"` to `/etc/modprobe.d/ghosted.conf`.
2. Download `Ghosted-…-Linux-x86_64.AppImage`, make it executable (`chmod +x`) and run it.
3. In your call pick **Ghosted Camera**.

Global shortcuts need root on Linux. Inside the app, use <kbd>F9</kbd>/<kbd>F10</kbd>, the buttons or your voice.

### macOS

Coming in a later release.

## Tips for the best result

- **Capture the empty room** (*Background → Capture background*) and step out of the shot for 5 seconds. With it, when you vanish people see your real room without you.
- Keep the camera still. If you move it or the light changes a lot, capture the room again.
- Pick a phrase you don't say by accident in meetings.
- If the app says the recognizer doesn't know a word, that phrase can't work: pick other words.

## Sounds in the call

By default the effect sounds play on your speakers only. For the call to hear them, Ghosted mixes them with your microphone and needs a
virtual audio cable, which is a separate driver (Ghosted doesn't include one):

1. Install one, for example [VB-CABLE](https://vb-audio.com/Cable/) on Windows, and restart Ghosted.
2. In Ghosted: *Effect → Sounds in the call*, choose the cable (*CABLE Input*).
3. In your call, choose the other end (*CABLE Output*) as the microphone.

Your voice then goes through Ghosted: if you close it or turn the camera off, the call stops hearing you.

## Build from source

Requirements: Python 3.10.

```bash
git clone https://github.com/jaayala03/ghosted-camera-app.git
cd ghosted-camera-app
./setup.sh          # Linux/macOS  (Windows: powershell -ExecutionPolicy Bypass -File setup.ps1)
.venv/bin/python main.py
```

`setup` creates the virtual environment and downloads the models (MediaPipe selfie segmenter, gesture recognizer and face detector, Vosk English and Spanish).
On Windows, while developing, the app uses the OBS Virtual Camera if it is installed, or **Ghosted Camera** if you registered it with the installer.

Installers are built by GitHub Actions ([`.github/workflows/release.yml`](.github/workflows/release.yml)) when a `v*` tag is pushed.
To build locally: `pip install pyinstaller` then `pyinstaller packaging/ghosted.spec`.
On Windows, run `packaging/windows/fetch_driver.ps1` and compile `packaging/windows/ghosted.iss` with Inno Setup.
On Linux, run `packaging/linux/build_appimage.sh`.

### Project layout

```
app/
  gui.py            main window (PySide6)
  engine.py         video pipeline: capture → segmentation → framing → effects → output
  effects/          vanish effects (one class each)
  scenes.py         procedurally generated themed backgrounds
  vcam/             virtual camera output (Windows: Ghosted Camera / OBS, Linux: v4l2loopback)
  clips.py          clip recorder (MP4 / GIF)
  tray.py           icon in the notification area
  guide.py          first-run setup guide
  gestures.py       palm and covered-face detection (MediaPipe)
  sounds.py         synthesized effect sounds, microphone + sounds to a virtual cable
  system.py         start with the system, single instance
  speech.py         offline phrase detection (Vosk)
  i18n.py           English / Spanish
packaging/          PyInstaller spec, Windows installer, Linux AppImage
```

## Privacy

Video and audio are processed locally and never leave your computer. Clips are only recorded when you press the button, and stay in your *Videos/Ghosted* folder. Settings are stored in
`%APPDATA%\Ghosted` (Windows) or `~/.config/ghosted` (Linux).

## Support

Ghosted was created by **[jaayala03dev](https://github.com/jaayala03)** · [jonathanayala.com.co](https://jonathanayala.com.co)

- Found a bug or have an idea for a new effect? [Open an issue](https://github.com/jaayala03/ghosted-camera-app/issues).
- If you like it, a ⭐ on the repository helps a lot.

## License

[MIT](LICENSE) © jaayala03dev. Third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The effects are original works inspired by genres (arcade games, sci-fi movies, cartoons). They do not use characters, logos or assets from any existing game or movie.
