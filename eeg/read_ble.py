import asyncio, csv, time
from bleak import BleakScanner, BleakClient

UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
buf = bytearray()
poor, count, total = 200, 0, 0
out = open("test.csv", "w", newline="")
w = csv.writer(out)
w.writerow(["time", "raw", "poor_signal"])

def on_data(_, data):
    global poor, count, total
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
            elif code == 0x80:
                raw = int.from_bytes(value, "big", signed=True)
                w.writerow([time.time(), raw, poor])
                count += 1

async def main():
    global count, total
    dev = await BleakScanner.find_device_by_name("JDY-18", timeout=15)
    if not dev:
        print("ไม่เจอ JDY-18")
        return
    async with BleakClient(dev) as client:
        print("เชื่อมต่อแล้ว")
        await client.start_notify(UUID, on_data)
        while client.is_connected:
            await asyncio.sleep(1)
            print(f"bytes/s = {total}, samples/s = {count}, poor_signal = {poor}")
            count, total = 0, 0

try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
finally:
    out.close()