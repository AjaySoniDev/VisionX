"""Local TCP server exercising the unchanged VisionX-2 packet schema and recorder hooks."""
import io,json,socket,struct,tempfile,threading,time
from pathlib import Path
from PIL import Image
from journey_recorder import record

def run():
    jpg=io.BytesIO();Image.new('RGB',(640,480),'white').save(jpg,format='JPEG');jpeg=jpg.getvalue()
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as srv:
        srv.bind(('127.0.0.1',0));srv.listen(1);port=srv.getsockname()[1];stop=threading.Event();seen=[];started=[]
        def serve():
            with srv.accept()[0] as c:
                base=time.monotonic_ns()
                for i in range(10):
                    t=base+(i+1)*500_000_000
                    rows=[[i*50+j,t-(49-j)*10_000_000,0.,0.,9.8,0.,0.,0.] for j in range(50)]
                    m=dict(protocol='visionx-2',calibrated=False,clock='pi_monotonic_ns',imu_units='m/s^2,rad/s',session='fake',sequence=i,imu_first_expected_id=i*50,imu_next_id=(i+1)*50,imu_missing=0,imu_read_errors=0,pi_sent_ns=t,camera_error=None,camera=dict(frame_id=i,frame_extracted_ns=t-10_000_000,width=640,height=480),imu=rows)
                    raw=json.dumps(m).encode()
                    try:c.sendall(struct.pack('!II',len(raw),len(jpeg))+raw+jpeg)
                    except OSError:break
                    time.sleep(.02)
        th=threading.Thread(target=serve);th.start()
        def observe(m,jpg,received,count,frames):
            seen.append((count,frames));
            if frames==3:stop.set()
        j=record(seconds=40,host='127.0.0.1',port=port,root=tmp,calibration=Path(__file__).with_name('visionx_calibration.json'),on_start=started.append,on_packet=observe,stop_event=stop,verbose=False)
        th.join();s=json.loads((j/'summary.json').read_text());assert s['status']=='interrupted' and s['imu_samples']==150 and s['camera_frames']==3 and s['screening']=='RECHECK' and len(started)==1 and seen==[(50,1),(100,2),(150,3)]
        assert len(list((j/'images').glob('*.jpg')))==3
        print('PASS: simulated protocol, live packet hooks, stop and preserve partial raw data')
if __name__=='__main__':run()
