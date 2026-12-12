import React, { useEffect, useState } from 'react'
import { cn, formatCurrency, formatNumber, formatPercent, getSideColor, getPnlColor, timeAgo } from '../lib/utils'
import {
  History,
  Search,
  Filter,
  Download,
  ChevronDown,
  TrendingUp,
  TrendingDown,
  DollarSign,
  BarChart2,
  Calendar,
  Clock,
} from 'lucide-react'

interface Trade {
  id: number
  symbol: string
  side: string
  direction: string
  quantity: number
  price: number
  commission: number
  swap: number
  pnl: number
  pnl_pct: number | null
  strategy_id: number | null
  agent_id: number | null
  executed_at: string
}

export function TradeHistoryPage() {
  const [trades, setTrades] = useState<Trade[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [symbolFilter, setSymbolFilter] = useState<string>('all')
  const [sideFilter, setSideFilter] = useState<string>('all')
  const [dateRange, setDateRange] = useState<{ from: string; to: string }>({
    from: new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    to: new Date().toISOString().split('T')[0],
  })
  const [page, setPage] = useState(1)
  const pageSize = 50
  const [stats, setStats] = useState({
    totalTrades: 0,
    winningTrades: 0,
    losingTrades: 0,
    totalPnl: 0,
    totalCommission: 0,
    winRate: 0,
    profitFactor: 0,
    avgWin: 0,
    avgLoss: 0,
  })

  useEffect(() => {
    loadTrades()
  }, [page, search, symbolFilter, sideFilter, dateRange])

  const loadTrades = async () => {
    setLoading(true)
    try {
      // Mock data - in real app would call API
      const mockTrades: Trade[] = Array.from({ length: 100 }, (_, i) => ({
        id: i + 1,
        symbol: ['EURUSD', 'GBPUSD', 'XAUUSD', 'US500', 'BTCUSDT', 'AAPL'][Math.floor(Math.random() * 6)],
        side: Math.random() > 0.5 ? 'buy' : 'sell',
        direction: Math.random() > 0.5 ? 'long' : 'short',
        quantity: Math.random() * 5 + 0.1,
        price: Math.random() * 2000 + 100,
        commission: Math.random() * 10 + 1,
        swap: Math.random() * 2 - 1,
        pnl: (Math.random() - 0.45) * 500,
        pnl_pct: (Math.random() - 0.45) * 5,
        strategy_id: Math.floor(Math.random() * 3) + 1,
        agent_id: Math.floor(Math.random() * 10) + 1,
        executed_at: new Date(Date.now() - Math.random() * 30 * 24 * 60 * 60 * 1000).toISOString(),
      }))

      setTrades(mockTrades)

      // Calculate stats
      const wins = mockTrades.filter(t => t.pnl > 0)
      const losses = mockTrades.filter(t => t.pnl < 0)
      const grossProfit = wins.reduce((sum, t) => sum + t.pnl, 0)
      const grossLoss = Math.abs(losses.reduce((sum, t) => sum + t.pnl, 0))

      setStats({
        totalTrades: mockTrades.length,
        winningTrades: wins.length,
        losingTrades: losses.length,
        totalPnl: mockTrades.reduce((sum, t) => sum + t.pnl, 0),
        totalCommission: mockTrades.reduce((sum, t) => sum + t.commission, 0),
        winRate: wins.length / mockTrades.length * 100,
        profitFactor: grossLoss > 0 ? grossProfit / grossLoss : 0,
        avgWin: wins.length > 0 ? grossProfit / wins.length : 0,
        avgLoss: losses.length > 0 ? grossLoss / losses.length : 0,
      })

      setLoading(false)
    } catch (error) {
      console.error('Failed to load trades:', error)
      setLoading(false)
    }
  }

  const filteredTrades = trades.filter(t => {
    const matchesSearch = t.symbol.toLowerCase().includes(search.toLowerCase())
    const matchesSymbol = symbolFilter === 'all' || t.symbol === symbolFilter
    const matchesSide = sideFilter === 'all' || t.side === sideFilter
    const tradeDate = new Date(t.executed_at)
    const fromDate = new Date(dateRange.from)
    const toDate = new Date(dateRange.to)
    toDate.setHours(23, 59, 59, 999)
    const matchesDate = tradeDate >= fromDate && tradeDate <= toDate
    return matchesSearch && matchesSymbol && matchesSide && matchesDate
  })

  const paginatedTrades = filteredTrades.slice((page - 1) * pageSize, page * pageSize)
  const totalPages = Math.ceil(filteredTrades.length / pageSize)

  const symbols = [...new Set(trades.map(t => t.symbol))].sort()

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Trade History</h1>
          <p className="text-dark-400 text-sm">Complete record of all executed trades</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-secondary">
            <Download className="w-4 h-4 mr-2" /> Export CSV
          </button>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="dashboard-grid">
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Total Trades</p>
              <p className="text-2xl font-bold font-mono text-dark-100 mt-1">{stats.totalTrades}</p>
            </div>
            <div className="p-3 rounded-xl bg-accent-cyan/10">
              <History className="w-6 h-6 text-accent-cyan" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Win Rate</p>
              <p className="text-2xl font-bold font-mono text-accent-green mt-1">{formatPercent(stats.winRate)}</p>
            </div>
            <div className="p-3 rounded-xl bg-accent-green/10">
              <TrendingUp className="w-6 h-6 text-accent-green" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Profit Factor</p>
              <p className="text-2xl font-bold font-mono text-accent-cyan mt-1">{stats.profitFactor.toFixed(2)}</p>
            </div>
            <div className="p-3 rounded-xl bg-accent-yellow/10">
              <DollarSign className="w-6 h-6 text-accent-yellow" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Net P&L</p>
              <p className={cn('text-2xl font-bold font-mono', stats.totalPnl >= 0 ? 'text-accent-green' : 'text-accent-red')}>
                {stats.totalPnl >= 0 ? '+' : ''}{formatCurrency(stats.totalPnl)}
              </p>
            </div>
            <div className="p-3 rounded-xl">
              <DollarSign className="w-6 h-6" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Avg Win / Loss</p>
              <p className="text-2xl font-bold font-mono text-dark-100 mt-1">
                {formatCurrency(stats.avgWin)} / {formatCurrency(stats.avgLoss)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-dark-700">
              <BarChart2 className="w-6 h-6 text-dark-400" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Total Commission</p>
              <p className="text-2xl font-bold font-mono text-accent-red mt-1">{formatCurrency(stats.totalCommission)}</p>
            </div>
            <div className="p-3 rounded-xl bg-accent-red/10">
              <DollarSign className="w-6 h-6 text-accent-red" />
            </div>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4">
        <div className="flex flex-wrap gap-4">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search symbol..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1) }}
              className="input pl-10 bg-dark-800"
            />
          </div>
          <select
            value={symbolFilter}
            onChange={(e) => { setSymbolFilter(e.target.value); setPage(1) }}
            className="select input bg-dark-800 w-40"
          >
            <option value="all">All Symbols</option>
            {Array.from(new Set(trades.map(t => t.symbol))).sort().map(s => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={sideFilter}
            onChange={(e) => { setSideFilter(e.target.value); setPage(1) }}
            className="select input bg-dark-800 w-32"
          >
            <option value="all">All Sides</option>
            <option value="buy">Buy</option>
            <option value="sell">Sell</option>
          </select>
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-dark-400" />
            <input
              type="date"
              value={dateRange.from}
              onChange={(e) => { setDateRange({ ...dateRange, from: e.target.value }); setPage(1) }}
              className="input bg-dark-800 w-36"
            />
            <span className="text-dark-500">to</span>
            <input
              type="date"
              value={dateRange.to}
              onChange={(e) => { setDateRange({ ...dateRange, to: e.target.value }); setPage(1) }}
              className="input bg-dark-800 w-36"
            />
          </div>
        </div>
      </div>

      {/* Trades Table */}
      <div className="card overflow-hidden">
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Symbol</th>
                <th>Side</th>
                <th>Direction</th>
                <th>Qty</th>
                <th>Price</th>
                <th>Commission</th>
                <th>Swap</th>
                <th>P&L</th>
                <th>P&L %</th>
                <th>Strategy</th>
                <th>Agent</th>
              </tr>
            </thead>
            <tbody>
              {paginatedTrades.map((trade) => (
                <tr key={trade.id} className="hover:bg-dark-800">
                  <td className="text-xs text-dark-400 font-mono">{timeAgo(trade.executed_at)}</td>
                  <td className="font-mono font-medium text-dark-100">{trade.symbol}</td>
                  <td className={cn('font-medium', getSideColor(trade.side))}>{trade.side.toUpperCase()}</td>
                  <td className={cn('font-medium text-sm', trade.direction === 'long' ? 'text-accent-green' : 'text-accent-red')}>
                    {trade.direction.toUpperCase()}
                  </td>
                  <td className="font-mono">{formatNumber(trade.quantity)}</td>
                  <td className="font-mono">{formatCurrency(trade.price, 'USD', 5)}</td>
                  <td className="font-mono text-dark-400">{formatCurrency(trade.commission)}</td>
                  <td className={cn('font-mono text-dark-400', trade.swap >= 0 ? 'text-accent-green' : 'text-accent-red')}>
                    {trade.swap >= 0 ? '+' : ''}{formatCurrency(trade.swap)}
                  </td>
                  <td className={cn('font-mono font-medium', getPnlColor(trade.pnl))}>
                    {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                  </td>
                  <td className={cn('font-mono font-medium', trade.pnl_pct !== null && getPnlColor(trade.pnl_pct))}>
                    {trade.pnl_pct !== null ? (trade.pnl_pct >= 0 ? '+' : '') + formatPercent(trade.pnl_pct) : '—'}
                  </td>
                  <td className="text-dark-400 text-sm font-mono">#{trade.strategy_id}</td>
                  <td className="text-dark-400 text-sm font-mono">Agent {trade.agent_id?.toString().padStart(2, '0')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            onClick={() => setPage(p => Math.max(1, p - 1))}
            disabled={page === 1}
            className="btn btn-secondary btn-sm"
          >
            <ChevronDown className="w-4 h-4 rotate-180" />
          </button>
          {Array.from({ length: Math.min(totalPages, 5) }, (_, i) => {
            let pageNum = i + 1
            if (totalPages > 5) {
              if (page <= 3) pageNum = i + 1
              else if (page >= totalPages - 2) pageNum = totalPages - 4 + i
              else pageNum = page - 2 + i
            }
            return (
              <button
                key={pageNum}
                onClick={() => setPage(pageNum)}
                className={cn(
                  'w-8 h-8 rounded-lg text-sm font-medium transition-colors',
                  page === pageNum
                    ? 'bg-accent-cyan text-dark-950'
                    : 'bg-dark-800 text-dark-300 hover:bg-dark-700'
                )}
              >
                {pageNum}
              </button>
            )
          })}
          <button
            onClick={() => setPage(p => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="btn btn-secondary btn-sm"
          >
            <ChevronDown className="w-4 h-4" />
          </button>
        </div>
      )}

      {filteredTrades.length === 0 && (
        <div className="card text-center py-12">
          <History className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-dark-300 mb-2">No trades found</h3>
          <p className="text-dark-500">Try adjusting your filters</p>
        </div>
      )}
    </div>
  )
}