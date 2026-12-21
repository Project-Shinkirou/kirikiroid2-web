from io import BytesIO
from pathlib import Path
import math, struct, wave

here = Path(__file__).resolve().parent
files = {}
buf = BytesIO()
with wave.open(buf, 'wb') as tone:
    tone.setparams((2, 2, 44100, 0, 'NONE', ''))
    tone.writeframes(b''.join(struct.pack('<h', int(512*math.sin(i*math.tau/100)))*2
                              for i in range(44100*5)))
files['/tone.wav'] = buf.getvalue()
files['/startup.tjs'] = b'var tone;\n' + (here/'startup.tjs').read_bytes().replace(
    b'win.caption = "INPUT_DONE";',
    b'var a = ["probe"]; a.save("file://./game/savedata/probe.txt"); '
    b'tone = new WaveSoundBuffer(win); tone.open("tone.wav"); tone.play();')

files['/startup.tjs'] = files['/startup.tjs'].replace(
    b'fillRect(0,0,320,240,0xffc02040);', b"""
        var savePath = "file://./game/savedata/probe.txt";
        var color = 0xffc02040;
        if (Storages.isExistentStorage(savePath)) {
            var saved = new Array();
            saved.load(savePath);
            if (saved[0] == "probe") color = 0xff2040c0;
        }
        fillRect(0,0,320,240,color);
    """)
