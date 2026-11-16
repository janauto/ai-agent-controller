#pragma once
#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
/* 模拟器：任务看门狗不计时 */
static inline esp_err_t esp_task_wdt_add(TaskHandle_t t) { (void)t; return ESP_OK; }
static inline esp_err_t esp_task_wdt_reset(void) { return ESP_OK; }
