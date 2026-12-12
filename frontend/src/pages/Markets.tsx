import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { cn, formatNumber, formatCurrency, formatPercent, getSideColor, getPnlColor } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Globe,
  Search,
  Filter,
  TrendingUp,
  TrendingDown,
  DollarSign,
  BarChart2,
  RefreshCw,
  ChevronDown,
} from 'lucide-react'

interface Instrument {
  id: number
  symbol: string
  name: string
  asset_class: string
  exchange: string
  currency: string
  quote_currency: string
  price_precision: number
  is_active: boolean
  is_tradable: boolean
}

interface MarketData {
  symbol: string
  price: number
  change24h: number
  volume: number
  high24h: number
  low24h: number
}

export function MarketsPage() {
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [marketData, setMarketData] = useState<Map<string, MarketData>>(new Map())
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [assetClassFilter, setAssetClassFilter] = useState<string>('all')
  const [exchangeFilter, setExchangeFilter] = useState<string>('all')

  useEffect(() => {
    loadInstruments()
    const interval = setInterval(loadMarketData, 5000)
    return () => clearInterval(interval)
  }, [])

  const loadInstruments = async () => {
    try {
      const data = await api.getInstruments({ active_only: true })
      setInstruments(data)
      setLoading(false)
    } catch (error) {
      console.error('Failed to load instruments:', error)
      setLoading(false)
    }
  }

  const loadMarketData = async () => {
    // In a real app, would batch fetch market data
    // For now, simulate price updates
    setMarketData(prev => {
      const next = new Map(prev)
      next.forEach((data, symbol) => {
        const change = (Math.random() - 0.5) * 0.02
        next.set(symbol, {
          ...data,
          price: data.price * (1 + change),
          change24h: data.change24h + change * 100,
        })
      })
      return next
    })
  }

  const assetClasses = ['all', 'forex', 'metals', 'indices', 'stocks', 'crypto', 'futures']
  const exchanges = ['all', 'interbank', 'binance', 'nyse', 'nasdaq', 'cme', 'lbma']

  const filteredInstruments = instruments.filter(inst => {
    const matchesSearch = inst.symbol.toLowerCase().includes(search.toLowerCase()) ||
      inst.name.toLowerCase().includes(search.toLowerCase())
    const matchesAssetClass = assetClassFilter === 'all' || inst.asset_class === assetClassFilter
    const matchesExchange = exchangeFilter === 'all' || inst.exchange === exchangeFilter
    return matchesSearch && matchesAssetClass && matchesExchange
  })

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
          <h1 className="text-2xl font-bold text-dark-100">Markets</h1>
          <p className="text-dark-400 text-sm">Browse and analyze trading instruments</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search symbols..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="input pl-10 w-64 bg-dark-800"
            />
          </div>
          <select
            value={assetClassFilter}
            onChange={(e) => setAssetClassFilter(e.target.value)}
            className="select input bg-dark-800 w-40"
          >
            {assetClasses.map(ac => <option key={ac} value={ac}>{ac.charAt(0).toUpperCase() + ac.slice(1)}</option>)}
          </select>
          <select
            value={exchangeFilter}
            onChange={(e) => setExchangeFilter(e.target.value)}
            className="select input bg-dark-800 w-40"
          >
            {exchanges.map(ex => <option key={ex} value={ex}>{ex.charAt(0).toUpperCase() + ex.slice(1)}</option>)}
          </select>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Symbol</th>
                <th>Name</th>
                <th className="hidden md:table-cell">Asset Class</th>
                <th className="hidden lg:table-cell">Exchange</th>
                <th className="text-right">Price</th>
                <th className="text-right hidden sm:table-cell">24h Change</th>
                <th className="text-right hidden md:table-cell">Volume</th>
                <th className="text-right hidden lg:table-cell">High / Low</th>
                <th className="hidden lg:table-cell">Status</th>
              </tr>
            </thead>
            <tbody>
              {filteredInstruments.map((inst) => {
                const data = marketData.get(inst.symbol)
                const price = data?.price || 0
                const change = data?.change24h || 0
                const precision = inst.price_precision || 5

                return (
                  <tr key={inst.id} className="hover:bg-dark-800 cursor-pointer">
                    <td className="font-mono font-medium text-dark-100">{inst.symbol}</td>
                    <td className="text-dark-300 max-w-xs truncate">{inst.name}</td>
                    <td className="hidden md:table-cell">
                      <span className="badge badge-info">{inst.asset_class}</span>
                    </td>
                    <td className="hidden lg:table-cell text-dark-400 text-sm">{inst.exchange}</td>
                    <td className="text-right font-mono">{price > 0 ? price.toFixed(precision) : '-'}</td>
                    <td className="text-right hidden sm:table-cell">
                      {change !== 0 ? (
                        <span className={cn('font-medium', getPnlColor(change))}>
                          {change >= 0 ? '+' : ''}{change.toFixed(2)}%
                        </span>
                      ) : '-'}
                    </td>
                    <td className="text-right hidden md:table-cell text-dark-400 font-mono">
                      {data ? formatNumber(data.volume) : '-'}
                    </td>
                    <td className="text-right hidden lg:table-cell text-dark-400 font-mono text-xs">
                      {data ? `${data.high24h.toFixed(precision)} / ${data.low24h.toFixed(precision)}` : '-'}
                    </td>
                    <td className="hidden lg:table-cell">
                      <span className={cn('badge', inst.is_active && inst.is_tradable ? 'badge-success' : 'badge-neutral')}>
                        {inst.is_active && inst.is_tradable ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {filteredInstruments.length === 0 && (
        <div className="card text-center py-12">
          <Globe className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-dark-300 mb-2">No instruments found</h3>
          <p className="text-dark-500">Try adjusting your search or filter criteria</p>
        </div>
      )}
    </div>
  )
}