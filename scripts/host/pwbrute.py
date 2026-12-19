import zipfile, itertools, sys
f = r"D:\G\github\实用工具\huawei-usb-com1\tools\hunter2022\猎人华为单机破解版（一键启动增强版+扩展工具箱2022）\program\data\HISI_970.zip"
zf = zipfile.ZipFile(f)
names = zf.namelist()
print("names:", names)
cands = []
base = ["123","1234","12345","123456","1234567","12345678","123456789","000000","111111","666666","888888","88888888",
 "a123456","a12345678","qwe123","qwe123456","abc123","123abc","q123456","123qwe","admin","admin123","root",
 "hunter","Hunter","hunters","lieren","mrt","MRT","mrtkey","MRTKEY","mrt2022","mrt2019","dongle","huawei","HUAWEI",
 "hisi","hisi970","hisi_970","HISI","hisi_960","kirin","kirin970","kirin 970","970","960","hisilicon",
 "猎人","猎人华为","华为","华为线刷","华为了","线刷","猎人工具","猎人破解","猎人华为线刷","华为线刷工具",
 "www.mrt.com","mrt.com","hunanshi","hunanshi.com","www.hunanshi.com","mrtkey.com","www.mrtkey.com",
 "52pojie","52pojie.cn","www.52pojie.cn","吾爱破解","3ghacker","3g.sh","android","android123","android2019",
 "2019","2018","201902","201903","20190313","2019.3.13","2019.03.13","200000","liuan","lingan",
 "zhuaitu","souji","shuaji","shuajizhushou","rom","rom123","rom2019","mrt123","mrt123456","mrt888",
 "hwflasher","hw_flasher","flasher","flasher123","phone","mobile","test","test123","password","passw0rd",
 "woaini","woaini1314","5201314","1314520","7758521","7758258","584520","520520","a5201314",
 "123456a","123456.com","123456.","123456!","123456@","123456#","!@#$%^","qwerty","qwerty123","asdfgh",
 "1q2w3e4r","1qaz2wsx","zaq12wsx","q1w2e3r4","zxcvbnm","1","12","11","00","00.","admin888","admin666",
 "www.baidu.com","baidu","tencent","qq123456","qq123","111","222","333","444","555","777","999","666",
 "123123","112233","123321","147258","147258369","123321123","aa123456","aaa123","abc123456","a1234567",
 "hunter123","hunter2019","hunter2022","huawei123","huawei2019","huawei970","HUAWEI970","HW970","hw970",
 "VCE-AL00","vce","nova4","nova","NOVA4","venice","Venice","P20","honor","Honor","honor10","COL-AL10",
 "sec_usb_xloader","xloader","usb","usbcom","com1.0","usb com 1.0","USBSER","usbser","1234567890",
 "mrt_2019","MRT_2019","MRT2019","MRT2022","MRTKEY2019","key","key123","keygen","crack","cracked","pojie",
 "解压密码","密码123","mima123","nishuosha","woshishui","woaijia","jia","jia123"]
cands += base
for s in ["qq","QQ","vx","wx","tel","tb","xianyu"]:
    for d in ["123","123456","12345678","5201314","888"]:
        cands.append(s+d)
# pinyin-ish date & digit combos
for a in ["123","888","666","000","111","520","1314","7758"]:
    for b in ["123","888","666","000","111","520","1314","7758"]:
        cands.append(a+b)
cands += [str(i).zfill(4) for i in range(1000,10000)]
cands += [str(i) for i in range(100000,1000000)] if False else []
cands += [str(i) for i in range(100000,101000)]
cands = list(dict.fromkeys(cands))
print("candidates:", len(cands))
ok = None
for i,pw in enumerate(cands):
    try:
        zf.setpassword(pw.encode('utf-8', 'ignore'))
        data = zf.read(names[1])
        ok = pw
        print("FOUND:", pw, len(data)); break
    except Exception as e:
        if "Bad password" in str(e) or "password" in str(e).lower():
            continue
        else:
            print("other err", pw, e); break
if not ok:
    print("no hit in", len(cands))
