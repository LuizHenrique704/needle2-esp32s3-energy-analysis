
#ifndef INA219_H
#define INA219_H

#include "esp_err.h"
#include "driver/i2c_master.h"

#define INA219_ADDRESS 0x40
#define INA219_SHUNT_OHMS 0.1f

typedef struct {
    float bus_voltage_v;
    float shunt_voltage_mv;
    float current_ma;
    float power_mw;
} ina219_measurement_t;

esp_err_t ina219_init(
    i2c_master_bus_handle_t bus
);

esp_err_t ina219_read(
    ina219_measurement_t *measurement
);

#endif
