import sys, subprocess, numpy as np
SR=22050
def load(p):
    raw=subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar",str(SR),"-f","f32le","-"],capture_output=True,check=True).stdout
    return np.frombuffer(raw,np.float32)
def onset(x,hop=256):
    n=len(x)//hop; win=1024
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,(0,win)),win)[::hop][:n]
    S=np.abs(np.fft.rfft(frames*np.hanning(win),axis=1))
    S=np.log1p(10*S)
    d=np.maximum(0,np.diff(S,axis=0)).sum(1)
    d=np.concatenate([[0],d]); d-=np.convolve(d,np.ones(16)/16,'same'); d=np.maximum(d,0)
    return d, SR/hop
for p in sys.argv[1:]:
    x=load(p); o,fr=onset(x)
    best=None
    for bpm in np.arange(100,140.01,0.05):
        per=60/bpm*fr
        # comb score over phases
        for ph in np.linspace(0,per,40,endpoint=False):
            idx=(ph+np.arange(0,len(o)/per-1)*per).astype(int)
            sc=o[idx].mean()
            if best is None or sc>best[0]: best=(sc,bpm,ph/fr)
    print(p, "bpm=%.2f phase=%.3fs"%(best[1],best[2]))
