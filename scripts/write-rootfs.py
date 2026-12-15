"""
Write Manjaro ARM ext4 rootfs to Lumia 950 Data partition.

Takes disk offline via diskpart, writes raw data with Win32 API,
then brings disk back online.

MUST RUN AS ADMINISTRATOR. Phone must be in Mass Storage Mode.
"""

import sys
import os
import time
import ctypes
import subprocess
import tempfile
from ctypes import wintypes

kernel32 = ctypes.windll.kernel32

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = -1
FILE_BEGIN = 0

MANJARO_IMG = r"H:\Manjaro-ARM-kde-plasma-generic-23.02.img"
PHYSICAL_DISK = r"\\.\PhysicalDrive2"
DISK_NUMBER = 2
EXT4_OFFSET_IN_IMG = 999424 * 512  # 511705088
DATA_PARTITION_OFFSET = 3128950784
DATA_PARTITION_SIZE = 28139568640
CHUNK_SIZE = 1048576  # 1 MB


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False


def run_diskpart(commands):
    script = "\n".join(commands) + "\n"
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    tmp.write(script)
    tmp.close()
    try:
        r = subprocess.run(
            ["diskpart", "/s", tmp.name],
            capture_output=True, text=True, timeout=30
        )
        print(f"  diskpart: {r.stdout.strip()}")
        if r.returncode != 0:
            print(f"  diskpart stderr: {r.stderr.strip()}")
        return r.returncode == 0
    finally:
        os.unlink(tmp.name)


def main():
    print("=" * 60)
    print("Manjaro ARM Rootfs Writer for Lumia 950")
    print("=" * 60)

    if not is_admin():
        print("\nERROR: Must run as Administrator!")
        sys.exit(1)

    if not os.path.exists(MANJARO_IMG):
        print(f"\nERROR: Image not found: {MANJARO_IMG}")
        sys.exit(1)

    img_size = os.path.getsize(MANJARO_IMG)
    ext4_size = img_size - EXT4_OFFSET_IN_IMG

    print(f"\nSource: {MANJARO_IMG}")
    print(f"  Ext4 offset: {EXT4_OFFSET_IN_IMG:,}")
    print(f"  Ext4 size: {ext4_size:,} bytes ({ext4_size / (1024**3):.2f} GB)")
    print(f"\nTarget: {PHYSICAL_DISK}, partition 38")
    print(f"  Offset: {DATA_PARTITION_OFFSET:,}")
    print(f"  Size: {DATA_PARTITION_SIZE:,} bytes ({DATA_PARTITION_SIZE / (1024**3):.2f} GB)")

    if ext4_size > DATA_PARTITION_SIZE or ext4_size <= 0:
        print("\nERROR: Size check failed!")
        sys.exit(1)

    if DATA_PARTITION_OFFSET < 3000000000:
        print("\nERROR: Offset safety check failed!")
        sys.exit(1)

    print(f"\nWill write {ext4_size / (1024**3):.2f} GB to partition 38.")
    print("This OVERWRITES the Data partition. F: and D: will go offline temporarily.")
    confirm = input("Type YES to proceed: ")
    if confirm.strip() != "YES":
        print("Aborted.")
        sys.exit(0)

    # Step 1: Take disk offline so Windows releases all volume locks
    print("\n[1/4] Taking disk offline via diskpart...")
    if not run_diskpart([f"select disk {DISK_NUMBER}", "offline disk"]):
        print("  WARNING: diskpart offline may have failed, trying write anyway...")

    # Step 2: Open source and target
    print("\n[2/4] Opening files...")
    src = open(MANJARO_IMG, "rb")
    src.seek(EXT4_OFFSET_IN_IMG)

    h = kernel32.CreateFileW(
        PHYSICAL_DISK,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None, OPEN_EXISTING, 0, None
    )
    if h == INVALID_HANDLE_VALUE or h == ctypes.c_void_p(-1).value:
        err = kernel32.GetLastError()
        print(f"  ERROR: Cannot open disk (Win32 error {err})")
        src.close()
        run_diskpart([f"select disk {DISK_NUMBER}", "online disk"])
        sys.exit(1)

    li = ctypes.c_longlong(DATA_PARTITION_OFFSET)
    if not kernel32.SetFilePointerEx(h, li, None, FILE_BEGIN):
        err = kernel32.GetLastError()
        print(f"  ERROR: Seek failed (Win32 error {err})")
        kernel32.CloseHandle(h)
        src.close()
        run_diskpart([f"select disk {DISK_NUMBER}", "online disk"])
        sys.exit(1)

    print(f"  Disk open, seeked to {DATA_PARTITION_OFFSET:,}")

    # Step 3: Write
    total_chunks = (ext4_size + CHUNK_SIZE - 1) // CHUNK_SIZE
    total_written = 0
    start_time = time.time()

    print(f"\n[3/4] Writing {total_chunks} chunks...\n")

    try:
        for i in range(total_chunks):
            remaining = ext4_size - total_written
            read_size = min(CHUNK_SIZE, remaining)

            data = src.read(read_size)
            if not data:
                print(f"  WARNING: End of source at chunk {i}")
                break

            # Sector-align
            if len(data) % 512 != 0:
                data += b'\x00' * (512 - len(data) % 512)

            written = wintypes.DWORD(0)
            buf = (ctypes.c_char * len(data)).from_buffer_copy(data)
            ok = kernel32.WriteFile(h, buf, len(data), ctypes.byref(written), None)

            if not ok:
                err = kernel32.GetLastError()
                print(f"\n  ERROR at chunk {i}: Win32 error {err}")
                print(f"  Wrote {total_written:,} bytes before failure")
                break

            total_written += written.value

            if (i + 1) % 50 == 0 or i == total_chunks - 1:
                elapsed = time.time() - start_time
                speed = total_written / elapsed / (1024**2) if elapsed > 0 else 0
                pct = min(total_written / ext4_size * 100, 100)
                left = ext4_size - total_written
                eta = left / (speed * 1024**2) if speed > 0 else 0
                print(f"  [{pct:5.1f}%] {total_written / (1024**3):.2f} / "
                      f"{ext4_size / (1024**3):.2f} GB  "
                      f"({speed:.1f} MB/s, ETA {max(0, eta):.0f}s)")
    except Exception as e:
        print(f"\n  ERROR: {e}")
    finally:
        kernel32.CloseHandle(h)
        src.close()

    # Step 4: Bring disk back online
    print("\n[4/4] Bringing disk back online...")
    run_diskpart([f"select disk {DISK_NUMBER}", "online disk"])

    elapsed = time.time() - start_time
    speed = total_written / elapsed / (1024**2) if elapsed > 0 else 0

    if total_written >= ext4_size:
        print(f"\nSUCCESS! Wrote {total_written:,} bytes in {elapsed:.1f}s ({speed:.1f} MB/s)")
        print("\nAfter booting Manjaro, expand the filesystem:")
        print("  sudo resize2fs /dev/mmcblk0p38")
    else:
        print(f"\nINCOMPLETE: {total_written:,} / {ext4_size:,} bytes")
        sys.exit(1)


if __name__ == "__main__":
    main()
