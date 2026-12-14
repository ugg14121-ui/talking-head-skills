#!/usr/bin/env python3
"""Apply a tracked, skin-only softening and lighting correction to a talking-head clip."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def probe(source):
    result = subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(source)
    ])
    return next(stream for stream in json.loads(result)['streams'] if stream['codec_type'] == 'video')


def detect(source, width, fps, temp, detector):
    # Use regularly spaced frames in the same orientation as the decoded stream.
    step = max(1, round(fps / 10))
    run('ffmpeg', '-v', 'error', '-i', source, '-vf',
        f"select='not(mod(n,{step}))',scale={min(width,540)}:-2",
        '-fps_mode', 'vfr', temp / '%06d.jpg')
    files = sorted(temp.glob('*.jpg'))
    if not files:
        raise RuntimeError('No face detection frames')
    observations = []
    for offset in range(0, len(files), 250):
        command = [str(detector)] + [str(p) for p in files[offset:offset+250]]
        output = subprocess.check_output(command, text=True)
        observations.extend(json.loads(line) for line in output.splitlines())
    if len(observations) != len(files):
        raise RuntimeError('Face detections do not match sampled frames')
    return step, observations


def feathered_ellipse(xx, yy, cx, cy, rx, ry):
    distance = ((xx-cx)/max(rx,1))**2 + ((yy-cy)/max(ry,1))**2
    return np.clip((1.05-distance)/.36, 0, 1)


def interpolate(observations, index, step):
    left = min(index//step, len(observations)-1)
    right = min(left+1, len(observations)-1)
    a,b = observations[left],observations[right]
    if a is None or b is None:
        return a if index%step < step/2 else b
    f = (index % step)/step if right != left else 0
    return {'box': np.array(a['box'])*(1-f)+np.array(b['box'])*f,
            'features': np.array(a['features'])*(1-f)+np.array(b['features'])*f
            if len(a['features']) == len(b['features']) else a['features']}


def retouch(frame, face, strength):
    if face is None:
        return frame
    h,w = frame.shape[:2]
    x,y,fw,fh = np.array(face['box'])*[w,h,w,h]
    if fw<30 or fh<30:
        return frame
    left,right = max(0,int(x-fw*.18)),min(w,int(x+fw*1.18))
    top,bottom = max(0,int(y-fh*.25)),min(h,int(y+fh*1.08))
    roi = frame[top:bottom,left:right].astype(np.float32)
    if roi.size == 0:
        return frame
    yy,xx = np.ogrid[top:bottom,left:right]
    spatial = feathered_ellipse(xx,yy,x+fw*.5,y+fh*.46,fw*.55,fh*.66)
    r,g,b = roi.transpose(2,0,1)
    luminance = .2126*r+.7152*g+.0722*b
    skin = np.clip((r-b-6)/28,0,1)*np.clip((r-g-2)/11,0,1)*np.clip((luminance-48)/45,0,1)
    mask = skin*spatial
    # Protect the eye sockets, brows, glasses and lips with softly padded landmarks.
    for rect in face['features']:
        x1,y1,x2,y2=np.array(rect)*[w,h,w,h]
        rx=(x2-x1)/2+fw*.085
        ry=(y2-y1)/2+fh*.055
        mask *= 1-feathered_ellipse(xx,yy,(x1+x2)/2,(y1+y2)/2,rx,ry)
    mask=gaussian_filter(mask, sigma=max(1.4,fw*.009))
    # Preserve high-contrast edges while reducing small skin texture.
    sigma=max(1.4,fw*.012)
    smooth=gaussian_filter(roi,sigma=(sigma,sigma,0))
    residual=smooth-roi
    edge=np.max(np.abs(residual),axis=2)
    edge_keep=np.clip(1-edge/38,0,1)
    soft=roi+residual*(mask*edge_keep*strength*.65)[...,None]
    tone=(255-luminance)*.065*strength*mask
    soft+=tone[...,None]
    soft+=np.array([2.0,.8,-.6],dtype=np.float32)*strength*mask[...,None]
    frame[top:bottom,left:right]=np.clip(soft+.5,0,255).astype(np.uint8)
    return frame


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--strength',type=float,default=.8)
    args=parser.parse_args()
    if not 0 <= args.strength <= 1:
        parser.error('strength must be between 0 and 1')
    if args.source.resolve()==args.output.resolve() or args.output.exists():
        parser.error('choose a new output file')
    stream=probe(args.source)
    w,h=stream['width'],stream['height']
    fps_n,fps_d=map(int,stream['r_frame_rate'].split('/'))
    fps=fps_n/fps_d
    if stream.get('color_transfer') in ('smpte2084','arib-std-b67'):
        parser.error('prepare a confirmed SDR working clip first')
    if any(data.get('rotation', 0) % 360 for data in stream.get('side_data_list', [])):
        parser.error('prepare an upright working clip first')
    if stream.get('avg_frame_rate') != stream.get('r_frame_rate'):
        parser.error('prepare a constant frame rate working clip first')
    detector_source=Path(__file__).with_name('face_landmarks.swift')
    with tempfile.TemporaryDirectory(prefix='youzhiyuan-beauty-') as directory:
        temp=Path(directory)
        detector=temp/'detect'
        run('swiftc','-O',detector_source,'-o',detector)
        step,observations=detect(args.source,w,fps,temp,detector)
        found=sum(item is not None for item in observations)
        print(f'Face detected in {found}/{len(observations)} samples',flush=True)
        if found==0:
            raise RuntimeError('No face detected in this clip')
        decoder=subprocess.Popen(['ffmpeg','-v','error','-i',str(args.source),'-map','0:v:0',
                                   '-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
        temporary=temp/'beauty-output.mp4'
        encoder=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
            '-s',f'{w}x{h}','-r',stream['r_frame_rate'],'-i','-','-i',str(args.source),
            '-map','0:v:0','-map','1:a:0?','-c:v','libx264','-preset','fast','-crf','17',
            '-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
            '-c:a','copy','-movflags','+faststart',str(temporary)],stdin=subprocess.PIPE)
        size=w*h*3
        count=0
        try:
            while True:
                raw=decoder.stdout.read(size)
                if not raw: break
                if len(raw)!=size: raise RuntimeError('Incomplete video frame')
                frame=np.frombuffer(raw,dtype=np.uint8).reshape(h,w,3).copy()
                frame=retouch(frame,interpolate(observations,count,step),args.strength)
                encoder.stdin.write(frame.tobytes())
                count+=1
            encoder.stdin.close()
            if decoder.wait()!=0 or encoder.wait()!=0:
                raise RuntimeError('Video processing failed')
            shutil.move(temporary, args.output)
        finally:
            for process in (decoder,encoder):
                if process.poll() is None:
                    process.kill()
                    process.wait()
            if temporary.exists():
                temporary.unlink()
        print(f'Processed {count} frames at {fps:.3f} fps',flush=True)


if __name__=='__main__':
    main()
