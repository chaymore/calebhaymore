import numpy as np,wave,sys,os
sr=44100; out=sys.argv[1]; os.makedirs(out,exist_ok=True)
rng=np.random.default_rng(3)
def save(name,y):
    y=y/np.max(np.abs(y))*0.7
    pcm=(np.clip(y.T,-1,1)*32767).astype('<i2').tobytes()
    with wave.open(f'{out}/{name}.wav','wb') as w: w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes(pcm)
def lp(x,a):  # one-pole lowpass
    y=np.empty_like(x); s=0.0
    for i in range(len(x)): s+=a*(x[i]-s); y[i]=s
    return y
# reverb IR
L=int(4.5*sr); t=np.arange(L)/sr
ir=[]
for c in range(2):
    n=rng.standard_normal(L)*np.exp(-t/1.1)
    n=np.convolve(n,np.ones(6)/6,'same')
    ir.append(n)
ir=np.array(ir); ir/=np.sqrt((ir**2).sum(axis=1,keepdims=True))
def verb(dry,mix=0.45):
    wet=np.array([np.fft.irfft(np.fft.rfft(dry,len(dry)+L)*np.fft.rfft(ir[c],len(dry)+L))[:len(dry)+L] for c in range(2)])
    d=np.zeros_like(wet); d[0,:len(dry)]=dry; d[1,:len(dry)]=dry
    return d*(1-mix)+wet*mix*2.2
def bowl(f,dur=5.0,bright=1.0,soft=0.006):
    n=int(dur*sr); t=np.arange(n)/sr
    parts=[(1,1,2.6),(2.71,0.32*bright,1.2),(5.15,0.12*bright,0.6),(8.4,0.05*bright,0.3)]
    y=np.zeros(n)
    for r,a,d in parts:
        for det in (-0.35,0.35):
            y+=a*np.sin(2*np.pi*(f*r+det*r)*t+rng.uniform(0,6))*np.exp(-t/d)
    att=1-np.exp(-t/soft)
    return y*att
NOTE=lambda m:440*2**((m-69)/12)
# counts 1-4: D5 E5 F#5 A5 ; gentle
for i,m in enumerate([74,76,78,81]):
    save(f'tap{i+1}',verb(bowl(NOTE(m),4.0,0.8)*0.8,0.5))
# five: bloom chord, staggered, longer
n=int(7*sr); y=np.zeros(n)
for k,(m,a) in enumerate([(62,0.7),(74,0.8),(81,0.6),(86,0.45),(90,0.3)]):
    b=bowl(NOTE(m),7.0-k*0.09,0.9,0.02)*a
    off=int(k*0.09*sr); y[off:]+=b[:n-off]
save('five',verb(y,0.6))
# miss: low, soft, muted
mm=bowl(NOTE(57),3.0,0.15,0.03)
save('miss',verb(lp(mm,0.08)*3,0.55))
print('ok')
