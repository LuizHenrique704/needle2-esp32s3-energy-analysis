
#include "ina219.h"
#include <stdint.h>

#define REG_CONFIG        0x00
#define REG_SHUNT_VOLTAGE 0x01
#define REG_BUS_VOLTAGE   0x02

#define INA219_CONFIG     0x399F

static i2c_master_dev_handle_t device;

static esp_err_t write_register(
    uint8_t reg,
    uint16_t value
)
{
    uint8_t data[3] = {
        reg,
        (uint8_t)(value >> 8),
        (uint8_t)(value & 0xFF)
    };

    return i2c_master_transmit(
        device, data, sizeof(data), 20
    );
}

static esp_err_t read_register(
    uint8_t reg,
    uint16_t *value
)
{
    uint8_t data[2];

    esp_err_t ret = i2c_master_transmit_receive(
        device, &reg, 1, data, 2, 20
    );

    if (ret != ESP_OK) {
        return ret;
    }

    *value = ((uint16_t)data[0] << 8) | data[1];

    return ESP_OK;
}

esp_err_t ina219_init(
    i2c_master_bus_handle_t bus
)
{
    i2c_device_config_t config = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = INA219_ADDRESS,
        .scl_speed_hz = 100000
    };

    esp_err_t ret = i2c_master_bus_add_device(
        bus, &config, &device
    );

    if (ret != ESP_OK) {
        return ret;
    }

    return write_register(
        REG_CONFIG, INA219_CONFIG
    );
}

esp_err_t ina219_read(
    ina219_measurement_t *measurement
)
{
    uint16_t raw_bus;
    uint16_t raw_shunt;

    esp_err_t ret = read_register(
        REG_BUS_VOLTAGE, &raw_bus
    );

    if (ret != ESP_OK) {
        return ret;
    }

    ret = read_register(
        REG_SHUNT_VOLTAGE, &raw_shunt
    );

    if (ret != ESP_OK) {
        return ret;
    }

    measurement->bus_voltage_v =
        (raw_bus >> 3) * 0.004f;

    measurement->shunt_voltage_mv =
        (int16_t)raw_shunt * 0.01f;

    measurement->current_ma =
        measurement->shunt_voltage_mv /
        INA219_SHUNT_OHMS;

    measurement->power_mw =
        measurement->bus_voltage_v *
        measurement->current_ma;

    return ESP_OK;
}
