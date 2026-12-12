import { useEffect, useRef, useState, useCallback } from 'react'
import { useStore } from '../store/useStore'

interface WebSocketMessage {
  type: string
  payload: any
}

export function useWebSocket(url?: string) {
  const [isConnected, setIsConnected] = useState(false)
  const [lastMessage, setLastMessage] = useState<WebSocketMessage | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const reconnectAttempts = useRef(0)
  const maxReconnectAttempts = 10
  const baseReconnectDelay = 1000

  const { addNotification } = useStore()

  const connect = useCallback(() => {
    const wsUrl = url || `ws://${window.location.host}/api/v1/ws`
    const ws = new WebSocket(wsUrl)

    ws.onopen = () => {
      setIsConnected(true)
      reconnectAttempts.current = 0
      console.log('WebSocket connected')
    }

    ws.onmessage = (event) => {
      try {
        const message: WebSocketMessage = JSON.parse(event.data)
        setLastMessage(message)
        handleMessage(message)
      } catch (e) {
        console.error('Failed to parse WebSocket message:', e)
      }
    }

    ws.onclose = () => {
      setIsConnected(false)
      console.log('WebSocket disconnected')
      scheduleReconnect()
    }

    ws.onerror = (error) => {
      console.error('WebSocket error:', error)
    }

    wsRef.current = ws
  }, [url])

  const scheduleReconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
    }

    if (reconnectAttempts.current < maxReconnectAttempts) {
      const delay = baseReconnectDelay * Math.pow(2, reconnectAttempts.current)
      reconnectTimeoutRef.current = setTimeout(() => {
        reconnectAttempts.current++
        connect()
      }, delay)
    } else {
      addNotification({
        type: 'error',
        message: 'WebSocket connection lost. Please refresh the page.',
      })
    }
  }, [connect, addNotification])

  const handleMessage = useCallback((message: WebSocketMessage) => {
    switch (message.type) {
      case 'dashboard_update':
        // Update dashboard summary
        break
      case 'agent_status':
        // Update agent status
        break
      case 'position_update':
        // Update position
        break
      case 'trade_update':
        // Add new trade
        break
      case 'signal_generated':
        // New signal
        addNotification({
          type: 'info',
          message: `New signal: ${message.payload.symbol} ${message.payload.signal_type}`,
        })
        break
      case 'risk_alert':
        // Risk violation
        addNotification({
          type: 'warning',
          message: `Risk alert: ${message.payload.message}`,
        })
        break
      case 'kill_switch':
        // Kill switch activated
        addNotification({
          type: 'error',
          message: 'EMERGENCY: Kill switch activated!',
        })
        break
      case 'pong':
        // Heartbeat response
        break
      default:
        console.log('Unknown message type:', message.type)
    }
  }, [addNotification])

  const send = useCallback((message: WebSocketMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message))
    }
  }, [])

  const ping = useCallback(() => {
    send({ type: 'ping', payload: {} })
  }, [send])

  useEffect(() => {
    connect()

    // Heartbeat interval
    const heartbeatInterval = setInterval(ping, 30000)

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
      }
      clearInterval(heartbeatInterval)
      if (wsRef.current) {
        wsRef.current.close()
      }
    }
  }, [connect, ping])

  return {
    isConnected,
    lastMessage,
    send,
    connect,
    disconnect: () => wsRef.current?.close(),
  }
}