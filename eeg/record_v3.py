import asyncio, csv, time
from bleak import BleakScanner, BleakClient

UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
buf = bytearray()
poor = 200
rows = None
total = 0

def on_data(_, data):
    global poor, total
    total += len(data)
    buf.extend(data)
    while len(buf) >= 4:
        if buf[0] != 0xAA or buf[1] != 0xAA or buf[2] >= 170:
            del buf[0]
            continue
        n = buf[2]
        if len(buf) < n + 4:
            break
        d = bytes(buf[3:3+n])
        if (~sum(d) & 0xFF) != buf[3+n]:
            del buf[0]
            continue
        del buf[:n+4]
        i = 0
        while i < len(d):
            code = d[i]; i += 1
            length = 1
            if code >= 0x80:
                length = d[i]; i += 1
            value = d[i:i+length]; i += length
            if code == 0x02:
                poor = value[0]
            elif code == 0x80 and rows is not None:
                rows.append((time.time(), int.from_bytes(value, "big", signed=True), poor))

async def ask(text):
    return (await asyncio.to_thread(input, text)).strip()

async def record(seconds):
    global rows
    rows = []
    await asyncio.sleep(seconds)
    result, rows = rows, None
    return result

async def main():
    subject = await ask("หมายเลขผู้ทดลอง (1 หรือ 2): ")
    labels = ["positive", "negative"] * 5
    print("กำลังค้นหา JDY-18 ...")
    dev = await BleakScanner.find_device_by_name("JDY-18", timeout=15)
    if not dev:
        print("ไม่เจอ JDY-18")
        return
    async with BleakClient(dev) as client:
        await client.start_notify(UUID, on_data)
        print("เช็กข้อมูล 5 วินาที ...")
        test = await record(5)
        print(f"ได้ {total} bytes, {len(test)} ตัวอย่าง, poor_signal={poor}")
        if len(test) < 1000:
            print("ข้อมูลไม่เข้า: ปิดเปิดโมดูลแล้วรันใหม่")
            return
        path = f"subject{subject}.csv"
        done = 0
        try:
            with open(path, newline="") as old:
                done = max((int(r["trial"]) for r in csv.DictReader(old)), default=0)
        except FileNotFoundError:
            pass
        print(f"มีข้อมูลแล้ว {done} รอบ")
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if f.tell() == 0:
                w.writerow(["time", "raw", "poor_signal", "trial", "phase", "label", "felt"])
            for k, label in enumerate(labels[done:], done + 1):
                await ask(f"\nรอบ {k}/10 (poor_signal={poor}) กด Enter เพื่อเริ่ม")
                print("มองจอเปล่านิ่ง ๆ 30 วินาที")
                base = await record(30)
                await ask(f"\aเตรียมคลิป {label} ในมือถือ กด Enter พร้อมกดเล่น")
                print("กำลังบันทึก 60 วินาที")
                data = await record(60)
                if not client.is_connected:
                    print("Bluetooth หลุด: ปิดเปิดโมดูลแล้วรันใหม่ จะทำต่อจากรอบนี้")
                    return
                felt = await ask("\aหยุดคลิป รู้สึก บวก(p) หรือ ลบ(n): ")
                for phase, part in (("rest", base), ("clip", data)):
                    for r in part:
                        w.writerow([*r, k, phase, label, felt])
                f.flush()
                bad = sum(r[2] > 0 for r in data) / max(len(data), 1)
                print(f"ได้ {len(data)} ตัวอย่าง, สัญญาณไม่ดี {bad:.0%}")

asyncio.run(main())
