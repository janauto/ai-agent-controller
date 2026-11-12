idf_component_register(SRCS "bsp_pen.c" "bsp_i2c.c" "bsp_adc.c" "bsp_battery.c" "bsp_haptic.c" "bsp_led.c" "bsp_power.c"
                            "bsp_tip.c"
                       INCLUDE_DIRS "include"
                       REQUIRES driver esp_system esp_hw_support esp_psram spi_flash esp_timer esp_adc)
