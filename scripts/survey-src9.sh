#!/bin/bash
M=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
grep -n -E 'VARIANTS_MAX|define DSI_MAX' $M/dsi/dsi_cfg.h $M/dsi/dsi.h
grep -n -E '20nm' $M/dsi/phy/dsi_phy.c $M/dsi/phy/dsi_phy.h
grep -rn 'TRACE_INCLUDE_PATH' $M
grep -n -E 'cfg_handlers_v1\[\]|msm8x94_config \}' $M/disp/mdp5/mdp5_cfg.c
grep -n -E '^#include|MODULE_|module_init|subsys_initcall' /tmp/lumia-ksrc/extra/ubwc_config.c
ls /tmp/lumia-ksrc/linux-7.3.8/include/linux/soc/qcom/ | grep -i ubwc
