#ifndef COMM_PROTOCOL_H
#define COMM_PROTOCOL_H

#include <stdbool.h>
#include <stdint.h>

#define COMM_PROTOCOL_SOF1 0xAAU
#define COMM_PROTOCOL_SOF2 0x55U
#define COMM_PROTOCOL_MAX_PAYLOAD 64U
#define CMD_SET_PAN_TILT_TARGET 0x10U
#define CMD_BMS_TELEMETRY_REPORT 0x20U
#define CMD_HEARTBEAT 0x30U

#if defined(__GNUC__)
#define COMM_PACKED __attribute__((packed))
#else
#define COMM_PACKED
#pragma pack(push, 1)
#endif

typedef struct COMM_PACKED {
    float pan_deg;
    float tilt_deg;
    float max_vel;
} CmdSetPanTiltTarget;

typedef struct COMM_PACKED {
    uint16_t cell1_mv;
    uint16_t cell2_mv;
    int16_t current_ma;
    uint8_t soc_percent;
    uint8_t status_flags;
} CmdBmsTelemetryReport;

typedef struct COMM_PACKED {
    uint32_t uptime_ms;
    uint8_t system_state;
} CmdHeartbeat;

#if !defined(__GNUC__)
#pragma pack(pop)
#endif

typedef enum {
    STATE_WAIT_SOF1 = 0,
    STATE_WAIT_SOF2,
    STATE_CMD,
    STATE_LEN,
    STATE_PAYLOAD,
    STATE_CRC
} CommParserState;

typedef struct {
    uint8_t command_id;
    uint8_t payload_length;
    uint8_t payload[COMM_PROTOCOL_MAX_PAYLOAD];
} CommPacket;

typedef struct {
    CommParserState state;
    uint8_t command_id;
    uint8_t payload_length;
    uint8_t payload_index;
    uint8_t payload[COMM_PROTOCOL_MAX_PAYLOAD];
    uint8_t crc_low;
    uint8_t crc_bytes_received;
    uint16_t crc;
    uint32_t valid_packet_count;
    uint32_t crc_error_count;
    uint32_t framing_error_count;
} CommParser;

void CommParser_Init(CommParser *parser);
bool CommParser_Feed(CommParser *parser, uint8_t byte, CommPacket *packet);
uint16_t CommProtocol_Crc16Ccitt(const uint8_t *data, uint16_t length);
uint16_t CommProtocol_Encode(uint8_t command_id, const uint8_t *payload,
                             uint8_t payload_length, uint8_t *output,
                             uint16_t output_capacity);

#endif
