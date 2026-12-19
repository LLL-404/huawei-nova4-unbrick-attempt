# -*- coding: utf-8 -*-
"""生成作者/厂商/型号/拼音/弱口令 定制字典，合并去重写出。"""
import os, itertools

OUT = r"D:\G\github\实用工具\huawei-usb-com1\win7_vm\plan\k970unlock\unzip_970\dict"

bases = [
    # 厂商/工具/品牌
    "mrt", "mrtkey", "mrthw", "mrthwtool", "hwtool", "hwtools", "hwflash", "hwflasher",
    "mrt dongle", "mrtsoftware", "mrt software", "mrtdongle", "mrt260", "mrt535", "mrt552",
    "magelangflasher", "pisangrebus", "zuber", "zubermobile", "coco56", "coco", "hunter",
    "hunter2022", "lieren", "weixiu", "dashi", "pipi", "shuaaji", "gongju", "jishu",
    "anzhuo", "hongmi", "rongyao", "oppo", "vivo", "huawei", "xiaomi", "hisi", "hisilicon",
    "kirin", "kirin970", "kirin960", "nova4", "vce", "vtr", "vky", "p20", "p20pro", "clt",
    "alp", "bac", "bla", "duk", "fdr", "was", "nxt", "oem", "frp", "qc", "qualcomm",
    "xloader", "uce", "fastboot", "sec_usb", "bootloader", "unlock", "dongle", "software",
    "welcome", "system", "china", "admin", "root", "master", "default", "test", "pass",
    "login", "register", "serial", "key", "secret", "token", "license", "huaweihisi",
    "huawei_hisi", "hisi970", "hisi960", "hisi710", "hisik3v2", "2022", "202202", "202203",
    "202209", "202212", "52pojie", "pojie", "mrtkey970", "hisi970v2",
    # 常见弱口令词根
    "abc", "aaa", "qwe", "zxc", "asd", "qaz", "wsx", "edc", "pass", "love", "god", "sex",
    "money", "sunshine", "princess", "shadow", "superman", "starwars", "football", "baseball",
    "jordan", "hunter2", "hello", "trustno1", "whatever", "dragon", "monkey", "letmein",
    "mustang", "shadow1", "sunshine1", "abc123", "a123456", "aa123456", "1qaz2wsx",
    "qwerty", "iloveyou", "woaini", "woaini1314", "woaini520", "aini1314",
]

# 追加尾巴
suffixes = ["", "1", "12", "123", "1234", "12345", "123456", "0", "00", "000", "111",
            "666", "888", "999", "520", "1314", "2022", "!", "!!", "@", "#", "123!",
            "123456789", "987654321", "123123", "112233", "123321", "5201314", "5211314",
            "520520", "1314520", "1314521", "147258", "258369", "369258", "159357", "357159"]

def variants(w):
    yield w
    yield w.capitalize()
    yield w.upper()
    yield w + "@123"

out = set()
for b in bases:
    b = b.strip().lower()
    if not b:
        continue
    for v in variants(b):
        for s in suffixes:
            out.add(v + s)

# 纯数字常见组合
digit_words = [
    "000000", "111111", "222222", "333333", "666666", "888888", "999999", "00000000",
    "11111111", "66666666", "88888888", "123123123", "11223344", "123321123", "123456789",
    "987654321", "456789", "987654", "654321", "147258369", "258369147", "159753456",
    "951753", "753951", "357159", "963741", "741963", "147369", "258456", "369147",
    "12345678", "1234567890", "1122334455", "12121212", "13131313", "14141414",
]
out.update(digit_words)

# 键盘序
keyboard = [
    "qazwsx", "qaz123", "wsx123", "edc123", "rfvtgb", "1q2w3e4r", "1qaz2wsx", "q1w2e3r4",
    "zxcvbnm", "qwertyui", "asdfgh", "zxcvbn", "1q2w3e", "qweasd", "zxc123", "asd123",
    "z1x2c3", "qwe123", "qwerty123", "abc12345", "a12345678", "aa12345678", "123456abc",
]
out.update(keyboard)

# 写入
os.makedirs(OUT, exist_ok=True)
path = os.path.join(OUT, "custom.txt")
with open(path, "w", encoding="utf-8") as f:
    for w in sorted(out):
        f.write(w + "\n")
print(f"custom.txt: {len(out)} 词 -> {path}")
