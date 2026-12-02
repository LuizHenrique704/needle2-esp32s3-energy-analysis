
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "driver/i2c_master.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "esp_err.h"

#include "ina219.h"

#define I2C_SDA_GPIO 21
#define I2C_SCL_GPIO 22

#define SAMPLE_RATE_HZ 100
#define SAMPLE_INTERVAL_MS (1000 / SAMPLE_RATE_HZ)

static const char *TAG = "ENERGY_MONITOR";

void app_main(void)
{
    ESP_LOGI(TAG, "PT-03 - Energy Monitor");

    i2c_master_bus_config_t bus_config = {
        .i2c_port = I2C_NUM_0,
        .sda_io_num = I2C_SDA_GPIO,
        .scl_io_num = I2C_SCL_GPIO,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true
    };

    i2c_master_bus_handle_t bus;

    ESP_ERROR_CHECK(
        i2c_new_master_bus(&bus_config, &bus)
    );

    ESP_ERROR_CHECK(ina219_init(bus));

    vTaskDelay(pdMS_TO_TICKS(100));

    ESP_LOGI(TAG, "INA219 initialized");
    ESP_LOGI(TAG, "Sampling target: %d Hz",
             SAMPLE_RATE_HZ);

    printf(
        "sample_id,timestamp_us,"
        "bus_voltage_v,shunt_voltage_mv,"
        "current_ma,power_mw\n"
    );

    uint32_t sample_id = 0;

    TickType_t last_wake = xTaskGetTickCount();

    const TickType_t period =
        pdMS_TO_TICKS(SAMPLE_INTERVAL_MS);

    while (1) {

        ina219_measurement_t measurement;

        sample_id++;

        int64_t start_us = esp_timer_get_time();

        esp_err_t ret = ina219_read(&measurement);

        int64_t end_us = esp_timer_get_time();

        int64_t timestamp_us =
            start_us + (end_us - start_us) / 2;

        if (ret == ESP_OK) {

            printf(
                "%" PRIu32 ",%" PRId64
                ",%.3f,%.3f,%.3f,%.3f\n",
                sample_id,
                timestamp_us,
                measurement.bus_voltage_v,
                measurement.shunt_voltage_mv,
                measurement.current_ma,
                measurement.power_mw
            );

        } else {

            printf(
                "ERR,%" PRIu32 ",%" PRId64 ",%s\n",
                sample_id,
                timestamp_us,
                esp_err_to_name(ret)
            );
        }

        fflush(stdout);

        if (xTaskDelayUntil(&last_wake, period)
            == pdFALSE) {
            last_wake = xTaskGetTickCount();
        }
    }
}
