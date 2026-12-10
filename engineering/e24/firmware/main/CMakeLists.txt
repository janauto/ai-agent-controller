set(srcs "app_main.c" "bringup.c" "link_app.c" "usb_link.c" "ptr_store.c" "audio_svc.c")
if(CONFIG_E24_BLE)
    list(APPEND srcs "ble_link.c")
endif()
# bt：ESP-IDF 规定 REQUIRES 不能随配置变；BT 关闭时 bt 组件不编任何源文件，联调档不受影响
idf_component_register(SRCS ${srcs}
                       INCLUDE_DIRS "."
                       REQUIRES driver bsp_e24 aikey_core imu_bmi270 esp_timer esp_hw_support app_update
                                esp_app_format nvs_flash esp_tinyusb esp_system soc bt)
