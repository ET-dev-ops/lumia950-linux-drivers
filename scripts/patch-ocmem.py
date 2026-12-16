#!/usr/bin/env python3
# Lumia patches to the upstream OCMEM driver (drivers/soc/qcom/ocmem.c, Linux 7.3.8) for MSM8992.
# Usage: patch-ocmem.py path/to/ocmem.c   (edits it in place; each edit must match exactly once)
#
# 1. Register stride. Upstream puts the per-region power registers one byte apart: PSGSC_CTL(i) = 0x3c + i. The
#    vendor driver (bullhead ocmem_core.c, PSCGC_CTL_IDX(x) = x * 4) puts them 4 bytes apart. Region 1 and up is
#    then an unaligned 32-bit write to device memory: an alignment fault on arm64 (arm32 emulates it, so MSM8974
#    never showed it). The distro module has the same bug (update_ocmem: add w3, w2, #0x3c, w2 += 1).
# 2. MSM8992 layout, compatible "qcom,msm8992-ocmem": 4 regions of 2 x 128 KiB (vendor DT: 4 regions, 16 macros
#    of 64 KiB; 1 MiB at 0xfec00000). The stock probe already reports "4 ports, 3 regions, 16 macros, interleaved"
#    on every boot (MSM8974's 3 regions).
# 3. MSM8992 guards: no allocation unless the regions add up to the "mem" resource (1 MiB) with 16 macros, and
#    unless TrustZone's OCMEM lock is available (SCM service 0x0f command 1, registered in the Lumia TZ image). The
#    OCMEM MPUs belong to TrustZone there, so the driver's non-TZ path (REGION_MODE_CTL, GFX_MPU_START/END
#    writes) is never used.
# 4. Logging: HW version and profile, the lock's availability, the region power registers before and after the
#    allocation, and the lock result.
import sys

path = sys.argv[1]
src = open(path, encoding='utf-8').read()


def edit(old, new):
    global src
    n = src.count(old)
    if n != 1:
        raise SystemExit(f'patch-ocmem: expected 1 match, found {n}: {old[:70]!r}')
    src = src.replace(old, new)


edit('#define OCMEM_REG_PSGSC_CTL(i0)\t\t\t(0x0000003c + 0x1*(i0))\n',
     '/* Lumia: 4 bytes apart, as in the vendor driver (upstream had 0x1*(i0): unaligned writes on arm64) */\n'
     '#define OCMEM_REG_PSGSC_CTL(i0)\t\t\t(0x0000003c + 0x4*(i0))\n')

edit('struct ocmem_config {\n\tuint8_t num_regions;\n\tunsigned long macro_size;\n};\n',
     'struct ocmem_config {\n\tuint8_t num_regions;\n\tunsigned long macro_size;\n'
     '\tbool lumia_checks;\t/* Lumia: MSM8992 layout and TrustZone-lock checks */\n};\n')

edit('\tunsigned long active_allocations;\n};\n',
     '\tunsigned long active_allocations;\n'
     '\tbool lumia_unusable;\t/* Lumia: a check failed at probe, never allocate */\n};\n')


def psgsc(var):
    return (f'ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(0)), ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(1)),\n'
            f'\t\t\t ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(2)), ocmem_read(ocmem, OCMEM_REG_PSGSC_CTL(3))')


edit('\tif (size < OCMEM_MIN_ALLOC || !IS_ALIGNED(size, OCMEM_MIN_ALIGN))\n\t\treturn ERR_PTR(-EINVAL);\n',
     '\tif (size < OCMEM_MIN_ALLOC || !IS_ALIGNED(size, OCMEM_MIN_ALIGN))\n\t\treturn ERR_PTR(-EINVAL);\n'
     '\n\tif (ocmem->lumia_unusable) {\t/* Lumia */\n'
     '\t\tdev_err(ocmem->dev, "Lumia: OCMEM checks failed at probe: no allocation\\n");\n'
     '\t\treturn ERR_PTR(-ENODEV);\n\t}\n')

# 6. The SiP owner. qcom_scm_ocmem_lock() and qcom_scm_ocmem_unlock() (7.3.8 vmlinux: the qcom_scm_desc is
#    memset and .owner, at desc+0x60, is never set; qcom_scm_restore_sec_cfg() stores 2 there) send function id
#    0x00000f01/0x00000f02 on SMC-convention firmware: owner 0, "ARM architecture". The Lumia TZ dispatcher
#    (0x06d07890) looks the id up masked with 0x3f00ffff, finds nothing and answers -1, which Linux reports as
#    -EIO: GMEM tests 1 and 2. qcom_scm_ocmem_lock_available() builds the queried id with the SiP owner itself, so
#    it said "available". MSM8974 uses the legacy convention, where the owner does not exist, so upstream never
#    saw this. lumia_ocmem_scm() makes the call qcom_scm would make with the owner set, the way qcom_scm-smc.c
#    does it: SMC32 standard call 0x02000f0N, a1 = arginfo (n value arguments = n), a2.. = arguments, the QCOM a6
#    quirk, retried while TZ answers "interrupted" (1) or "busy" (-12). TZ's dispatcher answers status 0 when the
#    handler returned >= 0, else -2 with the handler's own error in a1 (lock handler 0x06d21358: -16 arguments,
#    -1 APU setup, -2 region mode, -18 overlap, -15 table full, -3 MPU setup).
edit('static void update_ocmem(struct ocmem *ocmem)\n',
     '/* Lumia: the SiP OCMEM call qcom_scm_ocmem_lock()/_unlock() should make (their .owner is 0); see patch-ocmem.py */\n'
     '#define LUMIA_SCM_INTERRUPTED\t1\n'
     '#define LUMIA_SCM_V2_EBUSY\t(-12)\n\n'
     'static int lumia_ocmem_scm(u32 cmd, u32 nargs, u32 a, u32 b, u32 c, u32 d, int *result)\n'
     '{\n'
     '\tconst unsigned long fid = ARM_SMCCC_CALL_VAL(ARM_SMCCC_STD_CALL, ARM_SMCCC_SMC_32,\n'
     '\t\t\t\t\t\t ARM_SMCCC_OWNER_SIP, (0x0f << 8) | cmd);\n'
     '\tstruct arm_smccc_quirk quirk = { .id = ARM_SMCCC_QUIRK_QCOM_A6 };\n'
     '\tstruct arm_smccc_res res;\n'
     '\tint busy = 0;\n\n'
     '\tdo {\n'
     '\t\tunsigned long a0 = fid;\n\n'
     '\t\tquirk.state.a6 = 0;\n'
     '\t\tdo {\n'
     '\t\t\tarm_smccc_smc_quirk(a0, nargs, a, b, c, d, quirk.state.a6, 0, &res, &quirk);\n'
     '\t\t\tif ((int)res.a0 == LUMIA_SCM_INTERRUPTED)\n'
     '\t\t\t\ta0 = res.a0;\n'
     '\t\t} while ((int)res.a0 == LUMIA_SCM_INTERRUPTED);\n'
     '\t\tif ((int)res.a0 != LUMIA_SCM_V2_EBUSY)\n'
     '\t\t\tbreak;\n'
     '\t\tmsleep(30);\n'
     '\t} while (++busy < 20);\n\n'
     '\t*result = (int)res.a1;\n'
     '\treturn (int)res.a0;\n'
     '}\n\n'
     'static void update_ocmem(struct ocmem *ocmem)\n')

edit('#include <linux/firmware/qcom/qcom_scm.h>\n',
     '#include <linux/firmware/qcom/qcom_scm.h>\n'
     '#include <linux/arm-smccc.h>\t/* Lumia */\n'
     '#include <linux/delay.h>\t/* Lumia */\n')

edit('\t\tret = qcom_scm_ocmem_lock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t  buf->offset, buf->len, WIDE_MODE);\n',
     '\t\tif (ocmem->config->lumia_checks) {\t/* Lumia: the SiP call (qcom_scm_ocmem_lock sends owner 0) */\n'
     '\t\t\tint tz = 0;\n\n'
     '\t\t\tret = lumia_ocmem_scm(1, 4, QCOM_SCM_OCMEM_GRAPHICS_ID, buf->offset, buf->len,\n'
     '\t\t\t\t\t      WIDE_MODE, &tz);\n'
     '\t\t\tdev_info(ocmem->dev, "Lumia: graphics %luK at offset 0x%lx: TrustZone SiP lock status %d, "\n'
     '\t\t\t\t "handler %d; region power 0x%04x 0x%04x 0x%04x 0x%04x\\n", buf->len / 1024,\n'
     '\t\t\t\t buf->offset, ret, tz, ' + psgsc('') + ');\n'
     '\t\t\tif (ret || tz)\n'
     '\t\t\t\tret = -EIO;\n'
     '\t\t} else {\n'
     '\t\t\tret = qcom_scm_ocmem_lock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t\t  buf->offset, buf->len, WIDE_MODE);\n'
     '\t\t}\n')

edit('\t\tret = qcom_scm_ocmem_unlock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t    buf->offset, buf->len);\n',
     '\t\tif (ocmem->config->lumia_checks) {\t/* Lumia: the SiP call (qcom_scm_ocmem_unlock sends owner 0) */\n'
     '\t\t\tint tz = 0;\n\n'
     '\t\t\tret = lumia_ocmem_scm(2, 3, QCOM_SCM_OCMEM_GRAPHICS_ID, buf->offset, buf->len, 0, &tz);\n'
     '\t\t\tdev_info(ocmem->dev, "Lumia: graphics unlock: TrustZone SiP status %d, handler %d\\n", ret, tz);\n'
     '\t\t\tif (ret || tz)\n'
     '\t\t\t\tret = -EIO;\n'
     '\t\t} else {\n'
     '\t\t\tret = qcom_scm_ocmem_unlock(QCOM_SCM_OCMEM_GRAPHICS_ID,\n'
     '\t\t\t\t\t\t    buf->offset, buf->len);\n'
     '\t\t}\n')

edit('\tdev_info(dev, "%u ports, %u regions, %u macros, %sinterleaved\\n",\n',
     '\tif (ocmem->config->lumia_checks)\t/* Lumia */\n'
     '\t\tdev_info(dev, "Lumia: OCMEM hardware %lu.%lu.%lu, profile 0x%08lx, TrustZone lock %savailable, "\n'
     '\t\t\t "region power 0x%04x 0x%04x 0x%04x 0x%04x\\n",\n'
     '\t\t\t OCMEM_HW_VERSION_MAJOR(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)),\n'
     '\t\t\t OCMEM_HW_VERSION_MINOR(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)),\n'
     '\t\t\t OCMEM_HW_VERSION_STEP(ocmem_read(ocmem, OCMEM_REG_HW_VERSION)), reg,\n'
     '\t\t\t qcom_scm_ocmem_lock_available() ? "" : "not ",\n'
     '\t\t\t ' + psgsc('') + ');\n'
     '\tdev_info(dev, "%u ports, %u regions, %u macros, %sinterleaved\\n",\n')

edit('\tplatform_set_drvdata(pdev, ocmem);\n\n\treturn 0;\n',
     '\t/* Lumia: MSM8992 checks; on failure the device stays bound (msm needs it) but never allocates */\n'
     '\tif (ocmem->config->lumia_checks) {\n'
     '\t\tunsigned long total = 0;\n\n'
     '\t\tfor (i = 0; i < ocmem->config->num_regions; i++)\n'
     '\t\t\ttotal += ocmem->regions[i].region_size;\n'
     '\t\tif (total != resource_size(ocmem->memory) || ocmem->num_macros != 16) {\n'
     '\t\t\tdev_err(dev, "Lumia: unexpected layout: regions add up to %luK, OCMEM is %lluK, %u macros (16 expected)\\n",\n'
     '\t\t\t\ttotal / 1024, (unsigned long long)resource_size(ocmem->memory) / 1024, ocmem->num_macros);\n'
     '\t\t\tocmem->lumia_unusable = true;\n'
     '\t\t} else if (!qcom_scm_ocmem_lock_available()) {\n'
     '\t\t\tdev_err(dev, "Lumia: no TrustZone OCMEM lock: the MPUs belong to TrustZone, no allocation\\n");\n'
     '\t\t\tocmem->lumia_unusable = true;\n'
     '\t\t} else {\n'
     '\t\t\tdev_info(dev, "Lumia: %u regions of %luK = %luK: layout as expected\\n",\n'
     '\t\t\t\t ocmem->config->num_regions, ocmem->regions[0].region_size / 1024, total / 1024);\n'
     '\t\t}\n'
     '\t}\n\n'
     '\tplatform_set_drvdata(pdev, ocmem);\n\n\treturn 0;\n')

# 5. The vendor allocation order (bullhead ocmem_sched.c process_allocate): restore_sec_cfg(5, 0), the TrustZone
#    lock, and only then the macros on. Upstream powers the macros first and never repeats restore_sec_cfg. GMEM
#    test 1 (2026-12-15) got lock = -EIO (TZ status -1). In the Lumia TZ, restore_sec_cfg(5) and the lock's first
#    step are the same function (0x06d212c0: if the MMSS_OCMEM_APU XPU is not enabled, set it up and reset TZ's
#    OCMEM lock table; -1 when that setup fails). Logging restore_sec_cfg(5) at probe and right before the lock tells
#    that step apart from the lock's later checks.
edit('\t\tret = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n\t\tif (ret) {\n',
     '\t\tret = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n'
     '\t\tif (ocmem->config->lumia_checks)\t/* Lumia */\n'
     '\t\t\tdev_info(dev, "Lumia: TrustZone restore_sec_cfg(5, 0) at probe = %d\\n", ret);\n'
     '\t\tif (ret) {\n')

edit('\tif (qcom_scm_restore_sec_cfg_available()) {\n\t\tdev_dbg(dev, "configuring scm\\n");\n',
     '\tif (ocmem->config->lumia_checks && !qcom_scm_restore_sec_cfg_available())\t/* Lumia */\n'
     '\t\tdev_info(dev, "Lumia: TrustZone restore_sec_cfg is not available\\n");\n'
     '\tif (qcom_scm_restore_sec_cfg_available()) {\n\t\tdev_dbg(dev, "configuring scm\\n");\n')

edit('\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n\n\tif (qcom_scm_ocmem_lock_available()) {\n',
     '\tif (!ocmem->config->lumia_checks) {\n'
     '\t\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n'
     '\t} else if (qcom_scm_restore_sec_cfg_available()) {\n'
     '\t\t/* Lumia: vendor order: restore_sec_cfg(5, 0), the lock, then the macros on (below) */\n'
     '\t\tint sec = qcom_scm_restore_sec_cfg(QCOM_SCM_OCMEM_DEV_ID, 0);\n\n'
     '\t\tdev_info(ocmem->dev, "Lumia: TrustZone restore_sec_cfg(5, 0) before the lock = %d\\n", sec);\n'
     '\t}\n\n'
     '\tif (qcom_scm_ocmem_lock_available()) {\n')

edit('\tdev_dbg(ocmem->dev, "using %ldK of OCMEM at 0x%08lx for client %d\\n",\n',
     '\tif (ocmem->config->lumia_checks) {\t/* Lumia: macros on once TrustZone has locked the range */\n'
     '\t\tupdate_range(ocmem, buf, CORE_ON, WIDE_MODE);\n'
     '\t\tdev_info(ocmem->dev, "Lumia: graphics %luK locked, macros on: region power 0x%04x 0x%04x 0x%04x 0x%04x\\n",\n'
     '\t\t\t buf->len / 1024, ' + psgsc('') + ');\n'
     '\t}\n\n'
     '\tdev_dbg(ocmem->dev, "using %ldK of OCMEM at 0x%08lx for client %d\\n",\n')

edit('static const struct of_device_id ocmem_of_match[] = {\n',
     'static const struct ocmem_config ocmem_8992_config = {\t/* Lumia */\n'
     '\t.num_regions = 4,\n\t.macro_size = SZ_128K,\n\t.lumia_checks = true,\n};\n\n'
     'static const struct of_device_id ocmem_of_match[] = {\n'
     '\t{ .compatible = "qcom,msm8992-ocmem", .data = &ocmem_8992_config },\t/* Lumia */\n')

open(path, 'w', encoding='utf-8').write(src)
print('patch-ocmem: 16 edits applied')
