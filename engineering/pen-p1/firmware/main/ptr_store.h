#pragma once
#include <stdbool.h>
#include "pointer.h"
#include "tip.h"
/* 指向参数存 NVS（命名空间 pen，键 ptr，16 字节线格式）。读取失败返回 false，不擦除。 */
bool ptr_store_load(ak_pointer_cfg *cfg);
bool ptr_store_save(const uint8_t wire[AK_POINTER_WIRE_SIZE]);
/* 笔尖压感配置（同一命名空间，键 tip，8 字节，编码见 tip.h）。读取失败或内容非法返回 false */
bool tip_store_load(ak_tip_cfg *cfg);
bool tip_store_save(const ak_tip_cfg *cfg);
