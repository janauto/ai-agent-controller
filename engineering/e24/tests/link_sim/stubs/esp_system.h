#pragma once
typedef int esp_reset_reason_t;
void esp_restart(void);
esp_reset_reason_t esp_reset_reason(void);
