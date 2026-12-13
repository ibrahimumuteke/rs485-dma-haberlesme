#include "uart_dma_ringbuf.h"
#include <string.h>

static UartDmaRingBuffer *active_context;

static uint16_t next_index(uint16_t index, uint16_t size)
{
    return (uint16_t)((index + 1U) % size);
}

HAL_StatusTypeDef UartDmaRingBuffer_Init(UartDmaRingBuffer *context,
                                        UART_HandleTypeDef *uart,
                                        GPIO_TypeDef *de_port,
                                        uint16_t de_pin)
{
    if ((context == NULL) || (uart == NULL) || (de_port == NULL)) {
        return HAL_ERROR;
    }
    memset(context, 0, sizeof(*context));
    context->uart = uart;
    context->de_port = de_port;
    context->de_pin = de_pin;
    active_context = context;
    HAL_GPIO_WritePin(de_port, de_pin, GPIO_PIN_RESET);
    /* DMA kanalını dairesel kipte yapılandırın; IDLE olayları parça sınırlarını bildirir. */
    return HAL_UARTEx_ReceiveToIdle_DMA(uart, context->dma_buffer,
                                        UART_DMA_RX_BUFFER_SIZE);
}

void UartDmaRingBuffer_OnRxEvent(UartDmaRingBuffer *context, uint16_t position)
{
    uint16_t current;
    uint16_t cursor;
    if ((context == NULL) || (position > UART_DMA_RX_BUFFER_SIZE)) {
        return;
    }
    current = (position == UART_DMA_RX_BUFFER_SIZE) ? 0U : position;
    cursor = context->dma_last_position;
    while (cursor != current) {
        uint16_t next = next_index(context->head, UART_DMA_RING_BUFFER_SIZE);
        if (next == context->tail) {
            context->overflow_count++;
            /* Dolu halkada yeni baytı atın; ISR tüketici işaretçisine yazmasın. */
            cursor = next_index(cursor, UART_DMA_RX_BUFFER_SIZE);
            continue;
        }
        context->ring_buffer[context->head] = context->dma_buffer[cursor];
        context->head = next;
        cursor = next_index(cursor, UART_DMA_RX_BUFFER_SIZE);
    }
    context->dma_last_position = current;
}

size_t UartDmaRingBuffer_Available(const UartDmaRingBuffer *context)
{
    if (context == NULL) {
        return 0U;
    }
    return (size_t)((context->head + UART_DMA_RING_BUFFER_SIZE - context->tail) %
                    UART_DMA_RING_BUFFER_SIZE);
}

size_t UartDmaRingBuffer_Read(UartDmaRingBuffer *context, uint8_t *destination,
                              size_t capacity)
{
    size_t count = 0U;
    if ((context == NULL) || (destination == NULL)) {
        return 0U;
    }
    while ((count < capacity) && (context->tail != context->head)) {
        destination[count++] = context->ring_buffer[context->tail];
        context->tail = next_index(context->tail, UART_DMA_RING_BUFFER_SIZE);
    }
    return count;
}

HAL_StatusTypeDef UartDmaRingBuffer_Transmit(UartDmaRingBuffer *context,
                                            const uint8_t *data, uint16_t length)
{
    if ((context == NULL) || (data == NULL) || (length == 0U)) {
        return HAL_ERROR;
    }
    HAL_GPIO_WritePin(context->de_port, context->de_pin, GPIO_PIN_SET);
    if (HAL_UART_Transmit_DMA(context->uart, (uint8_t *)data, length) != HAL_OK) {
        HAL_GPIO_WritePin(context->de_port, context->de_pin, GPIO_PIN_RESET);
        return HAL_ERROR;
    }
    return HAL_OK;
}

void HAL_UARTEx_RxEventCallback(UART_HandleTypeDef *uart, uint16_t size)
{
    if ((active_context != NULL) && (active_context->uart == uart)) {
        UartDmaRingBuffer_OnRxEvent(active_context, size);
    }
}

void HAL_UART_TxCpltCallback(UART_HandleTypeDef *uart)
{
    if ((active_context != NULL) && (active_context->uart == uart)) {
        HAL_GPIO_WritePin(active_context->de_port, active_context->de_pin, GPIO_PIN_RESET);
    }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *uart)
{
    if ((active_context != NULL) && (active_context->uart == uart)) {
        active_context->uart_error_count++;
        active_context->dma_last_position = 0U;
        (void)HAL_UARTEx_ReceiveToIdle_DMA(uart, active_context->dma_buffer,
                                          UART_DMA_RX_BUFFER_SIZE);
    }
}
