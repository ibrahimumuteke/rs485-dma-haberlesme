#include "failsafe_watchdog.h"

void FailsafeWatchdog_Init(FailsafeWatchdog *context, IWDG_HandleTypeDef *watchdog,
                           uint32_t now_ms)
{
    if (context == NULL) return;
    context->watchdog = watchdog;
    context->last_valid_motion_or_heartbeat_ms = now_ms;
    context->safe_state_active = false;
}

void FailsafeWatchdog_OnValidSafetyPacket(FailsafeWatchdog *context,
                                          uint32_t now_ms)
{
    if (context != NULL) {
        context->last_valid_motion_or_heartbeat_ms = now_ms;
    }
}

void FailsafeWatchdog_ProcessPacket(FailsafeWatchdog *context,
                                   const CommPacket *packet, uint32_t now_ms)
{
    if ((context == NULL) || (packet == NULL)) return;
    if (((packet->command_id == CMD_HEARTBEAT) &&
         (packet->payload_length == sizeof(CmdHeartbeat))) ||
        ((packet->command_id == CMD_SET_PAN_TILT_TARGET) &&
         (packet->payload_length == sizeof(CmdSetPanTiltTarget)))) {
        FailsafeWatchdog_OnValidSafetyPacket(context, now_ms);
    }
}

void FailsafeWatchdog_Refresh(FailsafeWatchdog *context)
{
    if ((context != NULL) && (context->watchdog != NULL) && !context->safe_state_active) {
        (void)HAL_IWDG_Refresh(context->watchdog);
    }
}

void FailsafeWatchdog_Poll(FailsafeWatchdog *context, uint32_t now_ms)
{
    if ((context != NULL) && !context->safe_state_active &&
        ((uint32_t)(now_ms - context->last_valid_motion_or_heartbeat_ms) >=
         FAILSAFE_TIMEOUT_MS)) {
        context->safe_state_active = true;
        System_EnterSafeState();
    }
}

__weak void System_EnterSafeState(void)
{
    /* Kart özelindeki güçlü uygulama sürücü enable pinlerini kapatıp güvenli durumu kilitlemelidir. */
    HAL_NVIC_SystemReset();
    for (;;) {
        __NOP();
    }
}
