"""materials for the show, made from scratch: every picture tiles; height maps become normal maps. Sizes in metres are in the names' comments"""
import numpy as np, cv2, math, os
try: import cairocffi as cairo
except Exception: import cairo
os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('tex',exist_ok=True)
R=np.random.default_rng(27); N=2048; O='tex/'
f32=np.float32
fy=np.fft.fftfreq(N)[:,None]; fx=np.fft.rfftfreq(N)[None]; K=np.sqrt(fx*fx+fy*fy)*N
def fbm(lo,hi,p=2.0,sx=1.0,sy=1.0):
    """tileable noise with waves of lo..hi cycles per picture, power falling as k^-p"""
    k=np.sqrt((fx*N/sx)**2+(fy*N/sy)**2); a=np.where((k>=lo)&(k<=hi),np.maximum(k,1)**(-p/2-.5),0)
    z=np.fft.irfft2(a*np.exp(2j*np.pi*R.random(k.shape)),s=(N,N)); z-=z.mean(); return (z/z.std()).astype(f32)
def st(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def lerp(a,b,m): return a*(1-m[...,None])+np.asarray(b,f32)*m[...,None]
def wrap(c,x,y,r,draw):
    for dx in (-N,0,N):
        for dy in (-N,0,N):
            if -r<x+dx<N+r and -r<y+dy<N+r: c.save(); c.translate(dx,dy); draw(c); c.restore()
def canvas(): s=cairo.ImageSurface(cairo.FORMAT_A8,N,N); c=cairo.Context(s); c.set_source_rgba(1,1,1,1); return s,c
def arr(s): return np.frombuffer(s.get_data(),np.uint8).reshape(s.get_height(),s.get_stride())[:,:s.get_width()].astype(f32)/255
def normal(h,strength):
    gx=(np.roll(h,-1,1)-np.roll(h,1,1))*strength; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*strength; n=np.stack([-gx,gy,np.ones_like(h)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); return n*.5+.5
def save(name,rgb,q=93):
    a=np.clip(rgb,0,1); a=(a*255+.5).astype(np.uint8); a=a[...,::-1] if a.ndim==3 else a; cv2.imwrite(O+name+'.jpg',a,[cv2.IMWRITE_JPEG_QUALITY,q])
def strokes(n,len_,w,bend,alpha,seg=14):
    s,c=canvas()
    for _ in range(n):
        x,y,a=R.random()*N,R.random()*N,R.random()*6.283; b=(R.random()-.5)*bend; L=len_*(.4+R.random()); ww=w*(.5+R.random()); al=alpha*(.3+.7*R.random())
        P=[(0,0)]; aa=a
        for i in range(seg): aa+=b+(R.random()-.5)*bend*.3; P.append((P[-1][0]+math.cos(aa)*L/seg,P[-1][1]+math.sin(aa)*L/seg))
        def d(c):
            c.translate(x,y); c.move_to(*P[0]); [c.line_to(*p) for p in P[1:]]; c.set_line_width(ww); c.set_source_rgba(1,1,1,al); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        wrap(c,x,y,L+10,d)
    s.flush(); return arr(s)
def logo(c,h):
    """EsaSim's mark (the hexagon of textures/esacode-logo.png), h high around the origin"""
    c.save(); c.scale(h/512,h/512); c.translate(-224.5,-256); c.set_line_width(37); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for i in range(6): a=math.pi/6+i*math.pi/3; (c.line_to if i else c.move_to)(224.5+237.9*math.cos(a),256+237.9*math.sin(a))
    c.close_path(); c.stroke()
    for x,y,w in ((78,160,137),(234,160,138),(78,232,137),(234,232,82),(78,304,137),(234,304,138)):
        r,g=10,49; c.new_sub_path(); [c.arc(X,Y,r,A,A+math.pi/2) for X,Y,A in ((x+w-r,y+r,-math.pi/2),(x+w-r,y+g-r,0),(x+r,y+g-r,math.pi/2),(x+r,y+r,math.pi))]; c.close_path(); c.fill()
    c.restore()
def mark(c,h,size):
    """the mark; its top points to -x of the world, so that it reads from where most cameras stand"""
    c.save(); c.rotate(-math.pi/2); logo(c,h); c.restore()
def concrete():                                                        # 5 m
    big,mid,fine,grain=fbm(1,8,2.2),fbm(6,60,2.0),fbm(60,400,1.6),fbm(300,1000,.6)
    base=.40+.030*big+.024*mid+.014*fine+.016*grain
    warm=np.stack([base*1.0,base*.985,base*.94],-1)
    patch=st(big+.6*mid,.9,1.25)*.55; warm=lerp(warm,[.53,.53,.51],patch*.55)                   # lighter, newer screed
    s,c=canvas()
    for _ in range(7):
        x,y=R.random()*N,R.random()*N; w,h=160+R.random()*420,110+R.random()*260
        wrap(c,x,y,700,lambda c:(c.translate(x,y),c.rotate(0),c.rectangle(-w/2,-h/2,w,h),c.fill()))
    s.flush(); rep=cv2.GaussianBlur(arr(s),(0,0),2)*st(fbm(3,90,1.5),-1.6,.1); warm=lerp(warm,np.stack([base*1.16]*3,-1)+[.01,.005,-.01],rep*.55)
    warm*=np.array([.985,1.0,.975],f32)
    s,c=canvas()
    for _ in range(5):                                                  # screed laid in strips across the hall, broken edges
        x=R.random()*N; w=90+R.random()*330
        for dx in (-N,0,N): c.rectangle(x+dx,0,w,N); c.fill()
    s.flush(); strip=arr(s); wx=fbm(3,60,1.7)*26; yy,xx=np.mgrid[0:N,0:N].astype(f32); strip=cv2.remap(strip,(xx+wx)%N,yy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP); strip=cv2.GaussianBlur(strip,(0,0),1.5)*st(fbm(4,80,1.6),-1.5,.4); warm=lerp(warm,np.stack([base*1.27,base*1.26,base*1.19],-1),strip*.62)
    s,c=canvas()
    for _ in range(58):                                                 # drill holes filled with white mortar
        x,y,r=R.random()*N,R.random()*N,7+R.random()**2*22; q=R.random()*6; n=R.integers(1,4)
        def d(c):
            c.translate(x,y)
            for i in range(n): c.save(); c.translate(i*r*2.0*math.cos(q),i*r*2.0*math.sin(q)); c.scale(1,.75+.3*R.random()); c.arc(0,0,r*(.7+.4*R.random()),0,6.3); c.set_source_rgba(1,1,1,.55+.45*R.random()); c.fill(); c.restore()
        wrap(c,x,y,140,d)
    s.flush(); dots=arr(s); wy=fbm(20,200,1.4)*4; dots=cv2.remap(dots,(xx+wy)%N,(yy+np.roll(wy,300,0))%N,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP); warm=lerp(warm,[.70,.71,.68],cv2.GaussianBlur(dots,(0,0),1.6)*.85)
    stain=st(fbm(3,30,2.4),1.35,2.3); warm*=(1-.42*stain)[...,None]
    drops=np.zeros((N,N),f32); s,c=canvas()
    for _ in range(170):
        x,y,r=R.random()*N,R.random()*N,3+R.random()**3*38
        wrap(c,x,y,60,lambda c:(c.translate(x,y),c.scale(1,.7+.5*R.random()),c.arc(0,0,r,0,6.3),c.set_source_rgba(1,1,1,.25+.6*R.random()),c.fill()))
    s.flush(); drops=cv2.GaussianBlur(arr(s),(0,0),2.5); warm*=(1-.32*drops*st(fine,-1.5,.6))[...,None]
    tyre=cv2.GaussianBlur(strokes(26,2600,34,.10,.55),(0,0),3)*st(fbm(90,700,1.0),-1.2,.9); warm*=(1-.33*tyre)[...,None]
    scr=strokes(260,300,1.3,.25,.8); warm+=(.09*scr)[...,None]
    # hairline cracks: the borders between random cells, bent, only in places
    cell=np.zeros((N,N),np.uint8); s,c=canvas(); 
    for _ in range(9):
        x,y,a=R.random()*N,R.random()*N,R.random()*6.28; P=[(0,0)]
        for i in range(90): a+=(R.random()-.5)*.9; P.append((P[-1][0]+math.cos(a)*16,P[-1][1]+math.sin(a)*16))
        wrap(c,x,y,1500,lambda c:(c.translate(x,y),c.move_to(0,0),[c.line_to(*p) for p in P],c.set_line_width(1.5),c.stroke()))
    s.flush(); crack=arr(s); warm*=(1-.62*crack)[...,None]; warm*=(1-.22*cv2.GaussianBlur(crack,(0,0),5)*3).clip(.7,1)[...,None]
    agg=(R.random((N,N))>.9965).astype(f32); agg=cv2.GaussianBlur(agg,(0,0),1.1)*5; warm*=(1-.25*agg.clip(0,1))[...,None]
    rough=(.50+.05*mid+.05*fine-.17*stain-.16*drops-.10*patch+.16*rep+.07*scr-.08*tyre).clip(.16,.95)
    h=.5*fine+.35*grain+.9*mid*.4-3.2*crack-1.0*agg+1.2*rep; save('concrete_color',warm); save('concrete_rough',rough); save('concrete_normal',normal(h,.085))
def wood():                                                             # 1 m along x, eight boards
    a=np.zeros((N,N,3),f32); rr=np.zeros((N,N),f32); hh=np.zeros((N,N),f32); y=np.arange(N,dtype=f32)[:,None]/N; x=np.arange(N,dtype=f32)[None]/N; w=fbm(1,9,2.4,.35,2.2); g=fbm(30,900,.9,.03,1); v=fbm(2,24,2,.2,1)
    for i in range(8):
        m=((y*8).astype(int)==i)[:,0]; o=R.random()*40; yy=(y[m]*8-i)+.10*w[m]+.04*np.sin(x*6.28*2+o); rings=.5+.5*np.sin((yy*9+o)+2.2*w[m]); t=.62+.12*R.random()
        c=np.array([.62,.47,.31],f32)*(.80+.34*R.random()); grey=.45*R.random(); c=c*(1-grey)+np.array([.46,.43,.39],f32)*grey
        b=(.80+.20*rings+.07*g[m]+.05*v[m]); a[m]=c*b[...,None]; hh[m]=.6*g[m]+.8*rings
    for _ in range(26):
        kx,ky,r=int(R.random()*N),int(R.random()*N),5+R.random()*12; X=(np.arange(N)-kx+N//2)%N-N//2; Y=(np.arange(N)-ky+N//2)%N-N//2; d=np.sqrt((X[None]/2.2)**2+Y[:,None]**2)/r; k=np.exp(-d**2); a*=(1-.62*k)[...,None]
    dirt=st(fbm(2,50,1.8),.3,2.2); a*=(1-.35*dirt)[...,None]; save('wood_color',a); save('wood_normal',normal(hh,.10)); save('wood_rough',(.78+.06*g-.1*dirt).clip(.4,1))
def carton():                                                           # 2 x 2 faces, each half a metre
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,N,N); c=cairo.Context(s); H=N//2
    kr=[(.575,.445,.315),(.545,.415,.285),(.61,.485,.35),(.565,.435,.30)]
    for q in range(4):
        c.save(); c.translate((q%2)*H,(q//2)*H); c.rectangle(0,0,H,H); c.clip(); c.set_source_rgb(*kr[q]); c.paint()
        ink=(.16,.12,.10,.82); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
        if q in (0,2):                                                  # tape down the middle, with a label
            c.set_source_rgba(.78,.66,.47,.55); c.rectangle(H*.44,0,H*.12,H); c.fill(); c.set_source_rgba(.25,.17,.10,.5); c.rectangle(H*.4985,0,2.4,H); c.fill()
        if q in (0,1):                                                  # shipping label
            X,Y=H*(.60 if q==0 else .10),H*(.58 if q==0 else .12); c.set_source_rgb(.93,.92,.90); c.rectangle(X,Y,300,210); c.fill(); c.set_source_rgb(.10,.10,.12); xx=X+16
            while xx<X+215: w=2+R.integers(0,6); c.rectangle(xx,Y+90,w,64); c.fill(); xx+=w+2+R.integers(0,6)
            c.set_font_size(24); c.move_to(X+16,Y+36); c.show_text('ESASIM LOGISTICS'[:16]); c.set_font_size(17); c.move_to(X+16,Y+64); c.show_text('BAY %02d  NY 27'%R.integers(1,40)); c.set_font_size(20); c.move_to(X+16,Y+186); c.show_text('%06d'%R.integers(1,999999)); c.set_font_size(58); c.move_to(X+240,Y+150); c.show_text('ABCD'[q])
        if q in (1,3):                                                  # printed marks: this way up, glass, keep dry
            for i in range(3):
                X,Y=H*(.54+.14*i),H*.76; c.set_source_rgba(*ink); c.set_line_width(5); c.rectangle(X,Y,H*.115,H*.115); c.stroke(); cx,cy,u=X+H*.0575,Y+H*.0575,H*.04
                if i==0:
                    for d in (-.45,.45): c.move_to(cx+d*u,cy-u); c.line_to(cx+d*u-.35*u,cy-.3*u); c.line_to(cx+d*u+.35*u,cy-.3*u); c.close_path(); c.fill(); c.rectangle(cx+d*u-.1*u,cy-.4*u,.2*u,1.2*u); c.fill()
                    c.rectangle(cx-u,cy+.95*u,2*u,5); c.fill()
                elif i==1: c.arc(cx,cy-.35*u,.6*u,0,math.pi); c.fill(); c.rectangle(cx-.07*u,cy+.1*u,.14*u,.7*u); c.fill(); c.rectangle(cx-.45*u,cy+.75*u,.9*u,5); c.fill()
                else: c.arc(cx,cy-.05*u,.9*u,math.pi,2*math.pi); c.fill(); c.rectangle(cx-.05*u,cy-.1*u,.1*u,.95*u); c.fill()
        if q==3: c.set_font_size(74); c.set_source_rgba(*ink); c.move_to(H*.08,H*.24); c.show_text('EsaSim'); c.set_font_size(27); c.move_to(H*.085,H*.30); c.show_text('PARTS  /  HANDLE WITH CARE')
        c.restore()
    s.flush(); a=np.frombuffer(s.get_data(),np.uint8).reshape(N,N,4)[...,2::-1].astype(f32)/255
    fib=fbm(40,1000,.7,1,.12); flute=np.sin(np.arange(N)[None]*2*np.pi*N/2048*(180/N*1.0))*np.ones((N,1)); mot=fbm(3,50,1.8); m2=(np.minimum(np.abs((np.arange(N)%H)-0),H-(np.arange(N)%H))).astype(f32); edge=np.minimum(m2[None],m2[:,None]); wear=np.exp(-edge/7)*st(fbm(8,200,1.0),-.6,1.3); dent=fbm(2,14,2.4)
    a*=(1+.030*fib+.030*mot+.010*flute)[...,None]; a=lerp(a,[.72,.60,.45],wear*.55); a*=(1-.30*np.exp(-edge/26))[...,None]; scuff=strokes(140,190,2.0,.2,.5); a=lerp(a,[.70,.57,.42],scuff*.4)
    save('carton_color',a); save('carton_normal',normal(.35*fib+.5*flute+7*dent-1.5*np.exp(-edge/9),.05)); rough=.80+.03*fib; tape=np.zeros((N,N),f32); 
    for q in (0,2): X=(q%2)*H;Y=(q//2)*H; tape[Y:Y+H,X+int(H*.44):X+int(H*.56)]=1
    save('carton_rough',(rough-.47*tape).clip(.2,1))
def paint():                                                            # 2 m: chipped, scratched, dirty painted steel (red: bare metal, green: roughness, blue: dirt)
    chip=st(fbm(20,300,1.3)+.5*fbm(2,9,2),2.35,2.75); s1=strokes(150,170,1.6,.12,1); s2=strokes(500,60,1.0,.4,.7); bare=np.clip(chip+.8*s1+.5*s2,0,1); dirt=st(fbm(2,80,1.7),.1,2.3); f=fbm(100,1000,.6); save('paint_mask',np.stack([bare,(.40+.05*f+.18*dirt).clip(0,1),dirt],-1)); save('paint_normal',normal(-2.2*chip-1.2*s1+.22*f+.5*fbm(30,120,1.2),.05))
def stone():                                                            # 3.6 m: dark basalt slabs 1.2 x 0.6 m, still wet from the rain
    g,m,b=fbm(300,1000,.4),fbm(12,200,1.4),fbm(1,7,2.3); a=.060+.006*m+.012*np.abs(g)*(g>1.2)+.004*g; y=np.arange(N)/N*6; x=np.arange(N)/N*3; row=y.astype(int); joint=np.zeros((N,N),f32); tone=np.zeros((N,N),f32)
    for r in range(6):
        xs=(x+.5*(r%2))%3; i=xs.astype(int); fr=xs-i; ed=np.minimum(fr,1-fr)*1.2; M=row==r; fyy=(y-r)[M]; e2=np.minimum(fyy,1-fyy)[:,None]*.6; e=np.minimum(ed[None],e2); joint[M]=(1-st(e,.0022,.0052)); tone[M]=np.array([R.random() for _ in range(3)])[i][None]
    a=a*(.82+.36*tone); a*=(1-.75*joint); wet=st(b+.25*m,-.25,.85); a*=(1-.38*wet); rough=(.44+.05*m-.36*wet+.28*joint).clip(.035,1); save('stone_color',np.stack([a*.97,a*1.0,a*1.07],-1)); save('stone_rough',rough); save('stone_normal',normal((.5*m+.5*g)*(1-wet)-9*joint*(1-.6*wet)+.15*fbm(4,40,2)*wet,.045))
def facade():                                                           # 16 windows x 8 floors: offices behind glass. color = light that comes out; mask = glass
    W=16; F_=8; cw=N//W; ch=N//F_; E=np.zeros((N,N,3),f32); g=np.zeros((N,N),f32); X=np.arange(cw)/cw; Y=np.arange(ch)/ch
    warm=np.array([1.0,.74,.46]);cool=np.array([.80,.92,1.0]); zone={}
    for f in range(F_):
        i=0
        while i<W:
            n=int(R.integers(2,6)); lit=R.random()<.46; col=warm*(.85+.3*R.random()) if R.random()<.62 else cool*(.8+.3*R.random()); lv=.35+.9*R.random(); depth=R.random()
            for w in range(i,min(W,i+n)):
                y0,x0=f*ch,w*cw; yy,xx=np.meshgrid(Y,X,indexing='ij'); room=np.zeros((ch,cw,3))
                if lit:
                    ceil=np.exp(-((yy-.13)/.055)**2)*2.6*(np.abs(((xx+w*1.0)*1.5)%1-.5)<.33); wall=(.30+.42*(1-yy))*np.ones_like(xx); furn=st(yy,.70+.10*R.random(),.76+.10*R.random()); per=np.exp(-((xx-R.random())/.05)**2)*(yy>.48)*(R.random()<.14); room=(wall*(1-.72*furn)*(1-.8*per)+ceil)[...,None]*col*lv
                    if R.random()<.30: b=.25+.6*R.random(); bl=(yy<b); room=np.where(bl[...,None],room*(.34+.16*np.sin(yy*ch*.9)[...,None])+col*lv*.14,room)
                    if R.random()<.2: s0=R.random(); sc=(np.abs(xx-s0)<.10)&(np.abs(yy-.62)<.045); room[sc]=np.array([.5,.75,1.3])*1.1
                else: room+=np.array([.010,.013,.020])*(1+R.random())
                E[y0:y0+ch,x0:x0+cw]=room; g[y0:y0+ch,x0:x0+cw]=1
                mu=(xx<.030)|(xx>.970)|(yy>.925)|(yy<.018); g[y0:y0+ch,x0:x0+cw][mu]=0; E[y0:y0+ch,x0:x0+cw][mu]=0
            i+=n
    E=cv2.GaussianBlur(E,(0,0),.8); save('facade_light',np.sqrt(np.clip(E/3.2,0,1))); save('facade_glass',cv2.GaussianBlur(g,(0,0),.7))
def helipad():                                                          # one picture of the whole deck, 19.4 x 19.4 m: 4096 px. color; rough = wetness and puddles; mask
    global N,fy,fx
    N0=N; N=4096; fy=np.fft.fftfreq(N)[:,None]; fx=np.fft.rfftfreq(N)[None]
    px=N/19.4; g,m,b,l=fbm(700,2000,.5),fbm(40,700,1.4),fbm(4,40,2.0),fbm(1,6,2.4)
    base=.115+.010*g+.012*m+.012*b+.010*l; a=np.stack([base*1.0,base*1.0,base*.985],-1)
    agg=(R.random((N,N))>.985).astype(f32); agg=cv2.GaussianBlur(agg,(0,0),.8)*3; a+=(agg*.05)[...,None]
    # paint: circle, EsaSim's mark, a ring of dashes, touchdown marks, letters
    s=cairo.ImageSurface(cairo.FORMAT_A8,N,N); y=cairo.ImageSurface(cairo.FORMAT_A8,N,N); c=cairo.Context(s); c.translate(N/2,N/2); c.scale(px,px); c.set_source_rgba(1,1,1,1)
    c.set_line_width(.40); c.arc(0,0,7.5,0,7); c.stroke(); w=.42
    mark(c,5.6,0)
    c2=cairo.Context(y); c2.translate(N/2,N/2); c2.scale(px,px); c2.set_source_rgba(1,1,1,1); c2.set_line_width(.28); c2.arc(0,0,4.7,0,7); c2.stroke()
    for k in range(4):                                                  # corner brackets
        c.save(); c.rotate(k*math.pi/2); c.set_line_width(.22); c.move_to(7.2,8.9); c.line_to(8.9,8.9); c.line_to(8.9,7.2); c.stroke(); c.restore()
    c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(.95); 
    for t,x,yy in (('NY 27',-8.45,-7.55),('4.5t',5.9,-7.55)): c.move_to(x,yy); c.show_text(t)
    s.flush();y.flush(); wear=st(m+.8*b+.5*g,-1.55,-.15); W_=arr_(s)*wear; Y_=arr_(y)*wear*.92
    grit=(1+.10*m+.06*b)
    a=lerp(a,np.array([.56,.56,.54]),W_*.93)*(1-0*W_[...,None]); a=lerp(a,np.array([.60,.36,.035]),Y_*.93); a*=grit[...,None]
    # joints of the slabs, tyre and skid marks, oil, repairs, cracks
    X=np.arange(N)/px; d=np.minimum((X%3.2333),3.2333-(X%3.2333)); j=np.maximum((d<.011)[None,:],(d<.011)[:,None]).astype(f32); j=cv2.GaussianBlur(j,(0,0),1.0); a*=(1-.75*j)[...,None]
    sk=cv2.GaussianBlur(strokes(34,1100,22,.06,.6),(0,0),2.5)*st(m,-1.2,.9); a*=(1-.45*sk)[...,None]; oil=st(fbm(10,90,2.2),1.7,2.6); a*=(1-.45*oil)[...,None]
    s,c=canvas()
    for _ in range(16):
        x,yy,t=R.random()*N,R.random()*N,R.random()*6.28; c.move_to(x,yy)
        for i in range(70): t+=(R.random()-.5)*.8; x+=math.cos(t)*11; yy+=math.sin(t)*11; c.line_to(x,yy)
        c.set_line_width(1.4); c.stroke()
    s.flush(); cr=arr(s); a*=(1-.6*cr)[...,None]
    # water: a low place holds a puddle; its edge follows the ground
    h=.62*fbm(2,9,2.6)+.42*l+.13*b+.022*m; pud=st(h,-.74,-.80); damp=st(h,.55,-1.0); film=damp*st(m+.4*g,1.2,-.6); a*=(1-.42*damp-.12*pud)[...,None]
    rough=(.62+.05*m+.04*g+.1*j-.10*(W_+Y_)-.33*film).clip(.12,1); rough=rough*(1-pud)+.012*pud
    hm=(.45*g+.55*m-1.6*cr-2.2*j+.5*(W_+Y_))*(1-pud)
    save('pad_color',a); save('pad_rough',rough,95); save('pad_normal',normal(hm,.055)); save('pad_water',pud); print('puddles',float(pud.mean()),'damp',float(damp.mean())); N=N0; fy=np.fft.fftfreq(N)[:,None]; fx=np.fft.rfftfreq(N)[None]
def arr_(s): return np.frombuffer(s.get_data(),np.uint8).reshape(s.get_height(),s.get_stride())[:,:s.get_width()].astype(f32)/255

def floor():
    """the floor of the test cell, x -30..14, y -9.6..9.6 (100 dots a metre): red = repaired places, green = filled drill holes, blue = the worn mark"""
    W,H=4400,1920; r=np.random.default_rng(8)
    def cv(): s=cairo.ImageSurface(cairo.FORMAT_A8,W,H); c=cairo.Context(s); c.scale(100,100); c.translate(30,9.6); c.set_source_rgba(1,1,1,1); return s,c
    n=lambda k,sd: cv2.resize(cv2.GaussianBlur(np.random.default_rng(sd).standard_normal((H//k+2,W//k+2)).astype(f32),(0,0),1.1),(W,H),interpolation=cv2.INTER_CUBIC)*2.2
    rag=.5*n(9,1)+.5*n(30,2)+.4*n(80,3)
    def ragged(a,k=1.0): return st(cv2.GaussianBlur(a,(0,0),5)+.34*k*rag,.36,.74)*(.80+.10*n(6,4)).clip(.3,1)
    s,c=cv()
    for x,y,w,h in ((-20.5,-3.2,1.5,6.2),(-17.6,-2.6,.75,5.4),(-14.9,-3.4,.55,6.6),(-12.6,-1.0,.6,3.9),(-9.2,-3.3,1.1,3.1),(-6.1,-.2,.5,3.6),(-2.6,-3.4,.9,6.4),(3.3,-3,.6,6),(8.0,-2.2,1.2,4)): c.set_source_rgba(1,1,1,.55+.45*r.random()); c.rectangle(x,y,w,h); c.fill()
    c.set_source_rgba(1,1,1,.8); c.rectangle(-22.5,.35,24,.42); c.fill(); s.flush(); p=ragged(arr_(s))
    s,c=cv()
    for _ in range(330):
        x,y=-29+42*r.random(),(-1 if r.random()<.5 else 1)*3.0*r.random()**.8+.3; q=.035+.06*r.random()**2
        for dx in ((0,.30) if r.random()<.35 else (0,)): c.save(); c.translate(x+dx,y+.1*r.random()); c.scale(1,.7+.5*r.random()); c.arc(0,0,q,0,7); c.restore(); c.set_source_rgba(1,1,1,.5+.5*r.random()); c.fill()
    s.flush(); g=st(cv2.GaussianBlur(arr_(s),(0,0),1.6)+.10*rag,.30,.62)
    s,c=cv()
    for x,h in ((-15.6,2.9),(0.2,3.6)): c.save(); c.translate(x,0); mark(c,h,h*.235); c.restore()
    s.flush(); m=arr_(s); wear=st(.55*n(7,5)+.7*n(26,6)+.55*n(90,7),-1.45,.15); lane=np.interp(np.arange(H)/100-9.6,[-9,-1.3,-.7,-.2,.4,1.0,9],[1,1,.72,.72,.80,1,1]).astype(f32)[:,None]
    save('floor_marks',np.stack([p,g,m*wear*lane],-1),95)
def signs():
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,1024,256); c=cairo.Context(s); c.set_source_rgb(0,0,0); c.paint(); c.set_source_rgb(1,1,1); c.save(); c.translate(150,128); logo(c,200); c.restore(); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(168); c.move_to(292,188); c.show_text('EsaSim'); s.flush(); save('chest',np.frombuffer(s.get_data(),np.uint8).reshape(256,1024,4)[...,2::-1].astype(f32)/255)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,512,720); c=cairo.Context(s); c.set_source_rgb(.90,.90,.88); c.paint(); c.set_line_width(5); c.set_source_rgb(.05,.05,.05); c.rectangle(30,30,452,660); c.stroke(); c.set_source_rgb(.62,.03,.03); c.rectangle(33,33,446,92); c.fill(); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_source_rgb(.95,.95,.95); c.set_font_size(66); c.move_to(110,104); c.show_text('DANGER'); c.move_to(70,52); c.line_to(44,102); c.line_to(96,102); c.close_path(); c.fill()
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(256,180); c.line_to(120,420); c.line_to(392,420); c.close_path(); c.set_source_rgb(.04,.04,.04); c.set_line_width(34); c.stroke_preserve(); c.set_source_rgb(.93,.66,.03); c.fill(); c.set_source_rgb(.04,.04,.04)
    for q in ((212,340,76,40),(222,292,8,50),(222,292,54,8),(268,292,8,50),(300,268,9,112),(300,372,56,8)): c.rectangle(*q); c.fill()          # a lift truck
    for x in (228,276): c.arc(x,386,13,0,7); c.fill()
    c.set_line_width(4); c.move_to(33,500); c.line_to(479,500); c.stroke(); c.set_font_size(43)
    for t,y in (('Watch for',578),('moving vehicles',638)): c.move_to(52,y); c.show_text(t)
    s.flush(); save('danger',np.frombuffer(s.get_data(),np.uint8).reshape(720,512,4)[...,2::-1].astype(f32)/255)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,1024,1024); c=cairo.Context(s); c.set_source_rgb(.93,.93,.92); c.paint(); c.set_source_rgb(.03,.03,.035); r=np.random.default_rng(5)
    for q in range(4):                                                  # four boards with a square code
        X,Y=(q%2)*512,(q//2)*512; c.set_source_rgb(.03,.03,.035); c.rectangle(X+76,Y+40,360,360); c.fill(); G=r.random((5,5))<.5; G[0,0]=True; G[0,4]=False; c.set_source_rgb(.93,.93,.92)
        for i in range(5):
            for j in range(5):
                if G[i,j]: c.rectangle(X+76+45+j*54,Y+40+45+i*54,54.5,54.5); c.fill()
        c.set_source_rgb(.03,.03,.035); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(44); c.move_to(X+92,Y+466); c.show_text('NY27-%02d'%(q+1))
    s.flush(); save('tags',np.frombuffer(s.get_data(),np.uint8).reshape(1024,1024,4)[...,2::-1].astype(f32)/255)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,1024,384); c=cairo.Context(s); c.set_source_rgb(.90,.90,.89); c.paint(); c.set_source_rgb(.07,.08,.10); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD); c.set_font_size(138); t='Test Cell 01'; w=c.text_extents(t)[4]; c.move_to(512-w/2,190); c.show_text(t); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_NORMAL); c.set_font_size(64); t='EsaSim'; w=c.text_extents(t)[4]; c.move_to(512-w/2,308); c.show_text(t); s.flush(); save('cellsign',np.frombuffer(s.get_data(),np.uint8).reshape(384,1024,4)[...,2::-1].astype(f32)/255)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,512,512); c=cairo.Context(s); c.set_source_rgb(.90,.62,.03); c.paint(); c.set_source_rgb(.03,.03,.03); c.set_line_width(7); c.rectangle(16,16,480,480); c.stroke(); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
    for t,z,yy in (('FIREWORKS',72,96),('MIDNIGHT ONLY',46,462)): c.set_font_size(z); w=c.text_extents(t)[4]; c.move_to(256-w/2,yy); c.show_text(t)
    s.flush(); save('plate',np.frombuffer(s.get_data(),np.uint8).reshape(512,512,4)[...,2::-1].astype(f32)/255)
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,840,600); c=cairo.Context(s); c.set_source_rgb(.86,.36,.08); c.paint(); c.set_source_rgb(.04,.035,.03); c.set_line_width(12); c.rectangle(30,30,780,540); c.stroke(); c.rectangle(60,58,720,150); c.fill(); c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
    for t,yy,z,q in (('WARNING',173,112,(.86,.36,.08)),('DO NOT ENTER',318,78,(.04,.035,.03)),('AUTHORIZED',420,78,(.04,.035,.03)),('PERSONNEL ONLY',522,72,(.04,.035,.03))): c.set_source_rgb(*q); c.set_font_size(z); w=c.text_extents(t)[4]; c.move_to(420-w/2,yy); c.show_text(t)
    s.flush(); save('warn',np.frombuffer(s.get_data(),np.uint8).reshape(600,840,4)[...,2::-1].astype(f32)/255)          # the sign on the far cage
    # the windows of the office: trees in the daylight, far out of focus
    H,W=512,1024; r=np.random.default_rng(12); g=lambda k,sd: cv2.resize(cv2.GaussianBlur(np.random.default_rng(sd).standard_normal((H//k+2,W//k+2)).astype(f32),(0,0),1.0),(W,H),interpolation=cv2.INTER_CUBIC)*2.4
    f=.55*g(60,1)+.40*g(26,2)+.20*g(12,3); y=np.linspace(0,1,H,dtype=f32)[:,None]; leaf=lerp(np.broadcast_to(np.array([.035,.105,.045],f32),(H,W,3)),[.20,.42,.14],st(f,-.9,1.2)); sky=st(f+1.5*(.42-y)*2,1.15,1.75); col=lerp(leaf,[.74,.86,.90],sky); col=lerp(col,[.20,.27,.12],st(y+0*f,.80,.90)); col=cv2.GaussianBlur(col.astype(f32),(0,0),6)
    save('trees',np.sqrt(np.clip(col,0,1)))
if __name__=='__main__':
    import sys,time
    for f in (concrete,wood,carton,paint,facade,signs,floor,helipad):
        t=time.time(); f(); print(f.__name__,round(time.time()-t,1),flush=True)
