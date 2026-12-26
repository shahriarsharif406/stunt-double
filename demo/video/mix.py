import json, numpy as np, soundfile as sf
lines = json.load(open('lines.json')); voice = []; sr = 24000
for n, _ in lines:
    a, sr = sf.read(f'{n}.wav'); d = round((len(a)/sr + .7)*30)/30
    seg = np.zeros(round(d*sr)); seg[:len(a)] = a; voice.append(seg)
v = np.concatenate(voice); sf.write('voice.wav', v, sr)
# original soft pad: four slow chords
t = np.arange(len(v))/sr; m = np.zeros_like(t)
chords = [(220,277.2,329.6),(196,246.9,293.7),(174.6,220,261.6),(196,246.9,329.6)]
for i in range(int(t[-1]//4)+1):
    a, b = i*4*sr, min(len(t), (i+1)*4*sr + sr)
    x = t[a:b]-t[a]; env = np.minimum(x/1.0, 1)*np.clip((x[-1]-x)/1.0, 0, 1)
    for f in chords[i % 4]:
        m[a:b] += env*(np.sin(2*np.pi*f/2*x) + .35*np.sin(2*np.pi*f*x))
sf.write('music.wav', m/np.abs(m).max()*.5, sr)
