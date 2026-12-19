import zipfile, time, sys
f = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program\data\HISI_970.zip"
zf = zipfile.ZipFile(f)
names = zf.namelist()
target = names[1]
def trypw(pw):
    try:
        zf.setpassword(pw.encode('utf-8','ignore'))
        d = zf.read(target)
        return True
    except Exception:
        return False
hits=[]
t0=time.time()
cnt=0
# 4-digit with zfill
for i in range(0,10000):
    pw=str(i).zfill(4); cnt+=1
    if trypw(pw): hits.append(pw); print("HIT", pw, flush=True)
print("4-digit done", time.time()-t0, flush=True)
# 6-digit
t1=time.time()
for i in range(0,1000000):
    pw=str(i).zfill(6); cnt+=1
    if trypw(pw): hits.append(pw); print("HIT", pw, flush=True)
    if i%200000==0: print("at",i, round(time.time()-t1,1), flush=True)
print("6-digit done", time.time()-t1, "hits", hits)
