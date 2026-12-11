#pragma once
#include "FreeRTOS.h"
static inline void vTaskDelay(TickType_t ticks) { (void)ticks; }
static inline uint32_t ulTaskNotifyTake(int clear, TickType_t wait) { (void)clear; (void)wait; return 0; }
