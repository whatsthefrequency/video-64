# BX3D Video

Film on a stock PAL Commodore 64: 25 new pictures a second in hires, with sampled sound, from a 1 MB EasyFlash cartridge.
No memory expansion. One command turns your own film into a cartridge.

![A Commodore 64 keyboard gliding by](docs/keyboard.gif)

![Hands typing in front of a monitor, then the camera pulls back](docs/desk.gif)

<sub>Recorded from the cartridge in VICE, 25 pictures a second.</sub>

**Watch it:** `./play.sh` plays `dist/commodore-64-ad.crt` in VICE: Commodore's own half-minute "Are you keeping up?" from 1983, now on the machine it sold.
On real hardware it needs an EasyFlash-compatible cartridge. So far it has only been tried in VICE.

**While it plays,** as on a video recorder:

| | |
|---|---|
| Space, or fire | freeze, and go on |
| Cursor left, or the stick (port 2), held | rewind |
| Cursor right, or the stick, held | fast forward |

![The film is rewound, stopped and wound forward again](docs/rewind.gif)

**NTSC:** put `NTSC=1` in front: `NTSC=1 ./play.sh` plays `dist/commodore-64-ad-ntsc.crt`, and `NTSC=1 ./convert.sh holiday.mp4` makes a cartridge for NTSC machines, in `build/ntsc`.
It shows 30 pictures a second instead of 25. Each of them has less time to change, but as much changes in a second.

## Your own film

First, on a Mac with Homebrew and Python 3.11 or newer:

```
brew install cc65 vice ffmpeg
pip3 install numpy scipy pillow torch opencv-python
```

Then:

```
./convert.sh holiday.mp4 seconds=30
./play.sh build/holiday.crt
```

| | |
|---|---|
| `start=12 seconds=30` | which part of the film. A cartridge holds 50 seconds. From about 35 the encoder saves on movement |
| `fit=1` | the whole picture, with black beside it or above and below. Otherwise the middle is cut out in 4:3 |
| `crop=w:h:x:y` | exactly this part of the picture |
| `cuts=98,160,235` | the first picture of each shot, if they are found wrongly |

It also makes `build/holiday_preview.mp4`, which shows on a computer exactly what the C64 will. All in all it takes about four seconds for each second of film on an Apple M-series computer. `./test.sh holiday` then plays the cartridge in VICE and compares
the C64's memory after every picture, its screen for some of them, and every single sample with what they should be. Freeze, rewind and fast forward are tried too.

Close-ups, strong light and calm cameras look best. Small faces and quick, detailed scenes are hard.

## How it works

The idea comes from Benj Edwards' [BX3D](https://www.bxfoundry.com/bx3d/), see [Credits](#credits): pictures that share a library of tiles.
Here the pictures come from a film, and the library is replaced all the time.

| | |
|---|---|
| Screen | extended colour characters, 35 x 25. The screen is cut into 6 bands, each with 64 shapes and 4 backgrounds of its own. Any of the 16 colours on top |
| Shapes | a new set about every second and at every cut, made for just those pictures. It is prepared in the dark and shown at once |
| Dots | [dizzy dithering](https://liamappelbe.medium.com/dizzy-dithering-2ae76dbceba1), different for every shape, so there is no pattern to see. The encoder compares the dots themselves with the film, a little blurred as the eye sees them |
| Changes | between the sets only some characters change. For each one the encoder finds the best moments over the whole second, in the time the C64 has |
| Sound | 4 bits, 7,800 samples a second: one on every second line of the screen. The same clock changes shapes and colours on the way down, so the two never collide |
| Faces | found first. They get more shapes, lifted shadows and one scale of colours, as the C64 has few that suit a face. No face is made lighter than its own lit side |
| Rewind | every set of shapes begins with a whole picture, so the player can jump from one to the next both ways: about 4 pictures a second, 4 times as fast as the film. The sound is every 4th sample, and backwards on the way back. It runs on without a break, and the picture follows it |
| Time | the sound takes over a third of the processor. The busiest pictures leave almost nothing over |

`src/main.s` is the player, `tools/film.py` the encoder. Comments in them and in `tools/mkcrt.py` cover the memory map, raster timing and cartridge layout.

## Credits

**Idea, direction and supervision:** Kenneth Aastrøm ([@aastroem](https://github.com/aastroem)),
[What's The Frequency](https://whatsthefrequency.no).

**The technique:** [BX3D](https://www.bxfoundry.com/bx3d/) by Benj Edwards ([BX Foundry](https://www.bxfoundry.com),
[@benj-edwards](https://github.com/benj-edwards)), an experimental 3D scene codec for the NES. This is a separate implementation of a related idea for film
on the C64; no code is shared. The name is a nod to that. It is not made or endorsed by BX Foundry.

**The film:** "Are you keeping up?", Commodore, Australia 1983. It belongs to its owners and is here as a tribute. The licence below does not cover it, nor the animations above.

**Also:** dizzy dithering is by Liam Appelbe. Colours are matched with the Colodore palette by Philip "Pepto" Timmermann and Björn Ottosson's OkLab; the palette code
comes from [c64-photo-slideshow](https://github.com/aastroem/c64-photo-slideshow) (MIT).
Made with [cc65](https://cc65.github.io), [VICE](https://vice-emu.sourceforge.io), PyTorch, OpenCV and FFmpeg.

Commodore 64 is a trademark of its owner. This is a fan project, not affiliated with or endorsed by them.

## Licence

[MIT](LICENSE) for the code, © 2026 Kenneth Aastrøm.

See also: [Jotun Pinball BX3D](https://github.com/whatsthefrequency/pinball-64) and [Seasons Greetings 3D](https://github.com/whatsthefrequency/xmas-64).
