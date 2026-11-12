set(srcs "app_main.c" "bringup.c" "link_app.c" "usb_link.c" "ptr_store.c" "audio_svc.c" "pen_svc.c" "tip_svc.c")
# 无线档的源码只在该档位编译：其余档位不开蓝牙，NimBLE 头文件不在包含路径里
if(CONFIG_PEN_PROFILE_BLE)
    list(APPEND srcs "ble_app.c" "ble_hid.c")
endif()
idf_component_register(SRCS ${srcs}
                       INCLUDE_DIRS "."
                       REQUIRES driver bsp_pen aikey_core imu_bmi270 esp_timer esp_hw_support app_update
                                esp_app_format nvs_flash esp_tinyusb esp_system soc bt esp_hid)
