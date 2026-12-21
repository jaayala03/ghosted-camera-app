# Third-party notices

Ghosted is MIT-licensed. The installers bundle the following third-party software and models,
each under its own license. Ghosted does not modify any of them.

| Component | Use | License |
|---|---|---|
| [Qt for Python (PySide6)](https://www.qt.io/qt-for-python) | User interface | LGPL-3.0 (dynamically linked; the Qt libraries ship as separate, replaceable files) |
| [OpenCV](https://opencv.org) | Camera capture and image processing | Apache-2.0 |
| [Pillow](https://python-pillow.org) | GIF clips | MIT-CMU |
| [MediaPipe](https://github.com/google-ai-edge/mediapipe) and its Selfie Segmenter, Gesture Recognizer and BlazeFace models | Person segmentation, gestures | Apache-2.0 |
| [Vosk](https://alphacephei.com/vosk/) and the small English / Spanish models | Offline speech recognition | Apache-2.0 |
| [NumPy](https://numpy.org) | Numerical arrays | BSD-3-Clause |
| [python-sounddevice](https://github.com/spatialaudio/python-sounddevice) / PortAudio | Microphone input | MIT |
| [pygrabber](https://github.com/andreaschiavinato/python_grabber) and comtypes (Windows) | Listing cameras | MIT |
| [keyboard](https://github.com/boppreh/keyboard) | Global shortcuts | MIT |
| [Unity Capture filter](https://github.com/schellingb/UnityCapture) (Windows) | Virtual camera driver, registered as "Ghosted Camera" | MIT, © Bernhard Schelling |
| [PyInstaller](https://pyinstaller.org) bootloader | Packaging | GPL-2.0 with a bootloader exception that allows distributing programs of any license |

The source code of LGPL components is available from their project pages.
To use a different Qt build, replace the Qt libraries in the installation folder.
