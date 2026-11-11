/* AI 笔 P1 入口：按 Kconfig 构建档位选择程序（见 engineering/pen-p1/README.md）。 */
#include "app.h"
#include "sdkconfig.h"

void app_main(void)
{
#if CONFIG_PEN_PROFILE_BRINGUP
    app_bringup();
#elif CONFIG_PEN_PROFILE_BLE
    app_ble();
#else
    app_link();
#endif
}
