#include "comm_protocol.h"
#include <stddef.h>

static void parser_reset(CommParser *parser)
{
    parser->state = STATE_WAIT_SOF1;
    parser->payload_length = 0U;
    parser->payload_index = 0U;
    parser->crc_bytes_received = 0U;
    parser->crc = 0xFFFFU;
}

static uint16_t crc_update(uint16_t crc, uint8_t byte)
{
    uint8_t bit;
    crc ^= (uint16_t)byte << 8;
    for (bit = 0U; bit < 8U; bit++) {
        crc = (crc & 0x8000U) ? (uint16_t)((crc << 1) ^ 0x1021U)
                              : (uint16_t)(crc << 1);
    }
    return crc;
}

uint16_t CommProtocol_Crc16Ccitt(const uint8_t *data, uint16_t length)
{
    uint16_t crc = 0xFFFFU;
    uint16_t index;
    if ((data == NULL) && (length != 0U)) {
        return 0U;
    }
    for (index = 0U; index < length; index++) {
        crc = crc_update(crc, data[index]);
    }
    return crc;
}

void CommParser_Init(CommParser *parser)
{
    if (parser != NULL) {
        parser->valid_packet_count = 0U;
        parser->crc_error_count = 0U;
        parser->framing_error_count = 0U;
        parser_reset(parser);
    }
}

bool CommParser_Feed(CommParser *parser, uint8_t byte, CommPacket *packet)
{
    if ((parser == NULL) || (packet == NULL)) {
        return false;
    }
    switch (parser->state) {
    case STATE_WAIT_SOF1:
        if (byte == COMM_PROTOCOL_SOF1) parser->state = STATE_WAIT_SOF2;
        break;
    case STATE_WAIT_SOF2:
        if (byte == COMM_PROTOCOL_SOF2) {
            parser->state = STATE_CMD;
            parser->crc = 0xFFFFU;
        } else if (byte != COMM_PROTOCOL_SOF1) {
            parser->state = STATE_WAIT_SOF1;
        }
        break;
    case STATE_CMD:
        parser->command_id = byte;
        parser->crc = crc_update(parser->crc, byte);
        parser->state = STATE_LEN;
        break;
    case STATE_LEN:
        parser->payload_length = byte;
        parser->payload_index = 0U;
        parser->crc = crc_update(parser->crc, byte);
        if ((byte > COMM_PROTOCOL_MAX_PAYLOAD) ||
            ((parser->command_id == CMD_SET_PAN_TILT_TARGET) &&
             (byte != sizeof(CmdSetPanTiltTarget))) ||
            ((parser->command_id == CMD_BMS_TELEMETRY_REPORT) &&
             (byte != sizeof(CmdBmsTelemetryReport))) ||
            ((parser->command_id == CMD_HEARTBEAT) && (byte != sizeof(CmdHeartbeat))) ||
            ((parser->command_id != CMD_SET_PAN_TILT_TARGET) &&
             (parser->command_id != CMD_BMS_TELEMETRY_REPORT) &&
             (parser->command_id != CMD_HEARTBEAT))) {
            parser->framing_error_count++;
            parser_reset(parser);
            if (byte == COMM_PROTOCOL_SOF1) parser->state = STATE_WAIT_SOF2;
        } else {
            parser->state = (byte == 0U) ? STATE_CRC : STATE_PAYLOAD;
        }
        break;
    case STATE_PAYLOAD:
        parser->payload[parser->payload_index++] = byte;
        parser->crc = crc_update(parser->crc, byte);
        if (parser->payload_index == parser->payload_length) parser->state = STATE_CRC;
        break;
    case STATE_CRC:
        if (parser->crc_bytes_received == 0U) {
            parser->crc_low = byte;
            parser->crc_bytes_received = 1U;
            break;
        }
        if ((((uint16_t)byte << 8) | parser->crc_low) == parser->crc) {
            packet->command_id = parser->command_id;
            packet->payload_length = parser->payload_length;
            for (uint8_t index = 0U; index < parser->payload_length; index++) {
                packet->payload[index] = parser->payload[index];
            }
            parser->valid_packet_count++;
            parser_reset(parser);
            return true;
        }
        parser->crc_error_count++;
        parser_reset(parser);
        if (byte == COMM_PROTOCOL_SOF1) parser->state = STATE_WAIT_SOF2;
        break;
    default:
        parser_reset(parser);
        break;
    }
    return false;
}

uint16_t CommProtocol_Encode(uint8_t command_id, const uint8_t *payload,
                             uint8_t payload_length, uint8_t *output,
                             uint16_t output_capacity)
{
    uint16_t crc;
    uint16_t total = (uint16_t)payload_length + 6U;
    if ((output == NULL) || (payload_length > COMM_PROTOCOL_MAX_PAYLOAD) ||
        (output_capacity < total) || ((payload_length != 0U) && (payload == NULL))) {
        return 0U;
    }
    output[0] = COMM_PROTOCOL_SOF1;
    output[1] = COMM_PROTOCOL_SOF2;
    output[2] = command_id;
    output[3] = payload_length;
    if (payload_length != 0U) {
        uint8_t index;
        for (index = 0U; index < payload_length; index++) output[4U + index] = payload[index];
    }
    crc = CommProtocol_Crc16Ccitt(&output[2], (uint16_t)payload_length + 2U);
    output[4U + payload_length] = (uint8_t)(crc & 0xFFU);
    output[5U + payload_length] = (uint8_t)(crc >> 8);
    return total;
}
