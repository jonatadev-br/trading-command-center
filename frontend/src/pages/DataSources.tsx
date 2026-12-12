import React, { useEffect, useState } from 'react'
import { cn, formatNumber, timeAgo } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Database,
  Download,
  RefreshCw,
  Plus,
  Search,
  Filter,
  Play,
  Pause,
  Trash2,
  Eye,
  Settings,
  AlertCircle,
  CheckCircle,
  Wifi,
  WifiOff,
  Globe,
  HardDrive,
  Cloud,
  ChevronDown,
} from 'lucide-react'

interface DataSource {
  id: number
  name: string
  display_name: string
  base_url: string | null
  api_key_required: boolean
  rate_limit_per_minute: number
  rate_limit_per_hour: number
  rate_limit_per_day: number
  supported_asset_classes: string[]
  supported_timeframes: string[]
  supported_exchanges: string[]
  is_active: boolean
  is_free: boolean
  last_successful_fetch: string | null
  last_error: string | null
  error_count: number
  total_requests: number
  successful_requests: number
}

interface DownloadLog {
  id: number
  data_source_id: number | null
  instrument_id: number | null
  symbol: string
  timeframe: string
  start_date: string
  end_date: string
  records_downloaded: number
  records_inserted: number
  records_updated: number
  records_skipped: number
  status: string
  error_message: string | null
  duration_seconds: number | null
  file_path: string | null
  created_at: string
}

export function DataSourcesPage() {
  const [sources, setSources] = useState<DataSource[]>([])
  const [logs, setLogs] = useState<DownloadLog[]>([])
  const [activeTab, setActiveTab] = useState<'sources' | 'logs' | 'import'>('sources')
  const [loading, setLoading] = useState(true)
  const [showDownloadModal, setShowDownloadModal] = useState(false)
  const [selectedSource, setSelectedSource] = useState<DataSource | null>(null)

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 30000)
    return () => clearInterval(interval)
  }, [])

  const loadData = async () => {
    try {
      // Mock data
      setSources([
        {
          id: 1,
          name: 'yahoo_finance',
          display_name: 'Yahoo Finance',
          base_url: 'https://query1.finance.yahoo.com',
          api_key_required: false,
          rate_limit_per_minute: 60,
          rate_limit_per_hour: 2000,
          rate_limit_per_day: 10000,
          supported_asset_classes: ['forex', 'stocks', 'indices', 'crypto'],
          supported_timeframes: ['1m', '5m', '15m', '30m', '1h', '1d', '1wk', '1mo'],
          supported_exchanges: ['NASDAQ', 'NYSE'],
          is_active: true,
          is_free: true,
          last_successful_fetch: new Date(Date.now() - 5 * 60 * 1000).toISOString(),
          last_error: null,
          error_count: 0,
          total_requests: 1523,
          successful_requests: 1510,
        },
        {
          id: 2,
          name: 'stooq',
          display_name: 'Stooq',
          base_url: 'https://stooq.com',
          api_key_required: false,
          rate_limit_per_minute: 30,
          rate_limit_per_hour: 500,
          rate_limit_per_day: 5000,
          supported_asset_classes: ['forex', 'stocks', 'indices'],
          supported_timeframes: ['1d', '1w', '1M'],
          supported_exchanges: ['NASDAQ', 'NYSE', 'LSE'],
          is_active: true,
          is_free: true,
          last_successful_fetch: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
          last_error: null,
          error_count: 0,
          total_requests: 456,
          successful_requests: 456,
        },
        {
          id: 3,
          name: 'binance',
          display_name: 'Binance',
          base_url: 'https://api.binance.com',
          api_key_required: false,
          rate_limit_per_minute: 1200,
          rate_limit_per_hour: 50000,
          rate_limit_per_day: 1000000,
          supported_asset_classes: ['crypto'],
          supported_timeframes: ['1s', '1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h', '1d', '1w', '1M'],
          supported_exchanges: ['BINANCE'],
          is_active: true,
          is_free: true,
          last_successful_fetch: new Date(Date.now() - 30 * 1000).toISOString(),
          last_error: null,
          error_count: 2,
          total_requests: 8923,
          successful_requests: 8901,
        },
        {
          id: 4,
          name: 'alpha_vantage',
          display_name: 'Alpha Vantage',
          base_url: 'https://www.alphavantage.co',
          api_key_required: true,
          rate_limit_per_minute: 5,
          rate_limit_per_hour: 25,
          rate_limit_per_day: 25,
          supported_asset_classes: ['forex', 'stocks', 'crypto'],
          supported_timeframes: ['1min', '5min', '15min', '30min', '60min', 'daily', 'weekly', 'monthly'],
          supported_exchanges: ['NASDAQ', 'NYSE', 'FOREX'],
          is_active: false,
          is_free: true,
          last_successful_fetch: null,
          last_error: 'API key not configured',
          error_count: 5,
          total_requests: 0,
          successful_requests: 0,
        },
        {
          id: 5,
          name: 'csv_import',
          display_name: 'CSV Import',
          base_url: null,
          api_key_required: false,
          rate_limit_per_minute: 0,
          rate_limit_per_hour: 0,
          rate_limit_per_day: 0,
          supported_asset_classes: ['forex', 'metals', 'indices', 'stocks', 'crypto', 'futures'],
          supported_timeframes: ['1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w', '1M'],
          supported_exchanges: ['ALL'],
          is_active: true,
          is_free: true,
          last_successful_fetch: new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString(),
          last_error: null,
          error_count: 0,
          total_requests: 45,
          successful_requests: 45,
        },
      ])

      setLogs([
        {
          id: 1,
          data_source_id: 1,
          instrument_id: 1,
          symbol: 'EURUSD',
          timeframe: '1h',
          start_date: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString(),
          end_date: new Date().toISOString(),
          records_downloaded: 168,
          records_inserted: 168,
          records_updated: 0,
          records_skipped: 0,
          status: 'success',
          error_message: null,
          duration_seconds: 2.3,
          file_path: null,
          created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
        },
        {
          id: 2,
          data_source_id: 3,
          instrument_id: 2,
          symbol: 'BTCUSDT',
          timeframe: '15m',
          start_date: new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString(),
          end_date: new Date().toISOString(),
          records_downloaded: 2880,
          records_inserted: 2850,
          records_updated: 20,
          records_skipped: 10,
          status: 'success',
          error_message: null,
          duration_seconds: 5.7,
          file_path: null,
          created_at: new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString(),
        },
        {
          id: 3,
          data_source_id: 5,
          instrument_id: 3,
          symbol: 'XAUUSD',
          timeframe: '1d',
          start_date: new Date(Date.now() - 365 * 24 * 60 * 60 * 1000).toISOString(),
          end_date: new Date().toISOString(),
          records_downloaded: 365,
          records_inserted: 365,
          records_updated: 0,
          records_skipped: 0,
          status: 'success',
          error_message: null,
          duration_seconds: 1.2,
          file_path: '/data/csv/XAUUSD_1d.csv',
          created_at: new Date(Date.now() - 48 * 60 * 60 * 1000).toISOString(),
        },
      ])

      setLoading(false)
    } catch (error) {
      console.error('Failed to load data sources:', error)
      setLoading(false)
    }
  }

  const handleDownload = async (sourceId: number) => {
    setShowDownloadModal(true)
    setSelectedSource(sources.find(s => s.id === sourceId) || null)
  }

  const handleTriggerDownload = async (sourceId: number, params: any) => {
    // In real app, would call API
    addNotification({ type: 'success', message: 'Download started' })
    setShowDownloadModal(false)
  }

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
          <h1 className="text-2xl font-bold text-dark-100">Data Sources</h1>
          <p className="text-dark-400 text-sm">Manage market data providers and imports</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-secondary" onClick={loadData}>
            <RefreshCw className="w-4 h-4 mr-2" /> Refresh
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-dark-800 rounded-lg p-1 mb-6">
        {[
          { id: 'sources', label: 'Sources', icon: Database },
          { id: 'logs', label: 'Download Logs', icon: History },
          { id: 'import', label: 'Import CSV', icon: Upload },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={cn(
              'flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors',
              activeTab === tab.id
                ? 'bg-dark-900 text-accent-cyan'
                : 'text-dark-400 hover:text-dark-100'
            )}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Sources Tab */}
      {activeTab === 'sources' && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {sources.map((source) => (
            <div key={source.id} className="card">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className={cn(
                    'w-10 h-10 rounded-xl flex items-center justify-center',
                    source.is_active ? 'bg-accent-green/10' : 'bg-dark-700'
                  )}>
                    {source.name === 'yahoo_finance' && <Globe className={cn('w-5 h-5', source.is_active ? 'text-accent-green' : 'text-dark-400')} />}
                    {source.name === 'stooq' && <Database className={cn('w-5 h-5', source.is_active ? 'text-accent-green' : 'text-dark-400')} />}
                    {source.name === 'binance' && <Wifi className={cn('w-5 h-5', source.is_active ? 'text-accent-green' : 'text-dark-400')} />}
                    {source.name === 'alpha_vantage' && <Cloud className={cn('w-5 h-5', source.is_active ? 'text-accent-green' : 'text-dark-400')} />}
                    {source.name === 'csv_import' && <HardDrive className={cn('w-5 h-5', source.is_active ? 'text-accent-green' : 'text-dark-400')} />}
                  </div>
                  <div>
                    <h3 className="font-semibold text-dark-100">{source.display_name}</h3>
                    <p className="text-xs text-dark-500 font-mono">{source.name}</p>
                  </div>
                </div>
                <span className={cn('badge', source.is_active ? 'badge-success' : 'badge-neutral')}>
                  {source.is_active ? 'Active' : 'Inactive'}
                </span>
              </div>

              <div className="space-y-2 mb-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Rate Limit</span>
                  <span className="font-mono text-dark-100">
                    {source.rate_limit_per_minute}/min · {source.rate_limit_per_hour}/hr · {source.rate_limit_per_day}/day
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Asset Classes</span>
                  <span className="font-mono text-dark-100">{source.supported_asset_classes.join(', ')}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Timeframes</span>
                  <span className="font-mono text-dark-100 text-xs">{source.supported_timeframes.slice(0, 3).join(', ')}{source.supported_timeframes.length > 3 ? '...' : ''}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Success Rate</span>
                  <span className={cn('font-mono', source.total_requests > 0 && source.successful_requests / source.total_requests >= 0.95 ? 'text-accent-green' : 'text-accent-yellow')}>
                    {source.total_requests > 0
                      ? `${((source.successful_requests / source.total_requests) * 100).toFixed(1)}%`
                      : 'N/A'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Last Fetch</span>
                  <span className="font-mono text-dark-100">
                    {source.last_successful_fetch ? timeAgo(source.last_successful_fetch) : 'Never'}
                  </span>
                </div>
              </div>

              <div className="flex gap-2 pt-4 border-t border-dark-700">
                {source.is_active && (
                  <button
                    onClick={() => handleDownload(source.id)}
                    className="btn btn-primary text-xs flex-1"
                  >
                    <Download className="w-3 h-3 mr-1" /> Download
                  </button>
                )}
                <button className="btn btn-secondary text-xs flex-1" title="Configure">
                  <Settings className="w-3 h-3" />
                </button>
                <button className="btn btn-secondary text-xs flex-1" title="View Details">
                  <Eye className="w-3 h-3" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Logs Tab */}
      {activeTab === 'logs' && (
        <div className="card overflow-hidden">
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Source</th>
                  <th>Symbol</th>
                  <th>Timeframe</th>
                  <th>Period</th>
                  <th>Downloaded</th>
                  <th>Inserted</th>
                  <th>Updated</th>
                  <th>Skipped</th>
                  <th>Status</th>
                  <th>Duration</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-dark-800">
                    <td className="text-xs text-dark-400 font-mono">{timeAgo(log.created_at)}</td>
                    <td className="font-mono text-dark-100 text-sm">
                      {sources.find(s => s.id === log.data_source_id)?.display_name || 'Unknown'}
                    </td>
                    <td className="font-mono text-dark-100">{log.symbol}</td>
                    <td className="text-dark-300 text-sm font-mono">{log.timeframe}</td>
                    <td className="text-dark-400 text-sm">
                      {new Date(log.start_date).toLocaleDateString()} - {new Date(log.end_date).toLocaleDateString()}
                    </td>
                    <td className="font-mono">{formatNumber(log.records_downloaded)}</td>
                    <td className="font-mono text-accent-green">{formatNumber(log.records_inserted)}</td>
                    <td className="font-mono text-accent-yellow">{formatNumber(log.records_updated)}</td>
                    <td className="font-mono text-dark-400">{formatNumber(log.records_skipped)}</td>
                    <td>
                      <span className={cn('badge',
                        log.status === 'success' ? 'badge-success' :
                        log.status === 'partial' ? 'badge-warning' : 'badge-danger'
                      )}>
                        {log.status.toUpperCase()}
                      </span>
                    </td>
                    <td className="font-mono text-dark-300">{log.duration_seconds?.toFixed(1)}s</td>
                    <td className="text-dark-400 text-sm max-w-xs truncate">{log.error_message || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Import Tab */}
      {activeTab === 'import' && (
        <div className="max-w-2xl">
          <div className="card">
            <h2 className="text-xl font-bold text-dark-100 mb-6">Import CSV Data</h2>
            <CSVImportForm />
          </div>
        </div>
      )}
    </div>
  )
}

function CSVImportForm() {
  const [formData, setFormData] = useState({
    file_path: '',
    symbol: '',
    timeframe: '1h',
    asset_class: 'forex',
    exchange: 'interbank',
    currency: 'USD',
    quote_currency: 'USD',
  })
  const [dragging, setDragging] = useState(false)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file && file.name.endsWith('.csv')) {
      setSelectedFile(file)
      setFormData({ ...formData, file_path: file.name })
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file && file.name.endsWith('.csv')) {
      setSelectedFile(file)
      setFormData({ ...formData, file_path: file.name })
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    // In real app, would upload file and call API
    alert('CSV import started!')
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-2">CSV File</label>
        <div
          className={cn(
            'border-2 border-dashed rounded-lg p-8 text-center transition-colors',
            dragging ? 'border-accent-cyan bg-accent-cyan/5' : 'border-dark-700 hover:border-accent-cyan/50'
          )}
          onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
          onDragLeave={(e) => { e.preventDefault(); setDragging(false) }}
          onDrop={handleDrop}
        >
          <input
            type="file"
            accept=".csv"
            onChange={handleFileChange}
            className="hidden"
            id="csv-file"
            ref={(el) => el && (el as HTMLInputElement).click()}
          />
          <label htmlFor="csv-file" className="cursor-pointer">
            <HardDrive className="w-12 h-12 text-dark-500 mx-auto mb-4" />
            <p className="text-dark-300 mb-2">Drag & drop CSV file here, or click to browse</p>
            <p className="text-xs text-dark-500">Supported format: timestamp,open,high,low,close,volume</p>
            {selectedFile && (
              <p className="text-sm text-accent-green mt-2">Selected: {selectedFile.name}</p>
            )}
          </label>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Symbol</label>
          <input
            type="text"
            value={formData.symbol}
            onChange={(e) => setFormData({ ...formData, symbol: e.target.value.toUpperCase() })}
            className="input"
            placeholder="EURUSD"
            required
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Timeframe</label>
          <select
            value={formData.timeframe}
            onChange={(e) => setFormData({ ...formData, timeframe: e.target.value })}
            className="select input"
          >
            <option value="1m">1 Minute</option>
            <option value="5m">5 Minutes</option>
            <option value="15m">15 Minutes</option>
            <option value="30m">30 Minutes</option>
            <option value="1h">1 Hour</option>
            <option value="4h">4 Hours</option>
            <option value="1d">1 Day</option>
            <option value="1w">1 Week</option>
            <option value="1M">1 Month</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Asset Class</label>
          <select
            value={formData.asset_class}
            onChange={(e) => setFormData({ ...formData, asset_class: e.target.value })}
            className="select input"
          >
            <option value="forex">Forex</option>
            <option value="metals">Metals</option>
            <option value="indices">Indices</option>
            <option value="stocks">Stocks</option>
            <option value="crypto">Crypto</option>
            <option value="futures">Futures</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Exchange</label>
          <select
            value={formData.exchange}
            onChange={(e) => setFormData({ ...formData, exchange: e.target.value })}
            className="select input"
          >
            <option value="interbank">Interbank (Forex)</option>
            <option value="binance">Binance (Crypto)</option>
            <option value="nasdaq">NASDAQ</option>
            <option value="nyse">NYSE</option>
            <option value="cme">CME</option>
            <option value="lbma">LBMA</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Base Currency</label>
          <input
            type="text"
            value={formData.currency}
            onChange={(e) => setFormData({ ...formData, currency: e.target.value.toUpperCase() })}
            className="input"
            maxLength={3}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Quote Currency</label>
          <input
            type="text"
            value={formData.quote_currency}
            onChange={(e) => setFormData({ ...formData, quote_currency: e.target.value.toUpperCase() })}
            className="input"
            maxLength={3}
          />
        </div>
      </div>

      <div className="pt-4 border-t border-dark-700 flex gap-3 justify-end">
        <button type="button" className="btn btn-secondary" onClick={() => setFormData({
          file_path: '',
          symbol: '',
          timeframe: '1h',
          asset_class: 'forex',
          exchange: 'interbank',
          currency: 'USD',
          quote_currency: 'USD',
        })}>
          Reset
        </button>
        <button type="submit" className="btn btn-primary" disabled={!selectedFile}>
          Import Data
        </button>
      </div>
    </form>
  )
}