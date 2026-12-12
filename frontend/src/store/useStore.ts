import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface SystemStatus {
  isConnected: boolean
  lastUpdate: string | null
}

interface AccountSummary {
  totalBalance: number
  totalEquity: number
  totalPnl: number
  totalDrawdown: number
  activeAccounts: number
  activeAgents: number
  totalAgents: number
  openPositions: number
  recentTrades: any[]
  killSwitchActive: boolean
}

interface AgentStatus {
  agent_id: string
  name: string
  type: string
  status: string
  priority: number
  capabilities: string[]
}

interface Position {
  symbol: string
  side: string
  quantity: number
  entryPrice: number
  currentPrice: number
  unrealizedPnl: number
  stopLoss: number | null
  takeProfit: number | null
}

interface Trade {
  symbol: string
  side: string
  quantity: number
  price: number
  pnl: number
  timestamp: string
}

interface Strategy {
  id: number
  name: string
  displayName: string
  type: string
  status: string
  totalReturn: number | null
  sharpe: number | null
  maxDrawdown: number | null
  winRate: number | null
  trades: number
}

interface Backtest {
  id: number
  name: string
  strategyId: number
  status: string
  totalReturn: number | null
  sharpe: number | null
  maxDrawdown: number | null
  trades: number
}

interface MarketData {
  symbol: string
  price: number
  change24h: number
  volume: number
  high24h: number
  low24h: number
}

interface AppState {
  // System
  systemStatus: SystemStatus
  setSystemStatus: (status: Partial<SystemStatus>) => void

  // Dashboard
  dashboardSummary: AccountSummary | null
  setDashboardSummary: (summary: AccountSummary | null) => void

  // Agents
  agents: AgentStatus[]
  setAgents: (agents: AgentStatus[]) => void
  updateAgentStatus: (agentId: string, status: Partial<AgentStatus>) => void

  // Positions
  positions: Position[]
  setPositions: (positions: Position[]) => void
  updatePosition: (symbol: string, data: Partial<Position>) => void

  // Trades
  trades: Trade[]
  setTrades: (trades: Trade[]) => void
  addTrade: (trade: Trade) => void

  // Strategies
  strategies: Strategy[]
  setStrategies: (strategies: Strategy[]) => void

  // Backtests
  backtests: Backtest[]
  setBacktests: (backtests: Backtest[]) => void

  // Market Data
  marketData: Map<string, MarketData>
  setMarketData: (data: MarketData[]) => void
  updateMarketPrice: (symbol: string, price: number) => void

  // UI State
  selectedSymbol: string | null
  setSelectedSymbol: (symbol: string | null) => void
  selectedTimeframe: string
  setSelectedTimeframe: (timeframe: string) => void

  // Notifications
  notifications: Array<{ id: string; type: 'success' | 'error' | 'warning' | 'info'; message: string }>
  addNotification: (notification: Omit<AppState['notifications'][0], 'id'>) => void
  removeNotification: (id: string) => void
}

export const useStore = create<AppState>()(
  persist(
    (set, get) => ({
      // System
      systemStatus: { isConnected: false, lastUpdate: null },
      setSystemStatus: (status) => set((state) => ({
        systemStatus: { ...state.systemStatus, ...status }
      })),

      // Dashboard
      dashboardSummary: null,
      setDashboardSummary: (summary) => set({ dashboardSummary: summary }),

      // Agents
      agents: [],
      setAgents: (agents) => set({ agents }),
      updateAgentStatus: (agentId, status) => set((state) => ({
        agents: state.agents.map(a => a.agent_id === agentId ? { ...a, ...status } : a)
      })),

      // Positions
      positions: [],
      setPositions: (positions) => set({ positions }),
      updatePosition: (symbol, data) => set((state) => ({
        positions: state.positions.map(p => p.symbol === symbol ? { ...p, ...data } : p)
      })),

      // Trades
      trades: [],
      setTrades: (trades) => set({ trades }),
      addTrade: (trade) => set((state) => ({
        trades: [trade, ...state.trades].slice(0, 1000)
      })),

      // Strategies
      strategies: [],
      setStrategies: (strategies) => set({ strategies }),

      // Backtests
      backtests: [],
      setBacktests: (backtests) => set({ backtests }),

      // Market Data
      marketData: new Map(),
      setMarketData: (data) => set({
        marketData: new Map(data.map(d => [d.symbol, d]))
      }),
      updateMarketPrice: (symbol, price) => set((state) => {
        const newMap = new Map(state.marketData)
        const existing = newMap.get(symbol)
        if (existing) {
          newMap.set(symbol, { ...existing, price, lastUpdate: new Date().toISOString() })
        }
        return { marketData: newMap }
      }),

      // UI State
      selectedSymbol: null,
      setSelectedSymbol: (symbol) => set({ selectedSymbol: symbol }),
      selectedTimeframe: '1h',
      setSelectedTimeframe: (timeframe) => set({ selectedTimeframe: timeframe }),

      // Notifications
      notifications: [],
      addNotification: (notification) => set((state) => ({
        notifications: [...state.notifications, { ...notification, id: crypto.randomUUID() }]
      })),
      removeNotification: (id) => set((state) => ({
        notifications: state.notifications.filter(n => n.id !== id)
      })),
    }),
    {
      name: 'trading-command-center',
      partialize: (state) => ({
        selectedSymbol: state.selectedSymbol,
        selectedTimeframe: state.selectedTimeframe,
        sidebarCollapsed: state.sidebarCollapsed,
      }),
    }
  )
)