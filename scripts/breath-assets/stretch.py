import numpy as np,sys,subprocess,wave
src,out,start,dur,factor,outlen=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6])
sr=44100
raw=subprocess.run(['ffmpeg','-loglevel','error','-ss',str(start),'-t',str(dur),'-i',src,'-f','f32le','-ac','2','-ar',str(sr),'-'],capture_output=True).stdout
x=np.frombuffer(raw,np.float32).reshape(-1,2).T.astype(np.float64)
W=2**16; half=W//2
win=(1-np.linspace(-1,1,W)**2)**1.25
rng=np.random.default_rng(7)
n_out=int(outlen*sr); hop_out=half; hop_in=hop_out/factor
y=np.zeros((2,n_out+W))
pos=0.0;o=0
while o<n_out:
    i=int(pos)%(x.shape[1]-W)
    for c in range(2):
        seg=x[c,i:i+W]*win
        S=np.abs(np.fft.rfft(seg))
        ph=rng.uniform(0,2*np.pi,S.shape)
        s=np.fft.irfft(S*np.exp(1j*ph))*win
        y[c,o:o+W]+=s
    o+=hop_out; pos+=hop_in
y=y[:,:n_out]
# seamless loop: crossfade tail into head
xf=int(8*sr)
t=np.linspace(0,1,xf)
head=y[:,:xf].copy(); tail=y[:,-xf:]
y=y[:,:-xf]; y[:,:xf]=head*np.sqrt(t)+tail*np.sqrt(1-t)
y/=np.max(np.abs(y))/0.5
pcm=(np.clip(y.T,-1,1)*32767).astype('<i2').tobytes()
with wave.open(out,'wb') as w: w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes(pcm)
print(out,y.shape[1]/sr)
