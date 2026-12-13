#ifndef UART_DMA_RINGBUF_H
#define UART_DMA_RINGBUF_H

#include "stm32_hal_port.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define UART_DMA_RX_BUFFER_SIZE 256U
#define UART_DMA_RING_BUFFER_SIZE 512U

typedef struct {
    UART_HandleTypeDef *uart;
    GPIO_TypeDef *de_port;
    uint16_t de_pin;
    uint8_t dma_buffer[UART_DMA_RX_BUFFER_SIZE];
    uint8_t ring_buffer[UART_DMA_RING_BUFFER_SIZE];
    volatile uint16_t head;
    volatile uint16_t tail;
    volatile uint16_t dma_last_position;
    volatile uint32_t overflow_count;
    volatile uint32_t uart_error_count;
} UartDmaRingBuffer;

HAL_StatusTypeDef UartDmaRingBuffer_Init(UartDmaRingBuffer *context,
                                        UART_HandleTypeDef *uart,
                                        GPIO_TypeDef *de_port,
                                        uint16_t de_pin);
size_t UartDmaRingBuffer_Available(const UartDmaRingBuffer *context);
size_t UartDmaRingBuffer_Read(UartDmaRingBuffer *context, uint8_t *destination,
                              size_t capacity);
HAL_StatusTypeDef UartDmaRingBuffer_Transmit(UartDmaRingBuffer *context,
                                            const uint8_t *data, uint16_t length);
void UartDmaRingBuffer_OnRxEvent(UartDmaRingBuffer *context, uint16_t position);

#endif
