# Rotary engine sounds: sources

The rotary engines' sounds are cut from the Shuttleworth Trust's own engine-run videos on YouTube,
or synthesized from measurements of them. Jay Dolan's note on their licence: "don't worry about
taking clips from the Shuttleworth Collection their stuff is all public domain." YouTube lists no
licence of its own for these videos (`yt-dlp` reports `NA`).

The FlightGear sounds beside these keep their own records, in `target/aces/docs/sounds-*.txt`.

## Videos

| Video | Uploader | Aircraft and engine |
|---|---|---|
| https://www.youtube.com/watch?v=MsLQhapz7D0, "Sopwith Camel Full Engine Run", 2022-04-21 | The Shuttleworth Trust | Sopwith Camel (Northern Aeroplane Workshops reproduction), Clerget 9B |
| https://www.youtube.com/watch?v=BGGceGFTWf8, "Sopwith Pup Full Engine Run", 2022-03-29 | The Shuttleworth Trust | Sopwith Pup, Le Rhone 80 hp (9C) |
| https://www.youtube.com/watch?v=6BxMIKey9vw, "Bristol M1c Full Engine Run", 2022-04-21 | The Shuttleworth Trust | Bristol M.1C (Northern Aeroplane Workshops reproduction), Le Rhone 110 hp (9J) |

The audio was downloaded alone, with `yt-dlp -f bestaudio`, and decoded to mono at 44.1 kHz.

## Files

Each loop is the stretch of a ground run at full or part throttle where the engine held its speed
steadiest. Its speed was measured from its firing frequency: a nine-cylinder four-stroke rotary
fires 4.5 times a revolution. Each was high-passed at 25 Hz, cut to a whole number of the engine's
cycles (two revolutions) of about 3 s, its seam crossfaded over 0.25 s at equal power, normalized to
-16 dBFS RMS, and its peaks above -2 dBFS softly limited. Mono, 16 bit, 44.1 kHz.

| File | Engine | Video | From | rpm |
|---|---|---|---|---|
| `sopwith-camel/slowrunning.wav` | Clerget 9B | MsLQhapz7D0 | 2:26.12 | 770 |
| `sopwith-camel/running.wav` | Clerget 9B | MsLQhapz7D0 | 1:23.50 | 903 |
| `sopwith-camel/fastrunning.wav` | Clerget 9B | MsLQhapz7D0 | 1:48.88 | 1117 |
| `nieuport-11/slowrunning.wav` | Le Rhone 9C | BGGceGFTWf8 | 4:19.00 | 623 |
| `nieuport-11/running.wav` | Le Rhone 9C | BGGceGFTWf8 | 1:22.62 | 853 |
| `nieuport-11/fastrunning.wav` | Le Rhone 9C | BGGceGFTWf8 | 1:46.00 | 1029 |
| `nieuport-17/slowrunning.wav` | Le Rhone 9J | 6BxMIKey9vw | 1:37.00 | 818 |
| `nieuport-17/running.wav` | Le Rhone 9J | 6BxMIKey9vw | 0:53.50 | 969 |
| `nieuport-17/fastrunning.wav` | Le Rhone 9J | 6BxMIKey9vw | 2:12.12 | 1117 |
| `rotary/start.wav` | Clerget 9B | MsLQhapz7D0 | 0:07.30 to 0:10.60 | its first coughs and catch |
| `rotary/windmill.wav` | any rotary | none: synthesized | | 605.6 |

Each loop lasts from the time given for a whole number of cycles, 2.8 to 3.3 s.

`rotary/start.wav` is the Camel's start, faded in over 20 ms and out over its last second, and
normalized so that its loudest half second is at -16 dBFS RMS.

`rotary/windmill.wav` is an engine turning with its ignition cut. No ground run holds one steady,
so it is noise shaped to the octave spectrum of the Pup's engine running down after its ignition
was cut (BGGceGFTWf8, 4:30 to 4:31), swelling with its two-bladed propeller and, less, with each
revolution, as the Pup's swish did, at 605.6 rpm. Its period is a whole number of samples
(131072, 2.972 s), so it loops without a seam.

## Where each engine is heard

The client game (`src/cgame/aces/cg_module.c`) gives each rotary the engine it flew, or the nearest
one recorded:

- the Clerget 9B: the Sopwith Camel and the Sopwith Triplane;
- the Le Rhone 9C: the Nieuport 11 and the Caudrons G.3 and G.4, which flew it, and the Airco DH.2's
  Gnome Monosoupape and the Fokker E.III's Oberursel U.I, which none of these videos records;
- the Le Rhone 9J: the Nieuport 17, and the Fokker Dr.I, whose Oberursel Ur.II copied it.

## Measured only

Historical Aviation Film Unit's "Sopwith Camel Rotary Engine Rock 'n' Roll"
(https://www.youtube.com/watch?v=u3DXEsC4Pq8), of a Gnome-engined Camel, reserves its rights. None of
it is in these files. Its blips, at 0:42 to 0:46, were measured to set how the client game cuts and
catches an engine: its firing stops and starts within 0.1 to 0.15 s, and blipped, it is 11 to 13 dB
quieter.
