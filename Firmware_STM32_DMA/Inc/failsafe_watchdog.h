#ifndef FAILSAFE_WATCHDOG_H
#define FAILSAFE_WATCHDOG_H

#include "stm32_hal_port.h"
#include "comm_protocol.h"
#include <stdbool.h>
#include <stdint.h>

#define FAILSAFE_TIMEOUT_MS 200U

typedef struct {
    IWDG_HandleTypeDef *watchdog;
    uint32_t last_valid_motion_or_heartbeat_ms;
    bool safe_state_active;
} FailsafeWatchdog;

void FailsafeWatchdog_Init(FailsafeWatchdog *context, IWDG_HandleTypeDef *watchdog,
                           uint32_t now_ms);
void FailsafeWatchdog_OnValidSafetyPacket(FailsafeWatchdog *context,
                                          uint32_t now_ms);
void FailsafeWatchdog_ProcessPacket(FailsafeWatchdog *context,
                                   const CommPacket *packet, uint32_t now_ms);
void FailsafeWatchdog_Refresh(FailsafeWatchdog *context);
void FailsafeWatchdog_Poll(FailsafeWatchdog *context, uint32_t now_ms);
void System_EnterSafeState(void);

#endif
