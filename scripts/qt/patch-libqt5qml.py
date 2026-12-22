#!/usr/bin/env python3
"""Patch a copy of Manjaro ARM's libQt5Qml.so.5.15.8 (qt5-declarative 5.15.8+kde+r24-2) so that Qt's QML JIT no longer
leaves garbage in a JavaScript frame's accumulator slot. Usage: patch-libqt5qml.py FILE (the copy is patched in place).

The crash (plasmashell, ~2 of 3 boots since 2026-12-20, ~1 s after it loads; user: "lets fix the javascript problem
Qt"): SIGSEGV in QV4::MemoryManager::collectFromJSStack (libQt5Qml + 0xb0d84, called from collectRoots), fault
address 0x100. Read from the kept crash dumps (all 14 are this one crash; in 11 the dump names a worker thread, which
only caught the re-sent signal, while the main thread holds the original fault):
- The garbage collector marks every slot of the JS stack whose value has its top 15 bits clear as a heap pointer. The
  slot at jsStackBase + 257 held the raw number 0x3f (63), so it read the mark bitmap of a "chunk" at address 0.
- That slot is the accumulator slot of the running JS frame (CallData::accumulator): a QML binding, compiled by the
  baseline JIT, was reading a property (LoadQmlContextPropertyLookup -> QObjectWrapper -> newString), and the string
  allocation started a garbage collection. Same slot, same value and same JIT code offset in both dumps read.
- The JIT code of that function starts with CreateCallContext: it calls Runtime::PushCallContext::call with no
  save/reload of the accumulator, and the next instruction (ConvertThisToObject) saves the accumulator register to
  the frame. On ARM64 Qt keeps the accumulator in x9, which C functions may change; PushCallContext::call returned
  with x9 = 0x3f, and that went into the frame slot.
- Qt fixed this upstream: QTBUG-111935, "JIT: Add missing {STORE|LOAD}_ACC() to CreateCallContext" (qtdeclarative
  commit 15ec024152a1, 2023-03-15, picked to the 5.15 branch as 3bd18f41cfb0): "We cannot assume anything about the
  accumulator register after calling PushCallContext::call()". It came after the 5.15.8 tag and after the KDE patch
  collection this package was built from (r24, January 2023), so the image's library does not have it.

The fix here, in the library instead of the JIT generator: PushCallContext::call returns with x9 = 0, which is the
encoded value `undefined` (Encode::undefined() == 0). CreateCallContext is the first instruction of a function, where
the accumulator holds the `undefined` the frame was set up with (CppStackFrame::setupJSFrame stores
Encode::undefined(); the JIT prologue loads it from the frame), so this gives the same result as Qt's save/reload.
x9 is a scratch register in the C calling convention, so no other caller of PushCallContext::call (the interpreter)
can depend on it.

The function is rewritten in place, same size (12 instructions, 0x1efa80-0x1efaaf); only words 0x1efa90-0x1efaa7
change. Before:
    stp x29,x30,[sp,#-32]! ; adrp x1 ; ldr x1,[x1,#2280] ; mov x29,sp
    str x19,[sp,#16] ; mov x19,x0 ; blr x1 ; ldr x1,[x19,#32] ; ldr x19,[sp,#16] ; str x0,[x1,#8]
    ldp x29,x30,[sp],#32 ; ret
After (the frame pointer argument is kept on the stack instead of in x19, which frees one instruction):
    stp x29,x30,[sp,#-32]! ; adrp x1 ; ldr x1,[x1,#2280] ; mov x29,sp
    stp x19,x0,[sp,#16] ; blr x1 ; ldr x1,[sp,#24] ; ldr x1,[x1,#32] ; str x0,[x1,#8] ; mov x9,#0
    ldp x29,x30,[sp],#32 ; ret
The unwind table (.eh_frame) still holds: x19 is saved at CFA-16 from 0x1efa94 on, as before, and is no longer
changed. Encodings made with aarch64-linux-gnu-as. The text segment is mapped at file offset 0 = address 0, so file
offsets are the addresses above.
"""
import hashlib, struct, sys

SIZE = 5130976
SHA256 = '3c17beb28d13388076bdabcb43ce3d0a86353ba0927cc321d0f97232892b3935'
FUNC = 0x1efa80     # QV4::Runtime::PushCallContext::call(QV4::CppStackFrame*)
BEFORE = [0xa9be7bfd, 0x90001821, 0xf9447421, 0x910003fd,
          0xf9000bf3, 0xaa0003f3, 0xd63f0020, 0xf9401261,
          0xf9400bf3, 0xf9000420, 0xa8c27bfd, 0xd65f03c0]
AFTER = [0xa9be7bfd, 0x90001821, 0xf9447421, 0x910003fd,
         0xa90103f3, 0xd63f0020, 0xf9400fe1, 0xf9401021,
         0xf9000420, 0xd2800009, 0xa8c27bfd, 0xd65f03c0]


def main(path):
    data = bytearray(open(path, 'rb').read())
    words = list(struct.unpack_from('<12I', data, FUNC))
    if words == AFTER:
        print('already patched: %s' % path)
        return 0
    if len(data) != SIZE or hashlib.sha256(data).hexdigest() != SHA256:
        print('not the expected libQt5Qml.so.5.15.8 (size %d, sha256 %s): not patched' % (
            len(data), hashlib.sha256(data).hexdigest()), file=sys.stderr)
        return 1
    if words != BEFORE:
        print('unexpected code at 0x%x: not patched' % FUNC, file=sys.stderr)
        return 1
    struct.pack_into('<12I', data, FUNC, *AFTER)
    changed = sum(1 for a, b in zip(BEFORE, AFTER) if a != b)
    open(path, 'wb').write(data)
    print('patched %s: PushCallContext::call returns x9 = 0 (%d words at 0x%x); sha256 %s' % (
        path, changed, FUNC, hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
